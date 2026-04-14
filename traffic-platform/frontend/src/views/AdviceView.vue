<script setup>
import { ref, onMounted } from 'vue'
import { adviceApi, trafficApi } from '@/api/http'
import { ElMessage } from 'element-plus'

const roads = ref([])
const heatmapData = ref([])
const form = ref({
  weather: '晴', temperature: 20, purpose: '上班',
  transport_mode: '驾车', road_name: '', congestion_index: 0.5
})
const advice = ref('')
const adviceSource = ref('')
const loading = ref(false)
const history = ref([])
const currentRoadInfo = ref(null)

const weatherOptions = ['晴', '多云', '阴', '小雨', '大雨', '雪', '雾']
const purposeOptions = ['上班', '上学', '购物', '旅游', '就医', '休闲', '其他']
const transportOptions = ['驾车', '公交', '地铁', '骑行', '步行', '出租车']

function congestionLabel(ci) {
  if (ci >= 0.7) return '严重拥堵'
  if (ci >= 0.5) return '拥堵'
  if (ci >= 0.3) return '缓行'
  return '畅通'
}

function congestionColor(ci) {
  if (ci >= 0.7) return '#f56c6c'
  if (ci >= 0.5) return '#e6a23c'
  if (ci >= 0.3) return '#409eff'
  return '#67c23a'
}

async function loadRoads() {
  const res = await trafficApi.getRoads({ size: 100 })
  roads.value = res.data.data.list
  try {
    const hm = await trafficApi.getHeatmap()
    heatmapData.value = hm.data.data || []
  } catch {}
  if (roads.value.length) {
    form.value.road_name = roads.value[0].name
    syncRoadData(roads.value[0].name)
  }
}

function syncRoadData(name) {
  const found = heatmapData.value.find(r => r.name === name)
  if (found) {
    form.value.congestion_index = found.congestion_index
    currentRoadInfo.value = found
  } else {
    currentRoadInfo.value = null
  }
}

function selectRoad(name) {
  form.value.road_name = name
  syncRoadData(name)
}

async function getAdvice() {
  loading.value = true
  advice.value = ''
  adviceSource.value = ''
  try {
    const res = await adviceApi.getAdvice(form.value)
    advice.value = res.data.data.advice
    adviceSource.value = res.data.data.source || 'ai'
    if (adviceSource.value === 'fallback') {
      ElMessage.warning('AI 服务暂时不可用，已使用实时数据生成建议')
    }
    history.value.unshift({ ...form.value, advice: advice.value, source: adviceSource.value, time: new Date().toLocaleTimeString() })
    if (history.value.length > 5) history.value.pop()
  } catch (e) {
    ElMessage.error('获取建议失败，请稍后重试')
  } finally {
    loading.value = false
  }
}

function formatAdvice(text) {
  if (!text) return ''
  return text
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/\n/g, '<br>')
    .replace(/(①|②|③|④|⑤)/g, '<span class="advice-num">$1</span>')
    .replace(/【(.+?)】/g, '<strong class="advice-title">【$1】</strong>')
}

onMounted(loadRoads)
</script>

<template>
  <div class="advice">
    <div class="page-header">
      <h2>智能出行建议</h2>
      <span class="badge">Claude AI</span>
    </div>

    <div class="content-grid">
      <div class="form-card">
        <div class="section-title">出行信息</div>
        <el-form :model="form" label-position="top" label-width="100px">
          <el-form-item label="目标路段">
            <el-select v-model="form.road_name" style="width:100%" @change="selectRoad">
              <el-option v-for="r in roads" :key="r.id" :label="`${r.name}（${r.region}）`" :value="r.name" />
            </el-select>
          </el-form-item>

          <!-- 实时路况面板 -->
          <div v-if="currentRoadInfo" class="realtime-panel">
            <div class="realtime-title">实时路况</div>
            <div class="realtime-row">
              <span class="realtime-label">拥堵指数</span>
              <span class="realtime-value" :style="{ color: congestionColor(currentRoadInfo.congestion_index) }">
                {{ currentRoadInfo.congestion_index }} · {{ congestionLabel(currentRoadInfo.congestion_index) }}
              </span>
            </div>
            <div class="realtime-row">
              <span class="realtime-label">当前车速</span>
              <span class="realtime-value">{{ currentRoadInfo.speed }} km/h</span>
            </div>
            <div class="realtime-row">
              <span class="realtime-label">当前流量</span>
              <span class="realtime-value">{{ currentRoadInfo.volume }} 辆/h</span>
            </div>
          </div>

          <el-form-item label="当前天气">
            <el-select v-model="form.weather" style="width:100%">
              <el-option v-for="w in weatherOptions" :key="w" :label="w" :value="w" />
            </el-select>
          </el-form-item>
          <el-form-item label="气温(℃)">
            <el-slider v-model="form.temperature" :min="-10" :max="40" show-input />
          </el-form-item>
          <el-form-item label="出行目的">
            <el-select v-model="form.purpose" style="width:100%">
              <el-option v-for="p in purposeOptions" :key="p" :label="p" :value="p" />
            </el-select>
          </el-form-item>
          <el-form-item label="出行方式">
            <el-select v-model="form.transport_mode" style="width:100%">
              <el-option v-for="t in transportOptions" :key="t" :label="t" :value="t" />
            </el-select>
          </el-form-item>
          <el-button type="primary" size="large" :loading="loading" @click="getAdvice" style="width:100%">
            获取 AI 出行建议
          </el-button>
        </el-form>
      </div>

      <div class="result-area">
        <div class="advice-card" v-if="advice || loading">
          <div class="section-title">
            AI 出行建议
            <span v-if="adviceSource === 'ai'" class="source-badge ai">Claude AI 生成</span>
            <span v-else-if="adviceSource === 'fallback'" class="source-badge fallback">本地数据生成（AI 暂不可用）</span>
          </div>
          <div v-if="loading" class="loading-text">
            <el-icon class="is-loading"><Loading /></el-icon> AI 正在分析实时路况数据，请稍候...
          </div>
          <div v-else class="advice-text" v-html="formatAdvice(advice)"></div>
        </div>
        <div v-else class="empty-card">
          <el-empty description="选择路段并填写出行信息，AI 将基于实时路况为你生成专属建议" />
        </div>

        <div v-if="history.length" class="history-card">
          <div class="section-title">历史建议</div>
          <div v-for="(h, i) in history" :key="i" class="history-item">
            <div class="history-meta">{{ h.time }} · {{ h.road_name }} · {{ h.weather }} · {{ h.transport_mode }}</div>
            <div class="history-advice">{{ h.advice }}</div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.advice { padding: 24px; }
.page-header { display: flex; align-items: center; gap: 12px; margin-bottom: 20px; }
.page-header h2 { font-size: 20px; color: #e0e6f0; }
.badge { background: rgba(103,194,58,0.15); color: #67c23a; padding: 2px 10px; border-radius: 20px; font-size: 12px; }
.content-grid { display: grid; grid-template-columns: 380px 1fr; gap: 20px; }
.form-card, .advice-card, .empty-card, .history-card {
  background: rgba(255,255,255,0.02);
  border: 1px solid rgba(79,195,247,0.1);
  border-radius: 12px;
  padding: 20px;
}
.result-area { display: flex; flex-direction: column; gap: 16px; }
.section-title { font-size: 15px; color: #a0b0c0; margin-bottom: 16px; font-weight: 600; }
.advice-text { color: #e0e6f0; line-height: 1.9; font-size: 15px; }
:deep(.advice-num) { color: #4fc3f7; font-weight: 700; margin-right: 4px; }
:deep(.advice-title) { color: #4fc3f7; font-size: 16px; }
.loading-text { color: #7a8ba0; display: flex; align-items: center; gap: 8px; padding: 20px 0; }
.history-item { border-bottom: 1px solid rgba(79,195,247,0.08); padding: 10px 0; }
.history-item:last-child { border-bottom: none; }
.history-meta { font-size: 12px; color: #7a8ba0; margin-bottom: 4px; }
.history-advice { font-size: 13px; color: #c0d0e0; line-height: 1.6; white-space: pre-wrap; max-height: 80px; overflow: hidden; text-overflow: ellipsis; }
/* 实时路况面板 */
.realtime-panel {
  background: rgba(79,195,247,0.06);
  border: 1px solid rgba(79,195,247,0.15);
  border-radius: 8px;
  padding: 12px 14px;
  margin-bottom: 16px;
}
.source-badge { font-size: 11px; padding: 2px 8px; border-radius: 10px; margin-left: 8px; font-weight: 400; }
.source-badge.ai { background: rgba(103,194,58,0.15); color: #67c23a; }
.source-badge.fallback { background: rgba(230,162,60,0.15); color: #e6a23c; }
.realtime-title { font-size: 13px; color: #4fc3f7; font-weight: 600; margin-bottom: 8px; }
.realtime-row { display: flex; justify-content: space-between; align-items: center; padding: 4px 0; }
.realtime-label { font-size: 12px; color: #7a8ba0; }
.realtime-value { font-size: 13px; color: #e0e6f0; font-weight: 500; }
:deep(.el-form-item__label) { color: #a0b0c0 !important; }
:deep(.el-select .el-input__wrapper) { background: rgba(255,255,255,0.05) !important; }
:deep(.el-input__inner) { color: #e0e6f0 !important; }
:deep(.el-slider__runway) { background: rgba(79,195,247,0.2) !important; }
</style>
