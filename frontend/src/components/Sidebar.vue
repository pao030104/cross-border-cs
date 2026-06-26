<template>
  <aside class="sidebar">
    <div class="sidebar-brand">
      <span class="brand-icon">🌐</span>
      <span class="brand-text">CS 客服</span>
    </div>

    <nav class="sidebar-nav">
      <!-- 聊天始终可见（公开） -->
      <router-link to="/" class="nav-item" :class="{ active: $route.path === '/' }">
        <span class="nav-icon">&#128172;</span>
        <span class="nav-label">聊天</span>
      </router-link>

      <!-- 以下仅登录后按角色显示 -->
      <template v-if="user">
        <div class="nav-divider"></div>
        <router-link v-if="checkRole('admin')" to="/dashboard" class="nav-item" :class="{ active: $route.path === '/dashboard' }">
          <span class="nav-icon">&#128202;</span>
          <span class="nav-label">数据面板</span>
        </router-link>
        <router-link v-if="checkRole('admin')" to="/knowledge" class="nav-item" :class="{ active: $route.path === '/knowledge' }">
          <span class="nav-icon">&#128218;</span>
          <span class="nav-label">知识库</span>
        </router-link>
        <router-link v-if="checkRole('agent')" to="/handoff" class="nav-item" :class="{ active: $route.path === '/handoff' }">
          <span class="nav-icon">&#128100;</span>
          <span class="nav-label">人工客服</span>
        </router-link>
      </template>
    </nav>

    <div class="sidebar-footer">
      <div class="status-indicator" :class="handoffCount > 0 && user ? 'has-handoff' : ''">
        <span class="status-dot"></span>
        <span>{{ handoffCount > 0 && user ? `${handoffCount} 待处理` : '系统正常' }}</span>
      </div>
      <div class="user-info">
        <template v-if="user">
          <span class="user-role">{{ roleLabel }}</span>
          <button class="logout-btn" @click="logout">退出</button>
        </template>
        <router-link v-else to="/login" class="login-link">登录</router-link>
      </div>
    </div>
  </aside>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'

defineProps({ handoffCount: { type: Number, default: 0 } })

const router = useRouter()

// ── User ────────────────────────────────────────
const user = ref(null)

onMounted(() => {
  try {
    const raw = localStorage.getItem('cs_user')
    if (raw) user.value = JSON.parse(raw)
  } catch { /* ignore */ }
})

const roleLabel = computed(() => {
  const map = { admin: '管理员', agent: '客服', user: '用户' }
  return map[user.value?.role] || '访客'
})

function checkRole(minRole) {
  if (!user.value) return false
  const weight = { admin: 3, agent: 2, user: 1 }
  return (weight[user.value.role] || 0) >= (weight[minRole] || 99)
}

function logout() {
  localStorage.removeItem('cs_token')
  localStorage.removeItem('cs_user')
  window.location.href = '/'
}
</script>

<style scoped>
.sidebar {
  width: var(--sidebar-w);
  height: 100%;
  background: var(--sidebar-bg);
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
  overflow: hidden;
}

.sidebar-brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 20px 20px 24px;
  border-bottom: 1px solid rgba(255,255,255,.06);
}
.brand-icon { font-size: 22px; }
.brand-text {
  font-size: 16px;
  font-weight: 600;
  color: #fff;
}

.sidebar-nav {
  flex: 1;
  padding: 12px 10px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.nav-divider {
  height: 1px;
  background: rgba(255,255,255,.08);
  margin: 6px 14px;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 11px 14px;
  border-radius: var(--radius-sm);
  color: var(--text-sidebar);
  font-size: 14px;
  transition: all .15s;
  text-decoration: none;
}
.nav-item:hover {
  background: var(--sidebar-hover);
  color: #fff;
}
.nav-item.active {
  background: var(--sidebar-active);
  color: #fff;
  font-weight: 500;
}
.nav-icon { font-size: 18px; width: 22px; text-align: center; line-height: 1; }

.sidebar-footer {
  padding: 16px 14px;
  border-top: 1px solid rgba(255,255,255,.06);
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.status-indicator {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: var(--text-light);
}
.status-dot {
  width: 8px; height: 8px; border-radius: 50%;
  background: var(--green);
}
.has-handoff .status-dot { background: var(--amber); animation: pulse 2s infinite; }
@keyframes pulse { 0%,100% { opacity: 1; } 50% { opacity: .4; } }

.user-info {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-top: 8px;
  border-top: 1px solid rgba(255,255,255,.06);
}
.user-role { font-size: 12px; color: var(--text-light); }
.login-link {
  font-size: 12px;
  color: var(--primary);
  text-decoration: none;
  padding: 3px 10px;
  border: 1px solid var(--primary);
  border-radius: 4px;
  transition: all .15s;
}
.login-link:hover { background: var(--primary); color: #fff; }
.logout-btn {
  background: none;
  border: 1px solid rgba(255,255,255,.15);
  border-radius: 4px;
  padding: 3px 10px;
  font-size: 11px;
  cursor: pointer;
  color: var(--text-light);
  transition: all .15s;
}
.logout-btn:hover {
  background: rgba(255,255,255,.1);
  color: #fff;
}
</style>
