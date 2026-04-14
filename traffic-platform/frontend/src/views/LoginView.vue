<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { ElMessage } from 'element-plus'

const router = useRouter()
const auth = useAuthStore()
const form = ref({ username: '', password: '' })
const loading = ref(false)

async function handleLogin() {
  loading.value = true
  try {
    await auth.login(form.value.username, form.value.password)
    router.push('/dashboard')
  } catch (e) {
    ElMessage.error(e.response?.data?.msg || '登录失败')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <div class="login-box">
      <div class="logo">
        <el-icon size="40" color="#4fc3f7"><DataAnalysis /></el-icon>
        <h1>城市交通大数据平台</h1>
        <p>Traffic Big Data Analytics Platform</p>
      </div>
      <el-form :model="form" @submit.prevent="handleLogin" label-position="top">
        <el-form-item label="用户名">
          <el-input v-model="form.username" placeholder="请输入用户名" prefix-icon="User" size="large" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model="form.password" type="password" placeholder="请输入密码" prefix-icon="Lock" size="large" show-password />
        </el-form-item>
        <el-button type="primary" size="large" :loading="loading" @click="handleLogin" style="width:100%;margin-top:8px">
          登 录
        </el-button>
        <div class="register-link">
          还没有账号？<router-link to="/register">立即注册</router-link>
        </div>
      </el-form>
    </div>
  </div>
</template>

<style scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #0a0e1a 0%, #1a2744 50%, #0d1b2a 100%);
}
.login-box {
  width: 420px;
  padding: 48px 40px;
  background: rgba(255,255,255,0.05);
  border: 1px solid rgba(79,195,247,0.2);
  border-radius: 16px;
  backdrop-filter: blur(10px);
}
.logo { text-align: center; margin-bottom: 36px; }
.logo h1 { font-size: 20px; color: #4fc3f7; margin: 12px 0 4px; }
.logo p { font-size: 12px; color: #7a8ba0; }
.register-link { text-align: center; margin-top: 16px; color: #7a8ba0; font-size: 14px; }
.register-link a { color: #4fc3f7; text-decoration: none; }
:deep(.el-input__wrapper) { background: rgba(255,255,255,0.05) !important; border-color: rgba(79,195,247,0.3) !important; }
:deep(.el-input__inner) { color: #e0e6f0 !important; }
:deep(.el-form-item__label) { color: #a0b0c0 !important; }
</style>
