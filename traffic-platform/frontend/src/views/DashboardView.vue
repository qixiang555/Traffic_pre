<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import * as echarts from 'echarts'
import http from '@/api/http'

const roadData = ref([])
const stats = ref({ total: 0, avgCongestion: 0, avgSpeed: 0, heavyCount: 0 })
const dataLoading = ref(false)
let chartInstance = null
let timer = null

function congestionStatus(ci) {
  if (ci > 0.7) return '严重拥堵'
  if (ci > 0.5) return '拥堵'
  if (ci > 0.3) return '缓行'
  return '畅通'
}

async function loadDashboardData() {
  dataLoading.value = true
  try {
    // heatmap returns latest record per road and starts the live writer
    const res = await http.get('/traffic/heatmap/')
    const items = (res.data?.data || []).map(r => ({
      ...r,
      status: congestionStatus(r.congestion_index),
    }))
    roadData.value = items
    computeStats()
    renderChart()
  } finally {
    dataLoading.value = false
  }
}

function computeStats() {
  const d = roadData.value
  if (!d.length) return
  stats.value = {
    total: d.length,
    avgCongestion: (d.reduce((s, r) => s + r.congestion_index, 0) / d.length).toFixed(2),
    avgSpeed: (d.reduce((s, r) => s + r.speed, 0) / d.length).toFixed(1),
    heavyCount: d.filter(r => r.congestion_index > 0.6).length,
  }
}

function renderChart() {
  const el = document.getElementById('congestion-chart')
  if (!el) return
  if (!chartInstance) chartInstance = echarts.init(el)
  const d = roadData.value
  chartInstance.setOption({
    backgroundColor: 'transparent',
    tooltip: {
      trigger: 'axis',
      formatter: (p) => `${p[0].name}<br/>拥堵指数: ${p[0].value}<br/>流量: ${d[p[0].dataIndex]?.volume} 辆/h<br/>速度: ${d[p[0].dataIndex]?.speed} km/h`
    },
    grid: { left: 60, right: 20, top: 20, bottom: 70 },
    xAxis: {
      type: 'category',
      data: d.map(r => r.name),
      axisLabel: { color: '#7a8ba0', rotate: 35, fontSize: 11 },
      axisLine: { lineStyle: { color: '#2a3a5a' } },
    },
    yAxis: {
      type: 'value',
      name: '拥堵指数',
      max: 1,
      nameTextStyle: { color: '#7a8ba0' },
      axisLabel: { color: '#7a8ba0' },
      splitLine: { lineStyle: { color: '#1a2a3a' } },
    },
    series: [{
      type: 'bar',
      data: d.map(r => ({
        value: r.congestion_index,
        itemStyle: { color: r.congestion_index > 0.6 ? '#f56c6c' : r.congestion_index > 0.35 ? '#e6a23c' : '#67c23a' }
      })),
      barMaxWidth: 40,
    }]
  })
}

onMounted(async () => {
  await loadDashboardData()
  timer = setInterval(loadDashboardData, 60000)
  window.addEventListener('resize', () => chartInstance?.resize())
})
onUnmounted(() => {
  clearInterval(timer)
  chartInstance?.dispose()
})
</script>

<template>
  <div class="dashboard">
    <div class="page-header">
      <h2>实时交通大屏</h2>
      <span class="live-badge">● LIVE</span>
      <el-button size="small" :loading="dataLoading" @click="loadDashboardData" style="margin-left:auto">刷新数据</el-button>
    </div>

    <div class="stat-cards">
      <div class="stat-card">
        <div class="stat-value">{{ stats.total }}</div>
        <div class="stat-label">监测路段</div>
      </div>
      <div class="stat-card warning">
        <div class="stat-value">{{ stats.heavyCount }}</div>
        <div class="stat-label">拥堵路段</div>
      </div>
      <div class="stat-card">
        <div class="stat-value">{{ stats.avgCongestion }}</div>
        <div class="stat-label">平均拥堵指数</div>
      </div>
      <div class="stat-card success">
        <div class="stat-value">{{ stats.avgSpeed }} <small>km/h</small></div>
        <div class="stat-label">平均行驶速度</div>
      </div>
    </div>

    <div class="chart-section">
      <div class="section-title">各路段拥堵指数</div>
      <div id="congestion-chart" style="height:320px"></div>
    </div>

    <div class="road-table">
      <div class="section-title">路段实时状态</div>
      <el-table :data="roadData" style="width:100%"
        :header-cell-style="{ background:'#0d1321', color:'#7a8ba0' }"
        :row-style="{ background:'transparent' }"
        v-loading="dataLoading">
        <el-table-column prop="name" label="路段名称" min-width="120" />
        <el-table-column prop="region" label="区域" width="100" />
        <el-table-column prop="volume" label="流量(辆/h)" width="110" />
        <el-table-column prop="speed" label="速度(km/h)" width="110" />
        <el-table-column label="拥堵指数" width="100">
          <template #default="{ row }">
            <el-tag :type="row.congestion_index > 0.6 ? 'danger' : row.congestion_index > 0.35 ? 'warning' : 'success'" size="small">
              {{ row.congestion_index }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="{ '畅通':'success','缓行':'warning','拥堵':'danger','严重拥堵':'danger' }[row.status] || 'info'" size="small">
              {{ row.status }}
            </el-tag>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<style scoped>
.dashboard { padding: 24px; }
.page-header { display: flex; align-items: center; gap: 12px; margin-bottom: 24px; }
.page-header h2 { font-size: 20px; color: #e0e6f0; }
.live-badge { color: #67c23a; font-size: 12px; animation: pulse 1.5s infinite; }
@keyframes pulse { 0%,100% { opacity:1 } 50% { opacity:0.4 } }
.stat-cards { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 24px; }
.stat-card {
  background: rgba(79,195,247,0.05);
  border: 1px solid rgba(79,195,247,0.15);
  border-radius: 12px;
  padding: 20px;
  text-align: center;
}
.stat-card.warning { border-color: rgba(230,162,60,0.3); }
.stat-card.success { border-color: rgba(103,194,58,0.3); }
.stat-value { font-size: 32px; font-weight: 700; color: #4fc3f7; }
.stat-card.warning .stat-value { color: #e6a23c; }
.stat-card.success .stat-value { color: #67c23a; }
.stat-value small { font-size: 14px; }
.stat-label { font-size: 13px; color: #7a8ba0; margin-top: 4px; }
.chart-section, .road-table {
  background: rgba(255,255,255,0.02);
  border: 1px solid rgba(79,195,247,0.1);
  border-radius: 12px;
  padding: 20px;
  margin-bottom: 20px;
}
.section-title { font-size: 15px; color: #a0b0c0; margin-bottom: 16px; font-weight: 600; }
:deep(.el-table) { background: transparent !important; color: #c0d0e0; }
:deep(.el-table tr) { background: transparent !important; }
:deep(.el-table--enable-row-hover .el-table__body tr:hover > td) { background: rgba(79,195,247,0.05) !important; }
:deep(.el-table td.el-table__cell) { border-bottom-color: rgba(79,195,247,0.08) !important; }
</style>
