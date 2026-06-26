<template>
  <div class="handoff-view">
    <!-- Header -->
    <div class="handoff-header">
      <h1>👤 人工客服工作台</h1>
      <div class="header-actions">
        <span class="auto-refresh" :class="{ active: autoRefresh }">
          {{ autoRefresh ? '🟢 自动刷新' : '🔴 已暂停' }}
        </span>
        <button class="btn outline" @click="toggleAutoRefresh">
          {{ autoRefresh ? '暂停' : '自动' }}
        </button>
        <button class="btn primary" :disabled="refreshing" @click="refreshSessions">
          {{ refreshing ? '⏳' : '🔄 刷新' }}
        </button>
      </div>
    </div>

    <div class="handoff-body">
      <!-- Left Panel: Session List -->
      <div class="session-list-panel">
        <div class="panel-title">
          待处理会话
          <span class="count-badge">{{ sessions.length }}</span>
        </div>

        <div v-if="loading" class="panel-center">加载中...</div>
        <div v-else-if="sessions.length === 0" class="panel-center">
          <div class="empty-icon">✅</div>
          <p>暂无待处理会话</p>
          <p class="empty-hint">所有会话均由 AI 正常处理中</p>
        </div>
        <div v-else class="session-list">
          <div
            v-for="s in sessions"
            :key="s.session_id"
            class="session-card"
            :class="{ active: selectedId === s.session_id }"
            @click="selectSession(s.session_id)"
          >
            <div class="session-card-top">
              <span class="card-id">{{ s.session_id }}</span>
              <span class="card-count">{{ s.message_count }} 条</span>
            </div>
            <div class="session-card-meta">
              <span>{{ formatTime(s.created_at) }}</span>
              <span v-if="s.language">🌐 {{ s.language }}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- Right Panel: Messages + Reply -->
      <div class="chat-panel">
        <!-- No selection -->
        <div v-if="!selectedId" class="panel-center">
          <div class="empty-icon">💬</div>
          <p>选择一个会话查看对话记录</p>
        </div>

        <!-- Loading messages -->
        <div v-else-if="messagesLoading" class="panel-center">加载中...</div>

        <!-- Messages -->
        <template v-else>
          <div class="messages-header">
            <span class="messages-title">会话: {{ selectedId }}</span>
          </div>
          <div ref="msgListRef" class="messages-list">
            <div
              v-for="(msg, idx) in currentMessages"
              :key="idx"
              class="msg"
              :class="msg.role"
            >
              <div class="msg-avatar">{{ msg.role === 'user' ? '🧑' : '🤖' }}</div>
              <div class="msg-content">{{ msg.content }}</div>
            </div>
            <div v-if="currentMessages.length === 0" class="panel-center">暂无消息</div>
          </div>
          <div class="reply-area">
            <textarea
              v-model="replyText"
              class="reply-input"
              placeholder="输入客服回复..."
              rows="2"
              @keydown="onReplyKeydown"
            />
            <button
              class="send-btn"
              :disabled="!replyText.trim() || replySending"
              @click="sendReply"
            >
              {{ replySending ? '⏳' : '发送回复' }}
            </button>
          </div>
        </template>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, nextTick } from 'vue'
import { listHandoffSessions, getSession, sendAgentReply } from '../api/index.js'

// ── State ──────────────────────────────────────
const sessions = ref([])
const loading = ref(true)
const refreshing = ref(false)

const selectedId = ref(null)
const messagesLoading = ref(false)
const currentMessages = ref([])
const replyText = ref('')
const replySending = ref(false)

const autoRefresh = ref(true)
let pollTimer = null

const msgListRef = ref(null)

// ── Fetch Sessions ─────────────────────────────
async function refreshSessions() {
  refreshing.value = true
  try {
    const data = await listHandoffSessions()
    sessions.value = Array.isArray(data) ? data : []
  } catch {
    // keep old data
  } finally {
    refreshing.value = false
    loading.value = false
  }
}

// ── Select Session ─────────────────────────────
async function selectSession(id) {
  if (selectedId.value === id) return
  selectedId.value = id
  messagesLoading.value = true
  replyText.value = ''
  try {
    const session = await getSession(id)
    currentMessages.value = session.messages || []
    await nextTick()
    scrollToBottom()
  } catch {
    currentMessages.value = []
  } finally {
    messagesLoading.value = false
  }
}

// ── Send Reply ─────────────────────────────────
async function sendReply() {
  const text = replyText.value.trim()
  if (!text || replySending.value || !selectedId.value) return

  replySending.value = true
  try {
    await sendAgentReply(selectedId.value, text)
    currentMessages.value.push({ role: 'assistant', content: text })
    replyText.value = ''
    await nextTick()
    scrollToBottom()
  } catch {
    // ignore
  } finally {
    replySending.value = false
  }
}

function onReplyKeydown(e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    sendReply()
  }
}

// ── Auto Refresh ───────────────────────────────
function toggleAutoRefresh() {
  autoRefresh.value = !autoRefresh.value
  if (autoRefresh.value) {
    startPolling()
  } else {
    stopPolling()
  }
}

function startPolling() {
  stopPolling()
  pollTimer = setInterval(refreshSessions, 10000)
}

function stopPolling() {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

// ── UI ─────────────────────────────────────────
function scrollToBottom() {
  if (msgListRef.value) {
    msgListRef.value.scrollTop = msgListRef.value.scrollHeight
  }
}

function formatTime(iso) {
  if (!iso) return '-'
  return iso.slice(0, 19).replace('T', ' ')
}

// ── Init ───────────────────────────────────────
onMounted(() => {
  refreshSessions()
  startPolling()
})

onUnmounted(() => {
  stopPolling()
})
</script>

<style scoped>
.handoff-view {
  height: 100%;
  display: flex;
  flex-direction: column;
}

/* ── Header ──────────────────────────────────── */
.handoff-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 24px;
  border-bottom: 1px solid var(--border);
  background: var(--surface);
  flex-shrink: 0;
}
.handoff-header h1 { font-size: 18px; font-weight: 600; }
.header-actions { display: flex; align-items: center; gap: 10px; }
.auto-refresh { font-size: 12px; color: var(--text-light); }
.auto-refresh.active { color: var(--green); }

.btn {
  padding: 7px 16px;
  border-radius: var(--radius-sm);
  font-size: 13px;
  cursor: pointer;
  font-weight: 500;
  border: none;
  transition: all 0.15s;
  white-space: nowrap;
}
.btn.primary { background: var(--primary); color: #fff; }
.btn.primary:hover { background: var(--primary-hover); }
.btn.primary:disabled { opacity: 0.5; cursor: not-allowed; }
.btn.outline { background: transparent; color: var(--text); border: 1px solid var(--border); }
.btn.outline:hover { background: var(--surface-hover); }

/* ── Body: two-panel ─────────────────────────── */
.handoff-body {
  flex: 1;
  display: flex;
  overflow: hidden;
}

/* ── Left Panel ──────────────────────────────── */
.session-list-panel {
  width: 280px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  background: var(--surface);
  border-right: 1px solid var(--border);
}
.panel-title {
  padding: 14px 16px;
  font-size: 14px;
  font-weight: 600;
  border-bottom: 1px solid var(--border);
  display: flex;
  align-items: center;
  gap: 8px;
}
.count-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 22px;
  height: 22px;
  padding: 0 6px;
  border-radius: 11px;
  background: var(--primary);
  color: #fff;
  font-size: 12px;
  font-weight: 600;
}

.session-list {
  flex: 1;
  overflow-y: auto;
  padding: 8px;
}
.session-card {
  padding: 12px;
  border-radius: var(--radius-sm);
  cursor: pointer;
  border: 1px solid transparent;
  margin-bottom: 4px;
  transition: all 0.15s;
}
.session-card:hover { background: var(--surface-hover); }
.session-card.active {
  border-color: var(--primary);
  background: var(--primary-light);
}
.session-card-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 4px;
}
.card-id {
  font-family: monospace;
  font-size: 12px;
  color: var(--text);
  font-weight: 500;
}
.card-count { font-size: 11px; color: var(--text-light); }
.session-card-meta {
  display: flex;
  gap: 8px;
  font-size: 11px;
  color: var(--text-light);
}

/* ── Right Panel ─────────────────────────────── */
.chat-panel {
  flex: 1;
  display: flex;
  flex-direction: column;
  background: var(--surface);
}

.messages-header {
  padding: 12px 20px;
  border-bottom: 1px solid var(--border);
  font-size: 13px;
  color: var(--text-secondary);
  font-family: monospace;
  flex-shrink: 0;
}

.messages-list {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  background: var(--bg);
}

.msg { display: flex; gap: 10px; max-width: 85%; }
.msg.user { align-self: flex-end; flex-direction: row-reverse; }
.msg-avatar { flex-shrink: 0; font-size: 20px; }
.msg-content {
  padding: 10px 14px;
  border-radius: var(--radius);
  font-size: 14px;
  line-height: 1.6;
  word-break: break-word;
}
.msg.user .msg-content {
  background: var(--primary);
  color: #fff;
  border-bottom-right-radius: 4px;
}
.msg.assistant .msg-content {
  background: var(--surface);
  color: var(--text);
  box-shadow: var(--shadow);
  border-bottom-left-radius: 4px;
}

/* ── Reply Area ──────────────────────────────── */
.reply-area {
  display: flex;
  gap: 10px;
  padding: 14px 20px;
  border-top: 1px solid var(--border);
  background: var(--surface);
  flex-shrink: 0;
}
.reply-input {
  flex: 1;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 10px 14px;
  font-size: 14px;
  font-family: inherit;
  resize: none;
  outline: none;
  background: var(--bg);
  color: var(--text);
  line-height: 1.5;
  transition: border-color 0.15s;
}
.reply-input:focus { border-color: var(--primary); }
.send-btn {
  background: var(--primary);
  color: #fff;
  border: none;
  border-radius: var(--radius-sm);
  padding: 0 24px;
  font-size: 14px;
  cursor: pointer;
  font-weight: 500;
  transition: background 0.15s;
  white-space: nowrap;
}
.send-btn:hover { background: var(--primary-hover); }
.send-btn:disabled { opacity: 0.5; cursor: not-allowed; }

/* ── Shared ──────────────────────────────────── */
.panel-center {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: var(--text-secondary);
  font-size: 14px;
  gap: 8px;
  padding: 20px;
}
.empty-icon { font-size: 36px; }
.empty-hint { font-size: 12px; color: var(--text-light); }
</style>
