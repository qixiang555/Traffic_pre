<script setup>
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()

const menuItems = [
  { path: '/dashboard', icon: 'Monitor', label: '实时大屏' },
  { path: '/analysis', icon: 'TrendCharts', label: '数据分析' },
  { path: '/prediction', icon: 'MagicStick', label: 'LSTM预测' },
  { path: '/compare', icon: 'DataLine', label: '对比分析' },
  { path: '/knowledge', icon: 'Share', label: '知识图谱' },
  { path: '/advice', icon: 'ChatDotRound', label: '智能出行' },
  { path: '/roads', icon: 'MapLocation', label: '道路数据' },
  { path: '/train', icon: 'Cpu', label: '模型训练' },
  { path: '/profile', icon: 'User', label: '个人中心' },
]

function logout() {
  auth.logout()
  router.push('/login')
}
</script>

<template>
  <div class="layout">
    <aside class="sidebar">
      <div class="brand">
        <el-icon size="24" color="#4fc3f7"><DataAnalysis /></el-icon>
        <span>交通大数据平台</span>
      </div>
      <nav>
        <router-link
          v-for="item in menuItems"
          :key="item.path"
          :to="item.path"
          class="menu-item"
          active-class="active"
        >
          <el-icon><component :is="item.icon" /></el-icon>
          <span>{{ item.label }}</span>
        </router-link>
      </nav>
      <div class="user-info">
        <el-avatar size="small" :src="auth.user?.avatar">{{ auth.user?.username?.[0]?.toUpperCase() }}</el-avatar>
        <span>{{ auth.user?.username }}</span>
        <el-button link @click="logout" style="color:#f56c6c;margin-left:auto">退出</el-button>
      </div>
    </aside>
    <main class="main-content">
      <router-view />
    </main>
  </div>
</template>

<style scoped>
.layout { display: flex; height: 100vh; overflow: hidden; }
.sidebar {
  width: 200px;
  background: #0d1321;
  border-right: 1px solid rgba(79,195,247,0.15);
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
}
.brand {
  padding: 20px 16px;
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 14px;
  font-weight: 600;
  color: #4fc3f7;
  border-bottom: 1px solid rgba(79,195,247,0.1);
}
nav { flex: 1; padding: 12px 0; overflow-y: auto; }
.menu-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 20px;
  color: #7a8ba0;
  text-decoration: none;
  font-size: 14px;
  transition: all 0.2s;
}
.menu-item:hover { color: #4fc3f7; background: rgba(79,195,247,0.05); }
.menu-item.active { color: #4fc3f7; background: rgba(79,195,247,0.1); border-right: 2px solid #4fc3f7; }
.user-info {
  padding: 16px;
  display: flex;
  align-items: center;
  gap: 8px;
  border-top: 1px solid rgba(79,195,247,0.1);
  font-size: 13px;
  color: #a0b0c0;
}
.main-content { flex: 1; overflow-y: auto; background: #0a0e1a; }
</style>
