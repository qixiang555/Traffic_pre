import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '@/api/http'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(localStorage.getItem('access_token') || '')
  const user = ref(null)

  function setToken(access) {
    token.value = access
    localStorage.setItem('access_token', access)
  }

  async function login(username, password) {
    const res = await api.post('/api/users/login/', { username, password })
    setToken(res.data.data.access)
    localStorage.setItem('refresh_token', res.data.data.refresh)
    await fetchProfile()
    return res
  }

  async function register(data) {
    const res = await api.post('/api/users/register/', data)
    setToken(res.data.data.access)
    localStorage.setItem('refresh_token', res.data.data.refresh)
    await fetchProfile()
    return res
  }

  async function fetchProfile() {
    const res = await api.get('/api/users/profile/')
    user.value = res.data.data
  }

  function logout() {
    token.value = ''
    user.value = null
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
  }

  return { token, user, login, register, logout, fetchProfile }
})
