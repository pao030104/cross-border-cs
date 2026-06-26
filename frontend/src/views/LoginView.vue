<template>
  <div class="login-page">
    <div class="login-card">
      <div class="login-brand">
        <span class="brand-icon">🌐</span>
        <span class="brand-text">CS 客服</span>
        <span class="brand-desc">跨境电商多语言售后客服系统</span>
      </div>

      <div v-if="!showRegister" class="login-form">
        <h2>登录</h2>
        <div class="form-group">
          <label>用户名</label>
          <input v-model="form.username" class="form-input" placeholder="输入用户名" @keydown.enter="doLogin" />
        </div>
        <div class="form-group">
          <label>密码</label>
          <input v-model="form.password" type="password" class="form-input" placeholder="输入密码" @keydown.enter="doLogin" />
        </div>
        <div v-if="error" class="form-error">{{ error }}</div>
        <button class="login-btn" :disabled="loading" @click="doLogin">
          {{ loading ? '登录中...' : '登 录' }}
        </button>
        <p class="form-footer">
          演示账号: admin / admin123 &nbsp;|&nbsp; agent / agent123
        </p>
      </div>

      <div v-else class="login-form">
        <h2>注册新账号</h2>
        <div class="form-group">
          <label>用户名</label>
          <input v-model="reg.username" class="form-input" placeholder="输入用户名" />
        </div>
        <div class="form-group">
          <label>密码</label>
          <input v-model="reg.password" type="password" class="form-input" placeholder="输入密码" />
        </div>
        <div class="form-group">
          <label>角色</label>
          <select v-model="reg.role" class="form-input">
            <option value="user">用户</option>
            <option value="agent">客服</option>
            <option value="admin">管理员</option>
          </select>
        </div>
        <div v-if="regError" class="form-error">{{ regError }}</div>
        <button class="login-btn" :disabled="regLoading" @click="doRegister">
          {{ regLoading ? '注册中...' : '注 册' }}
        </button>
        <p class="form-footer">
          <a href="#" @click.prevent="showRegister = false">← 返回登录</a>
        </p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { login, register } from '../api/index.js'

const router = useRouter()
const showRegister = ref(false)

// ── Login ─────────────────────────
const form = reactive({ username: '', password: '' })
const loading = ref(false)
const error = ref('')

async function doLogin() {
  if (!form.username.trim() || !form.password.trim()) {
    error.value = '请输入用户名和密码'
    return
  }
  error.value = ''
  loading.value = true
  try {
    const data = await login(form.username.trim(), form.password)
    localStorage.setItem('cs_token', data.token)
    localStorage.setItem('cs_user', JSON.stringify(data.user))
    router.push('/')
  } catch (e) {
    error.value = e.response?.data?.detail || '登录失败，请重试'
  } finally {
    loading.value = false
  }
}

// ── Register ──────────────────────
const reg = reactive({ username: '', password: '', role: 'user' })
const regLoading = ref(false)
const regError = ref('')

async function doRegister() {
  if (!reg.username.trim() || !reg.password.trim()) {
    regError.value = '请填写所有字段'
    return
  }
  regError.value = ''
  regLoading.value = true
  try {
    await register(reg.username.trim(), reg.password, reg.role)
    showRegister.value = false
    form.username = reg.username
    form.password = reg.password
    reg.username = ''
    reg.password = ''
    error.value = ''
    // Auto login after register
    await doLogin()
  } catch (e) {
    regError.value = e.response?.data?.detail || '注册失败'
  } finally {
    regLoading.value = false
  }
}
</script>

<style scoped>
.login-page {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--bg);
}

.login-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  box-shadow: var(--shadow-lg);
  width: 400px;
  max-width: 90vw;
  padding: 40px 36px;
}

.login-brand {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  margin-bottom: 32px;
}
.brand-icon { font-size: 36px; }
.brand-text { font-size: 20px; font-weight: 700; color: var(--text); }
.brand-desc { font-size: 12px; color: var(--text-light); }

.login-form h2 {
  font-size: 18px;
  font-weight: 600;
  margin-bottom: 20px;
  color: var(--text);
}

.form-group { margin-bottom: 16px; }
.form-group label {
  display: block;
  font-size: 13px;
  font-weight: 500;
  margin-bottom: 5px;
  color: var(--text-secondary);
}
.form-input {
  width: 100%;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 10px 14px;
  font-size: 14px;
  background: var(--bg);
  color: var(--text);
  outline: none;
  transition: border-color 0.15s;
}
.form-input:focus { border-color: var(--primary); }

.form-error {
  color: var(--red);
  font-size: 13px;
  margin-bottom: 12px;
}

.login-btn {
  width: 100%;
  padding: 11px;
  background: var(--primary);
  color: #fff;
  border: none;
  border-radius: var(--radius-sm);
  font-size: 15px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s;
}
.login-btn:hover { background: var(--primary-hover); }
.login-btn:disabled { opacity: 0.6; cursor: not-allowed; }

.form-footer {
  margin-top: 16px;
  font-size: 12px;
  color: var(--text-light);
  text-align: center;
}
.form-footer a { color: var(--primary); text-decoration: none; }
.form-footer a:hover { text-decoration: underline; }
</style>
