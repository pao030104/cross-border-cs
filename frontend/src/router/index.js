import { createRouter, createWebHistory } from 'vue-router'
import ChatView from '../views/ChatView.vue'

/** 从 localStorage 获取当前用户角色 */
function getUserRole() {
  try {
    const user = JSON.parse(localStorage.getItem('cs_user'))
    return user?.role || null
  } catch {
    return null
  }
}

/** 角色权重：数字越大权限越高 */
const ROLE_WEIGHT = { admin: 3, agent: 2, user: 1 }

const routes = [
  {
    path: '/login',
    name: 'login',
    component: () => import('../views/LoginView.vue'),
  },
  {
    path: '/',
    name: 'chat',
    component: ChatView,
    // 聊天页公开，无需登录
  },
  {
    path: '/dashboard',
    name: 'dashboard',
    component: () => import('../views/DashboardView.vue'),
    meta: { requiresAuth: true, minRole: 'admin' },
  },
  {
    path: '/knowledge',
    name: 'knowledge',
    component: () => import('../views/KnowledgeView.vue'),
    meta: { requiresAuth: true, minRole: 'admin' },
  },
  {
    path: '/handoff',
    name: 'handoff',
    component: () => import('../views/HandoffView.vue'),
    meta: { requiresAuth: true, minRole: 'agent' },
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach((to, from, next) => {
  if (to.path === '/login') {
    next()
    return
  }

  if (to.meta.requiresAuth) {
    const role = getUserRole()
    if (!role) {
      next('/login')
      return
    }

    const required = to.meta.minRole || 'user'
    if ((ROLE_WEIGHT[role] || 0) < (ROLE_WEIGHT[required] || 0)) {
      next('/')
      return
    }
  }

  next()
})

export default router
