import axios from 'axios'

const api = axios.create({
  baseURL: '/',
  timeout: 60000,
})

// ── Auth interceptor ────────────────────────────
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('cs_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

api.interceptors.response.use(
  (resp) => resp,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('cs_token')
      localStorage.removeItem('cs_user')
      window.location.href = '/login'
    }
    return Promise.reject(error)
  }
)

// ── Auth ────────────────────────────────────────
export function login(username, password) {
  return api.post('/api/auth/login', { username, password }).then(r => r.data)
}

export function register(username, password, role) {
  return api.post('/api/auth/register', { username, password, role }).then(r => r.data)
}

export function getMe() {
  return api.get('/api/auth/me').then(r => r.data)
}

// ── Sessions ──────────────────────────────
export function createSession() {
  return api.post('/api/session').then(r => r.data)
}

export function listSessions(params) {
  return api.get('/api/sessions', { params }).then(r => r.data)
}

export function getSession(id) {
  return api.get(`/api/session/${id}`).then(r => r.data)
}

export function deleteSession(id) {
  return api.delete(`/api/session/${id}`).then(r => r.data)
}

export function getSessionStats() {
  return api.get('/api/sessions/stats').then(r => r.data)
}

export function getSessionStatus(id) {
  return api.get(`/api/session/${id}/status`).then(r => r.data)
}

export function addFeedback(sessionId, msgIndex, rating) {
  return api.post('/api/feedback', { session_id: sessionId, msg_index: msgIndex, rating }).then(r => r.data)
}

export function markHandoff(sessionId) {
  return api.post('/api/handoff', { session_id: sessionId }).then(r => r.data)
}

// ── Knowledge Base ────────────────────────
export function listKnowledge(params) {
  return api.get('/api/knowledge', { params }).then(r => r.data)
}

export function getKnowledge(id) {
  return api.get(`/api/knowledge/${id}`).then(r => r.data)
}

export function createKnowledge(data) {
  return api.post('/api/knowledge', data).then(r => r.data)
}

export function updateKnowledge(id, data) {
  return api.put(`/api/knowledge/${id}`, data).then(r => r.data)
}

export function deleteKnowledge(id) {
  return api.delete(`/api/knowledge/${id}`).then(r => r.data)
}

export function rebuildKnowledge() {
  return api.post('/api/knowledge/rebuild').then(r => r.data)
}

// ── Handoff ───────────────────────────────
export function listHandoffSessions() {
  return api.get('/api/handoff/sessions').then(r => r.data)
}

export function sendAgentReply(sessionId, message) {
  return api.post(`/api/session/${sessionId}/reply`, { message }).then(r => r.data)
}
