import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const routes = [
  { path: '/login', component: () => import('@/views/LoginView.vue'), meta: { public: true } },
  { path: '/register', component: () => import('@/views/RegisterView.vue'), meta: { public: true } },
  {
    path: '/',
    component: () => import('@/views/LayoutView.vue'),
    children: [
      { path: '', redirect: '/dashboard' },
      { path: 'dashboard', component: () => import('@/views/DashboardView.vue') },
      { path: 'analysis', component: () => import('@/views/AnalysisView.vue') },
      { path: 'prediction', component: () => import('@/views/PredictionView.vue') },
      { path: 'compare', component: () => import('@/views/CompareView.vue') },
      { path: 'knowledge', component: () => import('@/views/KnowledgeView.vue') },
      { path: 'advice', component: () => import('@/views/AdviceView.vue') },
      { path: 'roads', component: () => import('@/views/RoadsView.vue') },
      { path: 'profile', component: () => import('@/views/ProfileView.vue') },
      { path: 'train', component: () => import('@/views/TrainView.vue') },
    ]
  }
]

const router = createRouter({ history: createWebHistory(), routes })

router.beforeEach((to) => {
  const auth = useAuthStore()
  if (!to.meta.public && !auth.token) return '/login'
})

export default router
