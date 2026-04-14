<script setup>
import { ref, onMounted, onUnmounted, nextTick } from 'vue'
import * as echarts from 'echarts'
import { trafficApi } from '@/api/http'
import { predictionApi } from '@/api/http'
import http from '@/api/http'

const roads = ref([])
const selectedRoad = ref('')
const predResult = ref(null)
const loading = ref(false)
const modelStatus = ref([])  // [{road_id, road_name, has_model}]
let chart = null

async function loadRoads() {
  const res = await trafficApi.getRoads({ size: 100 })
  roads.value = res.data.data.list || res.data.data || []
  if (roads.value.length) selectedRoad.value = roads.value[0].id
}

async function loadModelStatus() {
  try {
    const res = await http.get('/prediction/models/')
    modelStatus.value = res.data?.data || []
  } catch (e) { /* ignore */ }
}

function getModelTag(roadId) {
  const m = modelStatus.value.find(s => s.road_id === roadId)
  if (!m) return null
  return m.has_model
}

async function runPredict() {
  if (!selectedRoad.value) return
  loading.value = true
  // 销毁旧图表（因为 v-if 会移除 DOM，旧实例已无效）
  if (chart) {
    chart.dispose()
    chart = null
  }
  predResult.value = null
  try {
    const res = await predictionApi.predict(selectedRoad.value)
    if (res.data.code === 0) {
      predResult.value = res.data.data
      await nextTick()
      renderChart()
    }
  } catch (e) {
    console.error('Prediction error:', e)
  } finally {
    loading.value = false
  }
}

function renderChart() {
  const el = document.getElementById('pred-chart')
  if (!el || !predResult.value) return
  chart = echarts.init(el)
  const { timeline, predictions } = predResult.value
  chart.setOption({
    backgroundColor: 'transparent',
    tooltip: { trigger: 'axis' },
    legend: { data: ['预测流量', '预测速度', '预测拥堵指数'], textStyle: { color: '#7a8ba0' } },
    grid: { left: 70, right: 140, top: 40, bottom: 40 },
    xAxis: {
      type: 'category', data: timeline,
      axisLabel: { color: '#7a8ba0' },
      axisLine: { lineStyle: { color: '#2a3a5a' } }
    },
    yAxis: [
      { type: 'value', name: '流量(辆/h)', nameTextStyle: { color: '#4fc3f7' }, axisLabel: { color: '#7a8ba0' }, splitLine: { lineStyle: { color: '#1a2a3a' } } },
      { type: 'value', name: '速度(km/h)', nameTextStyle: { color: '#67c23a' }, axisLabel: { color: '#7a8ba0' }, splitLine: { show: false }, min: 0, max: 120 },
      { type: 'value', name: '拥堵指数', nameTextStyle: { color: '#e6a23c' }, axisLabel: { color: '#7a8ba0' }, max: 1, min: 0, splitLine: { show: false }, position: 'right', offset: 60 },
    ],
    series: [
      {
        name: '预测流量', type: 'line', yAxisIndex: 0,
        data: predictions.map(p => Math.round(p.volume)),
        smooth: true, lineStyle: { color: '#4fc3f7', width: 2 },
        areaStyle: { color: 'rgba(79,195,247,0.1)' },
        symbol: 'circle', symbolSize: 6,
        markPoint: { data: [{ type: 'max', name: '峰值' }, { type: 'min', name: '谷值' }] },
      },
      {
        name: '预测速度', type: 'line', yAxisIndex: 1,
        data: predictions.map(p => p.speed),
        smooth: true, lineStyle: { color: '#67c23a', type: 'dashed', width: 2 },
        symbol: 'circle', symbolSize: 4,
      },
      {
        name: '预测拥堵指数', type: 'line', yAxisIndex: 2,
        data: predictions.map(p => p.congestion_index),
        smooth: true, lineStyle: { color: '#e6a23c', width: 2 },
        symbol: 'circle', symbolSize: 4,
      },
    ]
  })
}

onMounted(async () => {
  await Promise.all([loadRoads(), loadModelStatus()])
  window.addEventListener('resize', () => chart?.resize())
})
onUnmounted(() => chart?.dispose())
</script>

<template>
  <div class="prediction">
    <div class="page-header">
      <h2>LSTM 流量预测</h2>
    </div>

    <!-- Model status panel -->
    <div class="model-status-bar">
      <span style="font-size:13px;color:#7a8ba0;margin-right:12px">模型状态：</span>
      <el-tag
        v-for="m in modelStatus" :key="m.road_id"
        :type="m.has_model ? 'success' : 'info'"
        size="small"
        style="margin-right:6px;margin-bottom:4px"
      >
        {{ m.road_name }} {{ m.has_model ? '✓' : '未训练' }}
      </el-tag>
      <el-button size="small" style="margin-left:8px" @click="loadModelStatus">刷新</el-button>
    </div>

    <div class="control-bar">
      <el-select v-model="selectedRoad" placeholder="选择路段" style="width:240px" filterable>
        <el-option
          v-for="r in roads" :key="r.id"
          :label="`${r.name}（${r.region}）`"
          :value="r.id"
        >
          <span>{{ r.name }}（{{ r.region }}）</span>
          <el-tag
            :type="getModelTag(r.id) ? 'success' : 'info'"
            size="small" style="float:right;margin-top:6px"
          >{{ getModelTag(r.id) ? '已训练' : '未训练' }}</el-tag>
        </el-option>
      </el-select>
      <el-button type="primary" :loading="loading" @click="runPredict">开始预测</el-button>
    </div>

    <div v-if="predResult" class="result-section">
      <div class="road-info">
        <span>路段：<strong>{{ predResult.road.name }}</strong></span>
        <span>预测未来 <strong>{{ predResult.predictions.length }}</strong> 小时</span>
      </div>
      <div class="chart-card">
        <div class="section-title">LSTM 预测结果（未来12小时）</div>
        <div id="pred-chart" style="height:360px"></div>
      </div>
      <div class="pred-table">
        <div class="section-title">预测数据明细</div>
        <el-table
          :data="predResult.predictions.map((p,i) => ({...p, time: predResult.timeline[i]}))"
          :header-cell-style="{ background:'#0d1321', color:'#7a8ba0' }"
          :row-style="{ background:'transparent' }"
        >
          <el-table-column prop="time" label="预测时间" width="100" />
          <el-table-column label="预测流量(辆/h)" width="130">
            <template #default="{ row }">{{ Math.round(row.volume) }}</template>
          </el-table-column>
          <el-table-column label="预测速度(km/h)" width="130">
            <template #default="{ row }">{{ Number(row.speed).toFixed(1) }}</template>
          </el-table-column>
          <el-table-column label="预测拥堵指数">
            <template #default="{ row }">
              <el-tag :type="row.congestion_index > 0.7 ? 'danger' : row.congestion_index > 0.4 ? 'warning' : 'success'" size="small">
                {{ Number(row.congestion_index).toFixed(3) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="预测状态">
            <template #default="{ row }">
              {{ row.congestion_index > 0.7 ? '严重拥堵' : row.congestion_index > 0.5 ? '拥堵' : row.congestion_index > 0.3 ? '缓行' : '畅通' }}
            </template>
          </el-table-column>
        </el-table>
      </div>
    </div>
    <div v-else class="empty-hint">
      <el-empty description="选择路段后点击「开始预测」" />
    </div>
  </div>
</template>

<style scoped>
.prediction { padding: 24px; }
.page-header { display: flex; align-items: center; gap: 12px; margin-bottom: 16px; }
.page-header h2 { font-size: 20px; color: #e0e6f0; }
.model-status-bar {
  background: rgba(255,255,255,0.02);
  border: 1px solid rgba(79,195,247,0.1);
  border-radius: 8px;
  padding: 12px 16px;
  margin-bottom: 16px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
}
.control-bar { display: flex; gap: 12px; margin-bottom: 24px; align-items: center; }
.road-info { display: flex; gap: 24px; color: #a0b0c0; font-size: 14px; margin-bottom: 16px; }
.road-info strong { color: #4fc3f7; }
.chart-card, .pred-table {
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
