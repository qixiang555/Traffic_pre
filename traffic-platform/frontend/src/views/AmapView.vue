<template>
  <div class="amap-page">
    <el-card class="header-card">
      <h2>🗺️ 高德实时交通</h2>
      <p>基于高德地图JS API的实时交通流量可视化与预测</p>
    </el-card>

    <el-row :gutter="20" style="margin-top:20px">
      <el-col :span="16">
        <el-card body-style="padding:0">
          <template #header>
            <div style="display:flex;justify-content:space-between;align-items:center;padding:0 4px">
              <b>实时交通地图</b>
              <div style="display:flex;gap:8px;align-items:center">
                <el-switch v-model="trafficOn" active-text="交通图层" @change="toggleTraffic" />
                <el-input v-model="searchAddr" placeholder="搜索地址定位" style="width:180px" clearable @keyup.enter="searchLocation" />
                <el-button type="primary" size="small" @click="searchLocation">定位</el-button>
              </div>
            </div>
          </template>
          <div v-if="mapLoading" style="height:520px;display:flex;align-items:center;justify-content:center;background:#f5f7fa">
            <el-icon class="is-loading" style="font-size:32px;color:#409eff"><Loading /></el-icon>
            <span style="margin-left:8px;color:#909399">地图加载中...</span>
          </div>
          <div v-show="!mapLoading" id="amap-container" style="height:520px;border-radius:0 0 8px 8px" />
          <div v-if="mapError" style="padding:12px;color:#f56c6c;font-size:13px;background:#fef0f0;border-radius:0 0 8px 8px">
            ⚠️ {{ mapError }}
          </div>
        </el-card>
      </el-col>

      <el-col :span="8">
        <!-- Road Query -->
        <el-card style="margin-bottom:16px">
          <template #header><b>🔍 路段实时路况</b></template>
          <el-form label-width="70px" size="small">
            <el-form-item label="路段名">
              <el-input v-model="roadQuery.name" placeholder="如：长安街" />
            </el-form-item>
            <el-form-item label="城市">
              <el-input v-model="roadQuery.city" placeholder="如：北京" />
            </el-form-item>
            <el-button type="primary" style="width:100%" :loading="querying" @click="loadRoadTraffic">查询路况</el-button>
          </el-form>
          <div v-if="roadInfo" style="margin-top:12px">
            <el-alert :title="roadInfo.key_status" :type="roadInfo.key_status?.includes('有效') ? 'success' : 'info'" :closable="false" size="small" style="margin-bottom:8px" />
            <el-descriptions :column="1" border size="small">
              <el-descriptions-item v-for="(r, i) in roadInfo.roads" :key="i" :label="r.name">
                <el-tag :type="statusTagType(r.status)" size="small">{{ r.status }}</el-tag>
                &nbsp;{{ r.speed }} km/h
              </el-descriptions-item>
            </el-descriptions>
            <div v-if="roadInfo.geo_info" style="font-size:12px;color:#67c23a;margin-top:6px">
              📍 {{ roadInfo.geo_info.formatted_address }}
            </div>
            <el-tag type="info" size="small" style="margin-top:6px">{{ roadInfo.source }}</el-tag>
          </div>
        </el-card>

        <!-- Prediction Fusion -->
        <el-card>
          <template #header><b>📈 LSTM融合预测</b></template>
          <el-form label-width="70px" size="small">
            <el-form-item label="路段">
              <el-select v-model="predictRoadId" placeholder="选择路段" style="width:100%" filterable>
                <el-option v-for="r in roads" :key="r.id" :label="r.name" :value="r.id" />
              </el-select>
            </el-form-item>
            <el-button type="success" style="width:100%" :loading="predicting" @click="runPrediction">
              开始预测（未来12小时）
            </el-button>
          </el-form>

          <div v-if="predResult" style="margin-top:12px">
            <div style="display:flex;gap:8px;margin-bottom:8px;flex-wrap:wrap">
              <el-tag size="small">当前流量: {{ predResult.current?.volume }}</el-tag>
              <el-tag size="small" type="success">速度: {{ predResult.current?.speed }} km/h</el-tag>
              <el-tag size="small" type="info">{{ predResult.current?.status }}</el-tag>
            </div>
            <div ref="predChartEl" style="height:200px" />
            <div style="margin-top:8px">
              <div style="font-size:12px;color:#909399;margin-bottom:4px">预测峰值时段</div>
              <el-tag v-if="peakHour" type="danger" size="small">{{ peakHour.time }} — 预测流量 {{ peakHour.volume }}</el-tag>
            </div>
          </div>
          <el-empty v-else description="选择路段后点击预测" :image-size="60" />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, nextTick, computed } from 'vue'
import AMapLoader from '@amap/amap-jsapi-loader'
import * as echarts from 'echarts'
import http from '@/api/http'
import { Loading } from '@element-plus/icons-vue'

const JSAPI_KEY = '537f805a64cb5b6d9a8d73544d158e5f'

const roads = ref([])
const roadInfo = ref(null)
const roadQuery = ref({ name: '长安街', city: '北京' })
const predictRoadId = ref('')
const predicting = ref(false)
const querying = ref(false)
const predResult = ref(null)
const predChartEl = ref(null)
const trafficOn = ref(true)
const searchAddr = ref('')
const mapLoading = ref(true)
const mapError = ref('')

let AMap = null
let mapInstance = null
let trafficLayer = null
let chart = null
let markers = []

const peakHour = computed(() => {
  if (!predResult.value?.predictions?.length) return null
  const preds = predResult.value.predictions
  const timeline = predResult.value.timeline
  let maxIdx = 0
  preds.forEach((p, i) => { if (p.volume > preds[maxIdx].volume) maxIdx = i })
  return { time: timeline[maxIdx], volume: Math.round(preds[maxIdx].volume) }
})

onMounted(async () => {
  const res = await http.get('/traffic/roads/?page_size=100')
  roads.value = res.data?.data?.results || res.data?.data || []
  await initMap()
})

onUnmounted(() => {
  mapInstance?.destroy()
  chart?.dispose()
})

async function initMap() {
  mapLoading.value = true
  mapError.value = ''
  try {
    AMap = await AMapLoader.load({
      key: JSAPI_KEY,
      version: '2.0',
      plugins: ['AMap.Scale', 'AMap.ToolBar', 'AMap.Geocoder'],
    })

    mapInstance = new AMap.Map('amap-container', {
      zoom: 12,
      center: [116.397428, 39.90923],
      viewMode: '2D',
    })

    mapInstance.addControl(new AMap.Scale())
    mapInstance.addControl(new AMap.ToolBar({ position: { bottom: '40px', right: '10px' } }))

    // Traffic layer
    trafficLayer = new AMap.TileLayer.Traffic({ autoRefresh: true, interval: 180 })
    if (trafficOn.value) mapInstance.add(trafficLayer)

    // Add road markers from heatmap data
    await loadRoadMarkers()

    mapLoading.value = false
  } catch (e) {
    mapLoading.value = false
    mapError.value = `地图加载失败: ${e.message || e}`
  }
}

async function loadRoadMarkers() {
  try {
    const res = await http.get('/traffic/heatmap/')
    const data = res.data?.data || []
    // Clear old markers
    markers.forEach(m => mapInstance.remove(m))
    markers = []
    data.forEach(road => {
      if (!road.lat || !road.lng) return
      const color = road.congestion_index > 0.7 ? '#f56c6c' : road.congestion_index > 0.4 ? '#e6a23c' : '#67c23a'
      const marker = new AMap.CircleMarker({
        center: [road.lng, road.lat],
        radius: 8,
        fillColor: color,
        fillOpacity: 0.8,
        strokeColor: '#fff',
        strokeWeight: 1,
      })
      marker.setMap(mapInstance)
      // Info window on click
      marker.on('click', () => {
        const info = new AMap.InfoWindow({
          content: `<div style="padding:8px;min-width:160px">
            <b>${road.name}</b><br/>
            流量: ${road.volume} 辆/h<br/>
            速度: ${road.speed} km/h<br/>
            拥堵指数: ${road.congestion_index}
          </div>`,
          offset: new AMap.Pixel(0, -10),
        })
        info.open(mapInstance, [road.lng, road.lat])
      })
      markers.push(marker)
    })
  } catch (e) { /* ignore */ }
}

function toggleTraffic(val) {
  if (!mapInstance || !trafficLayer) return
  if (val) mapInstance.add(trafficLayer)
  else mapInstance.remove(trafficLayer)
}

function searchLocation() {
  if (!mapInstance || !searchAddr.value || !AMap) return
  const geocoder = new AMap.Geocoder({ city: '全国' })
  geocoder.getLocation(searchAddr.value, (status, result) => {
    if (status === 'complete' && result.geocodes?.length) {
      const loc = result.geocodes[0].location
      mapInstance.setCenter([loc.lng, loc.lat])
      mapInstance.setZoom(15)
    }
  })
}

async function loadRoadTraffic() {
  querying.value = true
  try {
    const res = await http.get(`/amap/road/?road_name=${encodeURIComponent(roadQuery.value.name)}&city=${encodeURIComponent(roadQuery.value.city)}`)
    if (res.data.code === 0) {
      roadInfo.value = res.data.data
      if (res.data.data.geo_info?.location && mapInstance) {
        const [lng, lat] = res.data.data.geo_info.location.split(',').map(Number)
        mapInstance.setCenter([lng, lat])
        mapInstance.setZoom(15)
      }
    }
  } finally {
    querying.value = false
  }
}

async function runPrediction() {
  if (!predictRoadId.value) { return }
  predicting.value = true
  try {
    const res = await http.get(`/amap/predict/?road_id=${predictRoadId.value}`)
    if (res.data.code === 0) {
      predResult.value = res.data.data
      await nextTick()
      renderPredChart(res.data.data)
    }
  } finally {
    predicting.value = false
  }
}

function renderPredChart(data) {
  if (!predChartEl.value) return
  if (!chart) chart = echarts.init(predChartEl.value)
  const volumes = data.predictions.map(p => Math.round(p.volume))
  const maxVol = Math.max(...volumes)
  chart.setOption({
    tooltip: { trigger: 'axis', formatter: (p) => `${p[0].name}<br/>预测流量: ${p[0].value} 辆/h` },
    xAxis: { type: 'category', data: data.timeline, axisLabel: { fontSize: 10, rotate: 30 } },
    yAxis: { type: 'value', name: '流量(辆/h)', nameTextStyle: { fontSize: 10 } },
    series: [{
      name: '预测流量',
      type: 'line',
      data: volumes.map(v => ({
        value: v,
        itemStyle: { color: v === maxVol ? '#f56c6c' : '#409eff' }
      })),
      smooth: true,
      areaStyle: { color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: 'rgba(64,158,255,0.4)' }, { offset: 1, color: 'rgba(64,158,255,0.05)' }] } },
      lineStyle: { color: '#409eff', width: 2 },
      markPoint: { data: [{ type: 'max', name: '峰值', itemStyle: { color: '#f56c6c' } }] },
    }],
    grid: { left: 50, right: 10, top: 30, bottom: 50 },
  })
}

function statusTagType(s) {
  return { '畅通': 'success', '缓行': 'warning', '拥堵': 'danger', '严重拥堵': 'danger' }[s] || 'info'
}
</script>

<style scoped>
.amap-page { padding: 20px; }
.header-card { background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%); }
.header-card h2, .header-card p { color: white; margin: 0; }
</style>
