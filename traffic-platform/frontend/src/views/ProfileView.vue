<script setup>
import { ref, onMounted } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { userApi } from '@/api/http'
import { ElMessage } from 'element-plus'

const auth = useAuthStore()
const profileForm = ref({ email: '', phone: '', avatar: '' })
const pwdForm = ref({ old_password: '', new_password: '', confirm: '' })
const profileLoading = ref(false)
const pwdLoading = ref(false)

onMounted(async () => {
  await auth.fetchProfile()
  profileForm.value = {
    email: auth.user?.email || '',
    phone: auth.user?.phone || '',
    avatar: auth.user?.avatar || '',
  }
})

async function saveProfile() {
  profileLoading.value = true
  try {
    await userApi.updateProfile(profileForm.value)
    await auth.fetchProfile()
    ElMessage.success('个人信息已更新')
  } catch (e) {
    ElMessage.error(e.response?.data?.msg || '更新失败')
  } finally {
    profileLoading.value = false
  }
}

async function changePassword() {
  if (pwdForm.value.new_password !== pwdForm.value.confirm) {
    ElMessage.error('两次密码不一致')
    return
  }
  pwdLoading.value = true
  try {
    await userApi.changePassword({ old_password: pwdForm.value.old_password, new_password: pwdForm.value.new_password })
    ElMessage.success('密码修改成功，请重新登录')
    pwdForm.value = { old_password: '', new_password: '', confirm: '' }
  } catch (e) {
    ElMessage.error(e.response?.data?.msg || '密码修改失败')
  } finally {
    pwdLoading.value = false
  }
}
</script>

<template>
  <div class="profile">
    <div class="page-header"><h2>个人中心</h2></div>

    <div class="profile-grid">
      <div class="card">
        <div class="avatar-section">
          <el-avatar :size="80" :src="auth.user?.avatar" style="font-size:32px">
            {{ auth.user?.username?.[0]?.toUpperCase() }}
          </el-avatar>
          <div>
            <div class="username">{{ auth.user?.username }}</div>
            <div class="join-date">注册时间：{{ auth.user?.date_joined?.slice(0, 10) }}</div>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="section-title">修改个人信息</div>
        <el-form :model="profileForm" label-position="top">
          <el-form-item label="邮箱">
            <el-input v-model="profileForm.email" placeholder="请输入邮箱" />
          </el-form-item>
          <el-form-item label="手机号">
            <el-input v-model="profileForm.phone" placeholder="请输入手机号" />
          </el-form-item>
          <el-form-item label="头像URL">
            <el-input v-model="profileForm.avatar" placeholder="请输入头像图片URL" />
          </el-form-item>
          <el-button type="primary" :loading="profileLoading" @click="saveProfile">保存修改</el-button>
        </el-form>
      </div>

      <div class="card">
        <div class="section-title">修改密码</div>
        <el-form :model="pwdForm" label-position="top">
          <el-form-item label="原密码">
            <el-input v-model="pwdForm.old_password" type="password" show-password placeholder="请输入原密码" />
          </el-form-item>
          <el-form-item label="新密码">
            <el-input v-model="pwdForm.new_password" type="password" show-password placeholder="请输入新密码" />
          </el-form-item>
          <el-form-item label="确认新密码">
            <el-input v-model="pwdForm.confirm" type="password" show-password placeholder="请再次输入新密码" />
          </el-form-item>
          <el-button type="warning" :loading="pwdLoading" @click="changePassword">修改密码</el-button>
        </el-form>
      </div>
    </div>
  </div>
</template>

<style scoped>
.profile { padding: 24px; }
.page-header { margin-bottom: 20px; }
.page-header h2 { font-size: 20px; color: #e0e6f0; }
.profile-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
.profile-grid .card:first-child { grid-column: 1 / -1; }
.card {
  background: rgba(255,255,255,0.02);
  border: 1px solid rgba(79,195,247,0.1);
  border-radius: 12px;
  padding: 24px;
}
.avatar-section { display: flex; align-items: center; gap: 20px; }
.username { font-size: 20px; color: #e0e6f0; font-weight: 600; }
.join-date { font-size: 13px; color: #7a8ba0; margin-top: 4px; }
.section-title { font-size: 15px; color: #a0b0c0; margin-bottom: 16px; font-weight: 600; }
:deep(.el-form-item__label) { color: #a0b0c0 !important; }
:deep(.el-input__wrapper) { background: rgba(255,255,255,0.05) !important; border-color: rgba(79,195,247,0.2) !important; }
:deep(.el-input__inner) { color: #e0e6f0 !important; }
</style>
