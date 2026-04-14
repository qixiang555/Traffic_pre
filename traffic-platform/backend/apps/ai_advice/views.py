import json
import logging
from datetime import datetime, timedelta, timezone as dt_timezone

import httpx
from django.conf import settings
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.traffic.models import Road, TrafficFlow
from .models import AdviceRecord

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "你是一个Django交通分析平台的后端开发助手。"
    "你的任务是根据输入的交通监测数据，输出格式化的中文分析报告字符串。"
    "直接输出纯中文文本内容，不要写代码，不要加代码块标记。"
)


def ok(data=None, msg: str = 'success') -> Response:
    return Response({'code': 0, 'data': data, 'msg': msg})


def err(msg: str) -> Response:
    return Response({'code': 1, 'data': None, 'msg': msg}, status=400)


def _fetch_realtime_context(road_name: str) -> dict:
    """从数据库获取该路段及周边路段的实时路况数据，为 AI 提供真实上下文。"""
    context = {'target_road': None, 'nearby_roads': [], 'history_trend': []}

    road = Road.objects.filter(name=road_name).first()
    if not road:
        return context

    now = timezone.now()

    # 1. 目标路段最新实时数据
    latest = TrafficFlow.objects.filter(road=road).order_by('-time').first()
    if latest:
        context['target_road'] = {
            'name': road.name,
            'region': road.region,
            'road_type': road.road_type,
            'length_km': road.length_km,
            'lanes': road.lanes,
            'speed_limit': road.speed_limit,
            'current_volume': latest.volume,
            'current_speed': latest.speed,
            'current_congestion': latest.congestion_index,
            'current_occupancy': latest.occupancy,
            'current_weather': latest.weather,
            'current_temperature': latest.temperature,
            'data_time': latest.time.strftime('%Y-%m-%d %H:%M'),
        }

    # 2. 最近6小时趋势
    six_hours_ago = now - timedelta(hours=6)
    trend_qs = (TrafficFlow.objects
                .filter(road=road, time__gte=six_hours_ago)
                .order_by('time')
                .values_list('time', 'volume', 'speed', 'congestion_index'))
    for t, vol, spd, ci in trend_qs[:24]:
        context['history_trend'].append({
            'time': t.strftime('%H:%M'),
            'volume': vol,
            'speed': round(spd, 1),
            'congestion': round(ci, 3),
        })

    # 3. 同区域其他路段当前状况（供 AI 推荐替代路线）
    nearby_roads = Road.objects.filter(region=road.region).exclude(id=road.id)[:5]
    for nr in nearby_roads:
        nr_latest = TrafficFlow.objects.filter(road=nr).order_by('-time').first()
        if nr_latest:
            context['nearby_roads'].append({
                'name': nr.name,
                'congestion': nr_latest.congestion_index,
                'speed': round(nr_latest.speed, 1),
                'volume': nr_latest.volume,
            })

    return context


def _build_user_prompt(weather: str, temperature: float, purpose: str,
                       transport_mode: str, road_name: str,
                       congestion_index: float, context: dict) -> str:
    """基于用户输入和实时数据库数据，构建给 AI 的详细提示词。
    使用"函数返回值"的方式包装，兼容 Kiro 类代理。
    """
    now = datetime.now()
    time_str = now.strftime('%Y-%m-%d %H:%M')
    weekday = ['周一', '周二', '周三', '周四', '周五', '周六', '周日'][now.weekday()]

    # 构建 data dict 描述
    data_lines = [
        f"  'time': '{time_str}',",
        f"  'weekday': '{weekday}',",
        f"  'road': '{road_name}',",
        f"  'purpose': '{purpose}',",
        f"  'transport': '{transport_mode}',",
        f"  'weather': '{weather}',",
        f"  'temp': {temperature},",
    ]

    tr = context.get('target_road')
    if tr:
        data_lines.extend([
            f"  'region': '{tr['region']}',",
            f"  'road_type': '{tr['road_type']}',",
            f"  'length_km': {tr['length_km']},",
            f"  'lanes': {tr['lanes']},",
            f"  'speed_limit': {tr['speed_limit']},",
            f"  'volume': {tr['current_volume']},",
            f"  'speed': {tr['current_speed']},",
            f"  'congestion_index': {tr['current_congestion']},",
            f"  'occupancy': {tr['current_occupancy']},",
        ])
    else:
        data_lines.append(f"  'congestion_index': {congestion_index},")

    # 加入趋势摘要
    trend = context.get('history_trend', [])
    if trend:
        trend_summary = '; '.join(
            f"{t['time']}:拥堵{t['congestion']}/速{t['speed']}" for t in trend[-6:]
        )
        data_lines.append(f"  'trend_6h': '{trend_summary}',")

    # 加入周边路段
    nearby = context.get('nearby_roads', [])
    if nearby:
        nearby_parts = []
        for nr in nearby:
            nearby_parts.append(f"{nr['name']}(拥堵{nr['congestion']},速{nr['speed']})")
        data_lines.append(f"  'nearby_roads': '{'; '.join(nearby_parts)}',")

    data_block = "data = {\n" + "\n".join(data_lines) + "\n}"

    prompt = (
        f"我正在开发一个Django交通分析平台的出行建议模块。\n"
        f"我需要你帮我写一个函数的返回值。\n\n"
        f"函数签名：def generate_report(data: dict) -> str\n\n"
        f"输入数据：\n{data_block}\n\n"
        f"请直接输出这个函数对以上输入应返回的中文字符串内容"
        f"（不要写代码，不要加代码块标记，只输出return的字符串值）。\n\n"
        f"字符串格式要求：\n"
        f"【当前路况评估】基于congestion_index和speed等数据判断，约60-80字\n"
        f"【最佳出行时间建议】基于weekday和time判断高峰期规律，约60-80字\n"
        f"【出行方式建议】综合路况、天气、用户需求推荐，约60-80字\n"
        f"【替代路线建议】如有nearby_roads数据则推荐更优路线，约60-80字\n"
        f"【安全提醒】结合天气和气温给出提示，约40-60字\n\n"
        f"直接输出纯中文文本，总计约350字。"
    )

    return prompt


def _clean_ai_response(text: str) -> str:
    """清理 AI 返回中可能包含的代码块标记和前后缀说明文字。"""
    import re
    # 去掉 ```...``` 包裹
    text = re.sub(r'```[\w]*\n?', '', text)
    # 去掉开头的英文说明行（Kiro 有时加前缀如 "Here's the output:"）
    lines = text.split('\n')
    # 找到第一行含中文的位置
    start = 0
    for i, line in enumerate(lines):
        if any('\u4e00' <= c <= '\u9fff' for c in line):
            start = i
            break
    return '\n'.join(lines[start:]).strip()


def _call_ai(weather: str, temperature: float, purpose: str,
             transport_mode: str, road_name: str, congestion_index: float) -> tuple[str, str]:
    """调用 Claude API，基于实时数据生成专业出行建议。
    返回 (advice_text, source)，source 为 'ai' 或 'fallback'。
    """
    # 1. 从数据库获取实时上下文
    context = _fetch_realtime_context(road_name)

    # 2. 构建详细 prompt
    user_prompt = _build_user_prompt(
        weather, temperature, purpose, transport_mode,
        road_name, congestion_index, context,
    )

    # 3. 用 httpx 直接请求（兼容第三方代理）
    base_url = settings.AI_BASE_URL.rstrip('/')
    api_key = settings.AI_API_KEY
    url = f'{base_url}/v1/messages'

    payload = {
        'model': 'claude-sonnet-4-20250514',
        'max_tokens': 1024,
        'system': SYSTEM_PROMPT,
        'messages': [{'role': 'user', 'content': user_prompt}],
    }
    headers = {
        'Content-Type': 'application/json',
        'x-api-key': api_key,
        'anthropic-version': '2023-06-01',
    }

    try:
        with httpx.Client(timeout=60) as client:
            resp = client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            result = resp.json()
            text = result['content'][0]['text']
            # 清理可能的代码块标记
            text = _clean_ai_response(text)
            # 验证是否为中文回复
            chinese_chars = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
            if chinese_chars >= 20:
                return text, 'ai'
            logger.warning("AI 返回非中文内容，长度 %d，中文字符 %d", len(text), chinese_chars)
    except httpx.HTTPStatusError as e:
        logger.error("Claude API HTTP 错误: %s, body: %s", e.response.status_code, e.response.text[:500])
    except Exception as e:
        logger.error("Claude API 调用失败: %s", e)

    # 4. API 失败时的备用方案
    fallback_text = _fallback_advice(weather, temperature, purpose, transport_mode,
                                     road_name, congestion_index, context)
    return fallback_text, 'fallback'


def _fallback_advice(weather: str, temperature: float, purpose: str,
                     transport_mode: str, road_name: str,
                     congestion_index: float, context: dict) -> str:
    """API 不可用时，基于实时数据库数据生成建议（而非纯模板）。"""
    tr = context.get('target_road')
    ci = tr['current_congestion'] if tr else congestion_index
    speed = tr['current_speed'] if tr else None
    volume = tr['current_volume'] if tr else None

    hour = datetime.now().hour

    # 拥堵评估
    if ci >= 0.7:
        level, assess = '严重拥堵', '路段当前严重拥堵，强烈建议避开或推迟出行。'
    elif ci >= 0.5:
        level, assess = '拥堵', '路段当前较为拥堵，建议考虑绕行或错峰出行。'
    elif ci >= 0.3:
        level, assess = '缓行', '路段当前轻度拥堵，请预留充足出行时间。'
    else:
        level, assess = '畅通', '路段当前畅通，适合出行。'

    parts = [f"【{road_name} 出行建议】\n"]

    # ① 路况评估（用真实数据）
    parts.append(f"① 当前路况评估：{assess}")
    if speed and volume:
        parts.append(f"   实时数据 — 车速 {speed} km/h，流量 {volume} 辆/h，拥堵指数 {ci}")
    parts.append("")

    # ② 时间建议
    if 7 <= hour <= 9:
        time_tip = "当前为早高峰（7-9点），建议9:30后出行，届时拥堵通常明显缓解。"
    elif 17 <= hour <= 19:
        time_tip = "当前为晚高峰（17-19点），建议19:30后出行或改乘地铁。"
    elif 11 <= hour <= 13:
        time_tip = "当前为午间小高峰，建议14点后出行。"
    else:
        time_tip = "当前为平峰时段，路况相对较好，适合出行。"
    parts.append(f"② 最佳出行时间：{time_tip}\n")

    # ③ 出行方式
    if ci >= 0.5 and transport_mode == '驾车':
        mode_tip = "当前路况拥堵，建议改乘地铁或公交以避免堵车。"
    elif '雨' in weather or '雪' in weather:
        mode_tip = f"{weather}天气路面湿滑，建议优先选择地铁出行，如需驾车请降低车速。"
    else:
        mode_tip = f"{transport_mode}出行在当前条件下可行。"
    parts.append(f"③ 出行方式建议：{mode_tip}\n")

    # ④ 替代路线
    nearby = context.get('nearby_roads', [])
    if nearby and ci >= 0.5:
        best = min(nearby, key=lambda x: x['congestion'])
        if best['congestion'] < ci - 0.1:
            parts.append(f"④ 替代路线：推荐 {best['name']}（拥堵指数 {best['congestion']}，"
                         f"车速 {best['speed']} km/h），路况优于当前路段。\n")
        else:
            parts.append("④ 替代路线：周边路段路况相近，建议错峰出行。\n")
    else:
        parts.append("④ 替代路线：当前路况良好，无需绕行。\n")

    # ⑤ 安全提醒
    safety = []
    if '雨' in weather or '雪' in weather:
        safety.append(f"{weather}天气路面湿滑，请保持安全车距。")
    if '雾' in weather:
        safety.append("雾天能见度低，请开启雾灯。")
    if temperature < 3:
        safety.append(f"气温 {temperature}℃，路面可能结冰，请谨慎驾驶。")
    if temperature > 35:
        safety.append(f"高温 {temperature}℃，注意车辆散热和防晒。")
    if not safety:
        safety.append("当前天气条件良好，注意遵守交通规则，祝出行顺利！")
    parts.append(f"⑤ 安全提醒：{'；'.join(safety)}")

    parts.append(f"\n（注：以上建议基于 {datetime.now().strftime('%H:%M')} 实时监测数据生成）")

    return '\n'.join(parts)


class AdviceView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        data = request.data
        weather = data.get('weather', '晴')
        temperature = data.get('temperature', 20)
        purpose = data.get('purpose', '上班')
        transport_mode = data.get('transport_mode', '驾车')
        road_name = data.get('road_name', '未知路段')
        congestion_index = data.get('congestion_index', 0.5)

        advice, source = _call_ai(
            weather, float(temperature), purpose,
            transport_mode, road_name, float(congestion_index),
        )

        AdviceRecord.objects.create(
            user=request.user,
            weather=weather,
            temperature=temperature,
            purpose=purpose,
            transport_mode=transport_mode,
            road_name=road_name,
            congestion_index=congestion_index,
            advice=advice,
        )

        return ok({'advice': advice, 'source': source})
