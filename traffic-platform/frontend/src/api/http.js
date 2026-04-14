import axios from 'axios'

export const api = axios.create({ baseURL: '/' })

api.interceptors.request.use(config => {
  const token = localStorage.getItem('access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(
  res => res,
  async err => {
    if (err.response?.status === 401) {
      const refresh = localStorage.getItem('refresh_token')
      if (refresh) {
        try {
          const r = await axios.post('/api/users/token/refresh/', { refresh })
          const newToken = r.data.access
          localStorage.setItem('access_token', newToken)
          err.config.headers.Authorization = `Bearer ${newToken}`
          return api(err.config)
        } catch {
          localStorage.clear()
          window.location.href = '/login'
        }
      }
    }
    return Promise.reject(err)
  }
)

export const trafficApi = {
  getRoads: (params) => api.get('/api/traffic/roads/', { params }),
  getFlow: (params) => api.get('/api/traffic/flow/', { params }),
  getHeatmap: () => api.get('/api/traffic/heatmap/'),
}

export const predictionApi = {
  predict: (roadId) => api.get('/api/prediction/', { params: { road_id: roadId } }),
  compare: (id1, id2) => api.get('/api/prediction/compare/', { params: { road_id1: id1, road_id2: id2 } }),
}

export const knowledgeApi = {
  getGraph: () => api.get('/api/knowledge/graph/'),
  search: (q) => api.get('/api/knowledge/search/', { params: { q } }),
}

export const adviceApi = {
  getAdvice: (data) => api.post('/api/advice/', data),
}

export const userApi = {
  updateProfile: (data) => api.put('/api/users/profile/', data),
  changePassword: (data) => api.post('/api/users/password/change/', data),
}

// Default export for convenience: http.get/post/put/delete
const http = {
  get: (url, config) => api.get('/api' + url, config),
  post: (url, data, config) => api.post('/api' + url, data, config),
  put: (url, data, config) => api.put('/api' + url, data, config),
  delete: (url, config) => api.delete('/api' + url, config),
}

export default http
