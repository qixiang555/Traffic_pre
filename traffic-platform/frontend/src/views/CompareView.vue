<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import * as echarts from 'echarts'
import { trafficApi, predictionApi } from '@/api/http'

const roads = ref([])
const road1 = ref(''), road2 = ref('')
const result = ref(null)
const loading = ref(false)
let chart = null

async function loadRoads() {
  const res = await trafficApi.getRoads({ size: 100 })
  roads.value = res.data.data.list
  if (roads.value.length >= 2) {
    road1.value = roads.value[0].id
    road2.value = roads.value[1].id
  }
}

async function compare() {
  if (!road1.value || !road2.value) return
  loading.value = true
  try {
    const res = await predictionApi.compare(road1.value, road2.value)
    result.value = res.data.data
    renderChart()
  } finally {
    loading.value = false
  }
}

function renderChart() {
  const el = document.getElementById('compare-chart')
  if (!el || !result.value) return
  if (!chart) chart = echarts.init(el)
  const { timeline, roads: r } = result.value
  chart.setOption({
    backgroundColor: 'transparent',
    tooltip: { trigger: 'axis' },
    legend: {
      data: [r[0].road.name + ' 流量', r[1].road.name + ' 流量', r[0].road.name + ' 拥堵', r[1].road.name + ' 拥堵'],
      textStyle: { color: '#7a8ba0' }
    },
    grid: { left: 60, right: 80, top: 50, bottom: 40 },
    xAxis: { type: 'category', data: timeline, axisLabel: { color: '#7a8ba0' }, axisLine: { lineStyle: { color: '#2a3a5a' } } },
    yAxis: [
      { type: 'value', name: '流量', nameTextStyle: { color: '#7a8ba0' }, axisLabel: { color: '#7a8ba0' }, splitLine: { lineStyle: { color: '#1a2a3a' } } },
      { type: 'value', name: '拥堵指数', nameTextStyle: { color: '#7a8ba0' }, axisLabel: { color: '#7a8ba0' }, max: 1, splitLine: { show: false } },
    ],
    series: [
      { name: r[0].road.name + ' 流量', type: 'line', data: r[0].predictions.map(p => p.volume), smooth: true, lineStyle: { color: '#4fc3f7' } },
      { name: r[1].road.name + ' 流量', type: 'line', data: r[1].predictions.map(p => p.volume), smooth: true, lineStyle: { color: '#e6a23c' } },
      { name: r[0].road.name + ' 拥堵', type: 'line', yAxisIndex: 1, data: r[0].predictions.map(p => p.congestion_index), smooth: true, lineStyle: { color: '#4fc3f7', type: 'dashed' } },
      { name: r[1].road.name + ' 拥堵', type: 'line', yAxisIndex: 1, data: r[1].predictions.map(p => p.congestion_index), smooth: true, lineStyle: { color: '#e6a23c', type: 'dashed' } },
    ]
  })
}

onMounted(async () => {
  await loadRoads()
  window.addEventListener('resize', () => chart?.resize())
})
onUnmounted(() => chart?.dispose())
</script>

<template>
  <div class="compare">
    <div class="page-header"><h2>对比分析</h2></div>
    <div class="control-bar">
      <el-select v-model="road1" placeholder="路段A" style="width:200px">
        <el-option v-for="r in roads" :key="r.id" :label="`${r.name}（${r.region}）`" :value="r.id" />
      </el-select>
      <span style="color:#7a8ba0">VS</span>
      <el-select v-model="road2" placeholder="路段B" style="width:200px">
        <el-option v-for="r in roads" :key="r.id" :label="`${r.name}（${r.region}）`" :value="r.id" />
      </el-select>
      <el-button type="primary" :loading="loading" @click="compare">开始对比</el-button>
    </div>

    <div v-if="result">
      <div class="info-cards">
        <div v-for="r in result.roads" :key="r.road.id" class="info-card">
          <div class="card-title">{{ r.road.name }}</div>
          <div class="info-row"><span>区域</span><span>{{ r.road.region }}</span></div>
          <div class="info-row"><span>长度</span><span>{{ r.road.length_km }} km</span></div>
          <div class="info-row"><span>车道数</span><span>{{ r.road.lanes }}</span></div>
          <div class="info-row"><span>限速</span><span>{{ r.road.speed_limit }} km/h</span></div>
          <div class="info-row"><span>道路类型</span><span>{{ r.road.road_type }}</span></div>
          <div class="info-row">
            <span>平均预测拥堵</span>
            <el-tag :type="(r.predictions.reduce((s,p)=>s+p.congestion_index,0)/r.predictions.length)>0.7?'danger':'success'" size="small">
              {{ (r.predictions.reduce((s,p)=>s+p.congestion_index,0)/r.predictions.length).toFixed(3) }}
            </el-tag>
          </div>
        </div>
      </div>
      <div class="chart-card">
        <div class="section-title">预测流量 & 拥堵指数对比</div>
        <div id="compare-chart" style="height:360px"></div>
      </div>
    </div>
    <div v-else><el-empty description="选择两条路段后点击「开始对比」" /></div>
  </div>
</template>

<style scoped>
.compare { padding: 24px; }
.page-header { margin-bottom: 20px; }
.page-header h2 { font-size: 20px; color: #e0e6f0; }
.control-bar { display: flex; gap: 12px; align-items: center; margin-bottom: 24px; }
.info-cards { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 20px; }
.info-card {
  background: rgba(255,255,255,0.02);
  border: 1px solid rgba(79,195,247,0.15);
  border-radius: 12px;
  padding: 20px;
}
.card-title { font-size: 16px; color: #4fc3f7; font-weight: 600; margin-bottom: 12px; }
.info-row { display: flex; justify-content: space-between; padding: 6px 0; border-bottom: 1px solid rgba(79,195,247,0.06); color: #a0b0c0; font-size: 14px; }
.info-row span:last-child { color: #e0e6f0; }
.chart-card { background: rgba(255,255,255,0.02); border: 1px solid rgba(79,195,247,0.1); border-radius: 12px; padding: 20px; }
.section-title { font-size: 15px; color: #a0b0c0; margin-bottom: 16px; font-weight: 600; }
</style>
