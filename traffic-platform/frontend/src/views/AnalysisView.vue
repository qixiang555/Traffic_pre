<script setup>
import { ref, onMounted, onUnmounted, watch } from 'vue'
import * as echarts from 'echarts'
import { trafficApi } from '@/api/http'

const roads = ref([])
const selectedRoad = ref('')
const dateRange = ref([])
const flowData = ref([])
let lineChart = null, barChart = null

async function loadRoads() {
  const res = await trafficApi.getRoads({ size: 100 })
  roads.value = res.data.data.list
  if (roads.value.length) selectedRoad.value = roads.value[0].id
}

async function loadFlow() {
  if (!selectedRoad.value) return
  const params = { road_id: selectedRoad.value }
  if (dateRange.value?.length === 2) {
    params.start = dateRange.value[0]
    params.end = dateRange.value[1]
  }
  const res = await trafficApi.getFlow(params)
  flowData.value = res.data.data || []
  renderCharts()
}

function renderCharts() {
  const d = flowData.value
  const times = d.map(r => r.time?.slice(11, 16) || '')
  const volumes = d.map(r => r.volume)
  const speeds = d.map(r => r.speed)
  const congestions = d.map(r => r.congestion_index)

  const lineEl = document.getElementById('line-chart')
  if (lineEl) {
    if (!lineChart) lineChart = echarts.init(lineEl)
    lineChart.setOption({
      backgroundColor: 'transparent',
      tooltip: { trigger: 'axis' },
      legend: { data: ['流量', '速度'], textStyle: { color: '#7a8ba0' } },
      grid: { left: 60, right: 60, top: 40, bottom: 40 },
      xAxis: { type: 'category', data: times, axisLabel: { color: '#7a8ba0', interval: Math.floor(d.length / 12) }, axisLine: { lineStyle: { color: '#2a3a5a' } } },
      yAxis: [
        { type: 'value', name: '流量', nameTextStyle: { color: '#7a8ba0' }, axisLabel: { color: '#7a8ba0' }, splitLine: { lineStyle: { color: '#1a2a3a' } } },
        { type: 'value', name: '速度(km/h)', nameTextStyle: { color: '#7a8ba0' }, axisLabel: { color: '#7a8ba0' }, splitLine: { show: false } },
      ],
      series: [
        { name: '流量', type: 'line', data: volumes, smooth: true, lineStyle: { color: '#4fc3f7' }, areaStyle: { color: 'rgba(79,195,247,0.1)' } },
        { name: '速度', type: 'line', yAxisIndex: 1, data: speeds, smooth: true, lineStyle: { color: '#67c23a' } },
      ]
    })
  }

  const barEl = document.getElementById('bar-chart')
  if (barEl) {
    if (!barChart) barChart = echarts.init(barEl)
    barChart.setOption({
      backgroundColor: 'transparent',
      tooltip: { trigger: 'axis' },
      grid: { left: 60, right: 20, top: 20, bottom: 40 },
      xAxis: { type: 'category', data: times, axisLabel: { color: '#7a8ba0', interval: Math.floor(d.length / 12) }, axisLine: { lineStyle: { color: '#2a3a5a' } } },
      yAxis: { type: 'value', name: '拥堵指数', nameTextStyle: { color: '#7a8ba0' }, axisLabel: { color: '#7a8ba0' }, splitLine: { lineStyle: { color: '#1a2a3a' } }, max: 1 },
      series: [{
        type: 'bar',
        data: congestions.map(v => ({ value: v, itemStyle: { color: v > 0.7 ? '#f56c6c' : v > 0.4 ? '#e6a23c' : '#67c23a' } })),
        barMaxWidth: 20,
      }]
    })
  }
}

watch(selectedRoad, loadFlow)

onMounted(async () => {
  await loadRoads()
  await loadFlow()
  window.addEventListener('resize', () => { lineChart?.resize(); barChart?.resize() })
})
onUnmounted(() => { lineChart?.dispose(); barChart?.dispose() })
</script>

<template>
  <div class="analysis">
    <div class="page-header">
      <h2>数据分析</h2>
    </div>
    <div class="filters">
      <el-select v-model="selectedRoad" placeholder="选择路段" style="width:200px" @change="loadFlow">
        <el-option v-for="r in roads" :key="r.id" :label="r.name" :value="r.id" />
      </el-select>
      <el-date-picker
        v-model="dateRange"
        type="datetimerange"
        range-separator="至"
        start-placeholder="开始时间"
        end-placeholder="结束时间"
        style="width:380px"
        @change="loadFlow"
      />
      <el-button type="primary" @click="loadFlow">查询</el-button>
    </div>

    <div class="chart-card">
      <div class="section-title">流量 & 速度趋势</div>
      <div id="line-chart" style="height:300px"></div>
    </div>
    <div class="chart-card">
      <div class="section-title">拥堵指数分布</div>
      <div id="bar-chart" style="height:260px"></div>
    </div>

    <div class="chart-card">
      <div class="section-title">原始数据（最近500条）</div>
      <el-table :data="flowData.slice(0,100)" style="width:100%" :header-cell-style="{ background:'#0d1321', color:'#7a8ba0' }">
        <el-table-column prop="time" label="时间" width="180" />
        <el-table-column prop="volume" label="流量" />
        <el-table-column prop="speed" label="速度(km/h)" />
        <el-table-column prop="occupancy" label="占有率(%)" />
        <el-table-column prop="congestion_index" label="拥堵指数" />
        <el-table-column prop="weather" label="天气" />
        <el-table-column prop="temperature" label="气温(℃)" />
      </el-table>
    </div>
  </div>
</template>

<style scoped>
.analysis { padding: 24px; }
.page-header { margin-bottom: 20px; }
.page-header h2 { font-size: 20px; color: #e0e6f0; }
.filters { display: flex; gap: 12px; align-items: center; margin-bottom: 20px; flex-wrap: wrap; }
.chart-card {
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
:deep(.el-select .el-input__wrapper) { background: rgba(255,255,255,0.05) !important; }
:deep(.el-input__inner) { color: #e0e6f0 !important; }
</style>
