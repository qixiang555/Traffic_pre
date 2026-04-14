<template>
  <div class="train-page">
    <el-card class="header-card">
      <h2>模型训练</h2>
      <p>上传CSV数据集或使用数据库历史数据训练LSTM预测模型</p>
    </el-card>

    <el-row :gutter="20" style="margin-top:20px">
      <!-- Upload CSV Training -->
      <el-col :span="12">
        <el-card>
          <template #header><b>上传数据集训练</b></template>
          <el-form label-width="100px">
            <el-form-item label="路段来源">
              <el-radio-group v-model="roadMode" style="margin-bottom:4px">
                <el-radio value="existing">选择已有路段</el-radio>
                <el-radio value="new">新建路段</el-radio>
              </el-radio-group>
            </el-form-item>

            <!-- 已有路段 -->
            <el-form-item v-if="roadMode === 'existing'" label="选择路段">
              <el-select v-model="uploadForm.road_id" placeholder="请选择路段" style="width:100%">
                <el-option v-for="r in roads" :key="r.id" :label="`${r.name}（${r.region}）`" :value="r.id" />
              </el-select>
            </el-form-item>

            <!-- 新建路段 -->
            <template v-if="roadMode === 'new'">
              <el-form-item label="路段名称" required>
                <el-input v-model="newRoad.name" placeholder="例：京藏高速" />
              </el-form-item>
              <el-form-item label="所属区域" required>
                <el-input v-model="newRoad.region" placeholder="例：昌平区" />
              </el-form-item>
              <el-row :gutter="12">
                <el-col :span="12">
                  <el-form-item label="道路类型">
                    <el-select v-model="newRoad.road_type" style="width:100%">
                      <el-option label="城市道路" value="urban" />
                      <el-option label="快速路" value="expressway" />
                      <el-option label="高速公路" value="highway" />
                      <el-option label="支路" value="branch" />
                    </el-select>
                  </el-form-item>
                </el-col>
                <el-col :span="12">
                  <el-form-item label="车道数">
                    <el-input-number v-model="newRoad.lanes" :min="1" :max="12" style="width:100%" />
                  </el-form-item>
                </el-col>
              </el-row>
              <el-row :gutter="12">
                <el-col :span="12">
                  <el-form-item label="长度(km)">
                    <el-input-number v-model="newRoad.length_km" :min="0.1" :max="200" :precision="1" style="width:100%" />
                  </el-form-item>
                </el-col>
                <el-col :span="12">
                  <el-form-item label="限速(km/h)">
                    <el-input-number v-model="newRoad.speed_limit" :min="20" :max="120" :step="10" style="width:100%" />
                  </el-form-item>
                </el-col>
              </el-row>
            </template>

            <el-form-item label="CSV文件">
              <div>
                <input
                  ref="fileInputRef"
                  type="file"
                  accept=".csv"
                  style="display:none"
                  @change="onFileChange"
                />
                <el-button type="primary" plain @click="fileInputRef?.click()">选择CSV文件</el-button>
                <span v-if="selectedFile" style="margin-left:10px;color:#67c23a;font-size:13px">{{ selectedFile.name }}</span>
                <div style="font-size:12px;color:#909399;margin-top:6px">格式：volume,speed,congestion_index（每行一条记录，至少36行）</div>
              </div>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="uploading" @click="submitUpload">开始训练</el-button>
              <el-button @click="downloadTemplate">下载模板</el-button>
            </el-form-item>
          </el-form>
        </el-card>
      </el-col>

      <!-- DB Training -->
      <el-col :span="12">
        <el-card>
          <template #header><b>使用数据库数据训练</b></template>
          <el-form label-width="100px">
            <el-form-item label="选择路段">
              <el-select v-model="dbForm.road_id" placeholder="请选择路段" style="width:100%">
                <el-option v-for="r in roads" :key="r.id" :label="`${r.name}（${r.region}）`" :value="r.id" />
              </el-select>
            </el-form-item>
            <el-form-item>
              <el-button type="success" :loading="dbTraining" @click="trainFromDB">使用历史数据训练</el-button>
            </el-form-item>
          </el-form>
          <el-alert type="info" :closable="false" style="margin-top:10px">
            将使用数据库中该路段的所有历史流量数据进行训练，数据越多效果越好。
          </el-alert>
        </el-card>
      </el-col>
    </el-row>

    <!-- Training Jobs -->
    <el-card style="margin-top:20px">
      <template #header>
        <div style="display:flex;justify-content:space-between;align-items:center">
          <b>训练任务</b>
          <el-button size="small" @click="pollStatus">刷新状态</el-button>
        </div>
      </template>
      <el-empty v-if="!jobs.length" description="暂无训练任务" />
      <el-table v-else :data="jobs" stripe>
        <el-table-column label="任务ID" prop="0" width="280" />
        <el-table-column label="路段" :formatter="(r) => r[1]?.road" />
        <el-table-column label="状态">
          <template #default="{ row }">
            <el-tag :type="statusType(row[1]?.status)">{{ row[1]?.status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="信息" :formatter="(r) => r[1]?.msg" />
      </el-table>
    </el-card>

    <!-- Current Job Status -->
    <el-card v-if="currentJob" style="margin-top:20px">
      <template #header><b>当前任务状态</b></template>
      <el-descriptions :column="2" border>
        <el-descriptions-item label="任务ID">{{ currentJob.job_id }}</el-descriptions-item>
        <el-descriptions-item label="路段">{{ currentJob.road }}</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="statusType(currentJob.status)">{{ currentJob.status }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="信息">{{ currentJob.msg }}</el-descriptions-item>
      </el-descriptions>
      <el-progress v-if="currentJob.status === 'running'" :percentage="trainProgress" status="striped" striped-flow style="margin-top:10px" />
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import http from '@/api/http'

const roads = ref([])
const roadMode = ref('existing')
const uploadForm = ref({ road_id: '' })
const newRoad = ref({
  name: '', region: '', road_type: 'urban',
  lanes: 4, length_km: 5.0, speed_limit: 60,
})
const dbForm = ref({ road_id: '' })
const uploading = ref(false)
const dbTraining = ref(false)
const jobs = ref([])
const currentJob = ref(null)
const trainProgress = ref(0)
const selectedFile = ref(null)
const fileInputRef = ref(null)
let pollTimer = null

async function loadRoads() {
  const res = await http.get('/traffic/roads/?size=100')
  roads.value = res.data?.data?.list || []
  if (Array.isArray(roads.value) && roads.value.length) {
    uploadForm.value.road_id = roads.value[0].id
    dbForm.value.road_id = roads.value[0].id
  }
}

onMounted(async () => {
  await loadRoads()
  pollStatus()
})

onUnmounted(() => clearInterval(pollTimer))

function onFileChange(event) {
  const file = event.target.files[0]
  if (file) {
    selectedFile.value = file
  }
}

async function createRoad() {
  const r = newRoad.value
  if (!r.name.trim() || !r.region.trim()) {
    ElMessage.warning('请填写路段名称和所属区域')
    return null
  }
  try {
    const res = await http.post('/traffic/roads/', r)
    if (res.data.code === 0) {
      ElMessage.success(`路段「${res.data.data.name}」创建成功`)
      await loadRoads()
      return res.data.data.id
    } else {
      ElMessage.error(res.data.msg)
      return null
    }
  } catch (e) {
    const msg = e.response?.data?.msg || '创建路段失败'
    ElMessage.error(msg)
    return null
  }
}

async function submitUpload() {
  if (!selectedFile.value) {
    ElMessage.warning('请选择CSV文件')
    return
  }

  let roadId = uploadForm.value.road_id
  // 新建路段模式：先创建路段
  if (roadMode.value === 'new') {
    roadId = await createRoad()
    if (!roadId) return
  }
  if (!roadId) {
    ElMessage.warning('请选择路段')
    return
  }

  uploading.value = true
  const fd = new FormData()
  fd.append('road_id', roadId)
  fd.append('file', selectedFile.value)
  try {
    const res = await http.post('/prediction/train/', fd, { headers: { 'Content-Type': 'multipart/form-data' } })
    if (res.data.code === 0) {
      ElMessage.success('训练任务已提交')
      currentJob.value = { job_id: res.data.data.job_id, status: 'running', msg: '训练中...', road: '' }
      startPolling(res.data.data.job_id)
      selectedFile.value = null
      if (fileInputRef.value) fileInputRef.value.value = ''
      // 如果是新建路段，切回已有路段模式并选中新路段
      if (roadMode.value === 'new') {
        uploadForm.value.road_id = roadId
        roadMode.value = 'existing'
        newRoad.value = { name: '', region: '', road_type: 'urban', lanes: 4, length_km: 5.0, speed_limit: 60 }
      }
    } else {
      ElMessage.error(res.data.msg)
    }
  } finally {
    uploading.value = false
  }
}

async function trainFromDB() {
  if (!dbForm.value.road_id) { ElMessage.warning('请选择路段'); return }
  dbTraining.value = true
  try {
    const res = await http.post('/prediction/train/db/', { road_id: dbForm.value.road_id })
    if (res.data.code === 0) {
      ElMessage.success(res.data.data.msg)
      currentJob.value = { job_id: res.data.data.job_id, status: 'running', msg: '训练中...', road: '' }
      startPolling(res.data.data.job_id)
    } else {
      ElMessage.error(res.data.msg)
    }
  } finally {
    dbTraining.value = false
  }
}

function startPolling(jobId) {
  trainProgress.value = 0
  clearInterval(pollTimer)
  pollTimer = setInterval(async () => {
    trainProgress.value = Math.min(trainProgress.value + 5, 95)
    const res = await http.get(`/prediction/train/status/?job_id=${jobId}`)
    if (res.data.code === 0) {
      currentJob.value = { ...res.data.data, job_id: jobId }
      if (res.data.data.status !== 'running') {
        trainProgress.value = 100
        clearInterval(pollTimer)
        pollStatus()
        await loadRoads()
        if (res.data.data.status === 'done') ElMessage.success('模型训练完成！')
        else ElMessage.error('训练失败: ' + res.data.data.msg)
      }
    }
  }, 2000)
}

async function pollStatus() {
  const res = await http.get('/prediction/train/status/')
  if (res.data.code === 0) jobs.value = res.data.data || []
}

function statusType(s) {
  return { running: 'warning', done: 'success', error: 'danger' }[s] || 'info'
}

function downloadTemplate() {
  const csv = 'volume,speed,congestion_index\n500,45.5,0.3\n600,40.2,0.5\n700,35.1,0.7\n'
  const blob = new Blob([csv], { type: 'text/csv' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = 'traffic_template.csv'
  a.click()
}
</script>

<style scoped>
.train-page { padding: 20px; }
.header-card { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; }
.header-card h2, .header-card p { color: white; margin: 0; }
</style>
