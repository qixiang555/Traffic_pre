<script setup>
import { ref, onMounted } from 'vue'
import { trafficApi } from '@/api/http'

const roads = ref([])
const total = ref(0)
const page = ref(1)
const keyword = ref('')
const loading = ref(false)

async function loadRoads() {
  loading.value = true
  try {
    const res = await trafficApi.getRoads({ q: keyword.value, page: page.value, size: 20 })
    roads.value = res.data.data.list
    total.value = res.data.data.total
  } finally {
    loading.value = false
  }
}

function search() { page.value = 1; loadRoads() }

onMounted(loadRoads)
</script>

<template>
  <div class="roads">
    <div class="page-header"><h2>道路数据库</h2></div>
    <div class="search-bar">
      <el-input v-model="keyword" placeholder="搜索路名、区域..." prefix-icon="Search" style="width:300px" clearable @keyup.enter="search" />
      <el-button type="primary" @click="search">搜索</el-button>
    </div>
    <div class="table-card">
      <el-table :data="roads" v-loading="loading" style="width:100%"
        :header-cell-style="{ background:'#0d1321', color:'#7a8ba0' }">
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="name" label="路段名称" />
        <el-table-column prop="region" label="区域" />
        <el-table-column prop="start_point" label="起点" />
        <el-table-column prop="end_point" label="终点" />
        <el-table-column prop="length_km" label="长度(km)" />
        <el-table-column prop="lanes" label="车道数" />
        <el-table-column prop="speed_limit" label="限速(km/h)" />
        <el-table-column prop="road_type" label="道路类型">
          <template #default="{ row }">
            <el-tag size="small" :type="row.road_type === 'ring' ? 'warning' : row.road_type === 'arterial' ? 'primary' : 'info'">
              {{ { ring: '环路', arterial: '主干道', urban: '城市道路' }[row.road_type] || row.road_type }}
            </el-tag>
          </template>
        </el-table-column>
      </el-table>
      <div class="pagination">
        <el-pagination
          v-model:current-page="page"
          :page-size="20"
          :total="total"
          layout="total, prev, pager, next"
          @current-change="loadRoads"
        />
      </div>
    </div>
  </div>
</template>

<style scoped>
.roads { padding: 24px; }
.page-header { margin-bottom: 20px; }
.page-header h2 { font-size: 20px; color: #e0e6f0; }
.search-bar { display: flex; gap: 12px; margin-bottom: 20px; }
.table-card { background: rgba(255,255,255,0.02); border: 1px solid rgba(79,195,247,0.1); border-radius: 12px; padding: 20px; }
.pagination { margin-top: 16px; display: flex; justify-content: flex-end; }
:deep(.el-table) { background: transparent !important; color: #c0d0e0; }
:deep(.el-table tr) { background: transparent !important; }
:deep(.el-table--enable-row-hover .el-table__body tr:hover > td) { background: rgba(79,195,247,0.05) !important; }
:deep(.el-table td.el-table__cell) { border-bottom-color: rgba(79,195,247,0.08) !important; }
:deep(.el-pagination) { --el-pagination-bg-color: transparent; --el-pagination-text-color: #7a8ba0; --el-pagination-button-color: #7a8ba0; }
</style>
