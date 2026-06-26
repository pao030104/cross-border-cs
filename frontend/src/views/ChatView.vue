<template>
  <div class="chat-view">
    <!-- █ Header █ -->
    <div class="chat-header">
      <div class="header-left">
        <h1 class="header-title">💬 聊天</h1>
        <span class="status-badge" :class="sessionStatus">
          {{ sessionStatus === 'human' ? '👤 人工服务中' : '🤖 AI 在线' }}
        </span>
      </div>
      <div class="header-actions">
        <button class="btn-icon" :disabled="sending" title="新会话" @click="newSession">✚</button>
        <button class="btn-icon" title="历史会话" @click="toggleHistory">📋</button>
      </div>
    </div>

    <!-- █ Messages █ -->
    <div ref="messagesRef" class="messages" @scroll.passive="onScroll">
      <!-- Empty state -->
      <div v-if="messages.length === 0 && !loading" class="empty-state">
        <div class="empty-icon">🌐</div>
        <p class="empty-text">输入你的问题开始对话</p>
        <p class="empty-hint">支持多语言 · 知识库辅助 · 转人工客服</p>
      </div>
      <div v-if="loading" class="empty-state">
        <div class="loading-spinner" />
        <p class="empty-text">加载中...</p>
      </div>

      <!-- Message list -->
      <div
        v-for="(msg, idx) in messages"
        :key="idx"
        class="msg"
        :class="[msg.role, { streaming: msg.streaming }]"
      >
        <!-- User -->
        <template v-if="msg.role === 'user'">
          <div class="bubble user-bubble">{{ msg.content }}</div>
        </template>

        <!-- Assistant / Streaming -->
        <template v-if="msg.role === 'assistant' || msg.role === 'streaming'">
          <div class="bubble ai-bubble" v-html="renderMarkdown(msg.displayContent || '')" />
          <div v-if="msg.meta && msg.meta.length" class="meta">
            <span
              v-for="(tag, ti) in msg.meta"
              :key="ti"
              class="tag"
              :class="tag.type"
            >{{ tag.label }}</span>
          </div>
          <!-- Action buttons -->
          <div v-if="!msg.streaming" class="msg-actions">
            <button class="action-btn" title="复制" @click="copyMessage(msg.fullContent)">📋</button>
            <button
              v-if="sessionStatus !== 'human' && !msg.handoffSuggested"
              class="action-btn"
              title="好评"
              @click="rateMessage(idx, 'good')"
            >👍</button>
            <button
              v-if="sessionStatus !== 'human' && !msg.handoffSuggested"
              class="action-btn"
              title="差评"
              @click="rateMessage(idx, 'bad')"
            >👎</button>
          </div>
          <!-- Handoff button -->
          <button
            v-if="msg.handoffSuggested && sessionStatus !== 'human' && !msg.handoffDone"
            class="handoff-btn"
            :disabled="handoffLoading"
            @click="requestHandoff(idx)"
          >{{ handoffLoading ? '⏳ 转接中...' : '📞 转人工客服' }}</button>
        </template>

        <!-- System -->
        <template v-if="msg.role === 'system'">
          <div class="bubble system-bubble">{{ msg.content }}</div>
        </template>
      </div>
    </div>

    <!-- █ Input █ -->
    <div class="input-area">
      <textarea
        ref="inputRef"
        v-model="inputText"
        class="input-box"
        :placeholder="sessionStatus === 'human' ? '已转人工客服，请等待回复...' : '输入你的问题（支持多语言）...'"
        :disabled="sending || sessionStatus === 'human'"
        rows="1"
        @keydown="onKeyDown"
        @input="autoResize"
      />
      <button
        class="send-btn"
        :disabled="!inputText.trim() || sending || sessionStatus === 'human'"
        @click="sendMessage"
      >{{ sending ? '⏳' : '发送' }}</button>
    </div>

    <!-- █ History panel █ -->
    <transition name="fade">
      <div v-if="historyOpen" class="history-overlay" @click="toggleHistory" />
    </transition>
    <div class="history-panel" :class="{ open: historyOpen }">
      <div class="history-panel-header">
        <h2>📋 历史会话</h2>
        <button class="close-btn" @click="toggleHistory">✕</button>
      </div>
      <div v-if="historyLoading" class="history-center">加载中...</div>
      <div v-else-if="historySessions.length === 0" class="history-center">暂无会话记录</div>
      <div
        v-for="s in historySessions"
        :key="s.session_id"
        class="history-item"
        :class="{ active: s.session_id === sessionId }"
        @click="loadSession(s.session_id)"
      >
        <div class="history-item-top">
          <span>💬 {{ s.message_count }} 条消息</span>
          <span v-if="s.status === 'human'" class="human-tag">人工</span>
        </div>
        <div class="history-item-time">{{ formatTime(s.created_at) }}</div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, nextTick, onMounted, watch } from 'vue'
import { marked } from 'marked'
import {
  createSession, getSession, listSessions,
  addFeedback, markHandoff,
} from '../api/index.js'

marked.setOptions({ breaks: true, gfm: true })

// ── State ──────────────────────────────────────
const sessionId = ref('')
const messages = ref([])
const inputText = ref('')
const sending = ref(false)
const loading = ref(true)
const sessionStatus = ref('ai')
const handoffLoading = ref(false)

const historyOpen = ref(false)
const historySessions = ref([])
const historyLoading = ref(false)

const messagesRef = ref(null)
const inputRef = ref(null)

// ── Computed ───────────────────────────────────
const chatHistory = computed(() => {
  const h = []
  for (const m of messages.value) {
    if (m.role === 'user') h.push({ role: 'user', content: m.content })
    else if (m.role === 'assistant' && !m.streaming) h.push({ role: 'assistant', content: m.fullContent })
  }
  return h
})

// ── Init ───────────────────────────────────────
onMounted(async () => {
  try {
    const data = await createSession()
    sessionId.value = data.session_id
  } catch {
    messages.value.push({ role: 'system', content: '无法创建会话，请检查后端服务是否运行。' })
  }
  loading.value = false
  inputRef.value?.focus()
})

// ── Send ───────────────────────────────────────
async function sendMessage() {
  const text = inputText.value.trim()
  if (!text || sending.value || sessionStatus.value === 'human') return

  inputText.value = ''
  sending.value = true

  // Add user message
  messages.value.push({ role: 'user', content: text })

  // Create streaming placeholder
  const aiMsg = {
    role: 'streaming',
    displayContent: '',
    fullContent: '',
    streaming: true,
    meta: [],
    handoffSuggested: false,
    handoffDone: false,
  }
  messages.value.push(aiMsg)
  scrollToBottom()

  let collectedTokens = []

  try {
    const resp = await fetch('/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        message: text,
        session_id: sessionId.value,
        history: chatHistory.value,
      }),
    })

    if (!resp.ok) {
      aiMsg.displayContent = '请求失败，请重试。'
      aiMsg.streaming = false
      aiMsg.role = 'assistant'
      return
    }

    const reader = resp.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''

      let currentEvent = ''
      for (const line of lines) {
        if (line.startsWith('event: ')) {
          currentEvent = line.slice(7).trim()
        } else if (line.startsWith('data: ')) {
          try {
            const event = JSON.parse(line.slice(6))
            handleSSEEvent(event, aiMsg, collectedTokens)
          } catch {
            // Skip incomplete data
          }
        }
      }
    }

    // Stream complete
    aiMsg.role = 'assistant'
    aiMsg.streaming = false
    aiMsg.fullContent = aiMsg.displayContent
    scrollToBottom()
  } catch (err) {
    aiMsg.displayContent = '连接失败，请检查网络后重试。'
    aiMsg.role = 'assistant'
    aiMsg.streaming = false
  } finally {
    sending.value = false
  }
}

function handleSSEEvent(event, aiMsg, collectedTokens) {
  switch (event.type) {
    case 'token':
      collectedTokens.push(event.data)
      aiMsg.displayContent = collectedTokens.join('')
      scrollToBottom()
      break

    case 'token_clear':
      // Handoff scenario: replace accumulated text
      collectedTokens.length = 0
      aiMsg.displayContent = event.data
      break

    case 'rag_sources': {
      const titles = event.data.map(s => s.title).join(' · ')
      aiMsg.meta.push({ type: 'kb', label: `📚 ${titles}` })
      break
    }

    case 'tool_call': {
      const nameMap = { get_order_status: '订单', get_tracking_info: '物流', get_refund_policy: '退款' }
      const label = nameMap[event.data.tool_name] || event.data.tool_name
      aiMsg.meta.push({ type: 'tool', label: `🔧 ${label}` })
      break
    }

    case 'metadata':
      aiMsg.meta.push({ type: 'lang', label: `🌐 ${event.data.language_name || event.data.language}` })
      aiMsg.meta.push({ type: 'latency', label: `⏱ ${event.data.latency_ms}ms` })
      break

    case 'handoff':
      aiMsg.handoffSuggested = true
      break

    case 'error':
      aiMsg.displayContent = `❌ ${event.data}`
      break
  }
}

// ── Session ────────────────────────────────────
async function newSession() {
  if (sending.value) return
  messages.value = []
  sessionStatus.value = 'ai'
  try {
    const data = await createSession()
    sessionId.value = data.session_id
  } catch {
    messages.value.push({ role: 'system', content: '无法创建新会话。' })
  }
  inputRef.value?.focus()
}

async function loadSession(id) {
  if (sending.value) return
  historyOpen.value = false
  try {
    loading.value = true
    const session = await getSession(id)
    if (!session) return
    sessionId.value = session.session_id
    sessionStatus.value = session.status || 'ai'
    messages.value = session.messages.map(m => ({
      role: m.role,
      content: m.content,
      fullContent: m.role === 'assistant' ? m.content : '',
      displayContent: m.role === 'assistant' ? m.content : '',
      streaming: false,
      meta: [],
      handoffSuggested: false,
      handoffDone: false,
    }))
  } catch {
    // ignore
  } finally {
    loading.value = false
    scrollToBottom()
  }
}

// ── History panel ──────────────────────────────
async function toggleHistory() {
  historyOpen.value = !historyOpen.value
  if (historyOpen.value && historySessions.value.length === 0) {
    historyLoading.value = true
    try {
      const data = await listSessions({ per_page: 100 })
      historySessions.value = data.sessions || []
    } catch {
      // ignore
    } finally {
      historyLoading.value = false
    }
  }
}

// ── Handoff ────────────────────────────────────
async function requestHandoff(msgIdx) {
  handoffLoading.value = true
  try {
    const data = await markHandoff(sessionId.value)
    if (data.ok) {
      sessionStatus.value = 'human'
      if (messages.value[msgIdx]) {
        messages.value[msgIdx].handoffDone = true
      }
      messages.value.push({ role: 'system', content: '🔄 已转接人工客服，请耐心等待。' })
      scrollToBottom()
    }
  } catch {
    // Keep button enabled for retry
  } finally {
    handoffLoading.value = false
  }
}

// ── Feedback ───────────────────────────────────
async function rateMessage(msgIdx, rating) {
  try {
    const msg = messages.value[msgIdx]
    if (!msg) return
    // Find the message index in the session's messages array
    // Count only user+assistant messages up to this point
    let msgIndex = 0
    for (let i = 0; i <= msgIdx; i++) {
      if (messages.value[i].role === 'user' || messages.value[i].role === 'assistant') {
        if (i < msgIdx) msgIndex++
      }
    }
    await addFeedback(sessionId.value, msgIndex, rating)
  } catch {
    // ignore
  }
}

// ── Utilities ──────────────────────────────────
function renderMarkdown(text) {
  if (!text) return ''
  return marked.parse(text)
}

function copyMessage(text) {
  navigator.clipboard.writeText(text).catch(() => {})
}

function autoResize(e) {
  const el = e.target
  el.style.height = 'auto'
  el.style.height = Math.min(el.scrollHeight, 120) + 'px'
}

function onKeyDown(e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    sendMessage()
  }
}

function scrollToBottom() {
  nextTick(() => {
    if (messagesRef.value) {
      messagesRef.value.scrollTop = messagesRef.value.scrollHeight
    }
  })
}

function onScroll() {
  // Could add auto-scroll lock detection here
}

function formatTime(iso) {
  if (!iso) return ''
  return iso.slice(0, 19).replace('T', ' ')
}
</script>

<style scoped>
/* ── Layout ─────────────────────────────────── */
.chat-view {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: var(--surface);
}

/* ── Header ─────────────────────────────────── */
.chat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 20px;
  border-bottom: 1px solid var(--border);
  flex-shrink: 0;
  background: var(--surface);
}
.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}
.header-title {
  font-size: 16px;
  font-weight: 600;
  color: var(--text);
}
.status-badge {
  font-size: 12px;
  padding: 2px 10px;
  border-radius: 12px;
  font-weight: 500;
}
.status-badge.ai {
  background: var(--primary-light);
  color: var(--primary);
}
.status-badge.human {
  background: #fef2f2;
  color: var(--red);
}
@media (prefers-color-scheme: dark) {
  .status-badge.human { background: #3b1010; }
}

.header-actions {
  display: flex;
  gap: 6px;
}
.btn-icon {
  width: 34px;
  height: 34px;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface);
  color: var(--text);
  font-size: 16px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.15s;
}
.btn-icon:hover { background: var(--surface-hover); }
.btn-icon:disabled { opacity: 0.4; cursor: not-allowed; }

/* ── Messages ───────────────────────────────── */
.messages {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.messages:empty::after {
  display: none;
}

.empty-state {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: var(--text-secondary);
  gap: 8px;
}
.empty-icon { font-size: 48px; }
.empty-text { font-size: 16px; font-weight: 500; color: var(--text); }
.empty-hint { font-size: 13px; color: var(--text-light); }

.loading-spinner {
  width: 32px; height: 32px;
  border: 3px solid var(--border);
  border-top-color: var(--primary);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }

/* ── Message bubbles ────────────────────────── */
.msg { max-width: 80%; animation: fadeIn 0.2s; }
@keyframes fadeIn { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: translateY(0); } }
.msg.user { align-self: flex-end; }
.msg.assistant, .msg.streaming { align-self: flex-start; }

.bubble {
  padding: 10px 16px;
  border-radius: var(--radius);
  line-height: 1.65;
  font-size: 14px;
  word-wrap: break-word;
}
.user-bubble {
  background: var(--primary);
  color: #fff;
  border-bottom-right-radius: 4px;
}
.ai-bubble {
  background: var(--bg);
  color: var(--text);
  border-bottom-left-radius: 4px;
}
.ai-bubble :deep(p) { margin: 0 0 8px; }
.ai-bubble :deep(p:last-child) { margin-bottom: 0; }
.ai-bubble :deep(ul), .ai-bubble :deep(ol) { padding-left: 20px; margin: 4px 0; }
.ai-bubble :deep(li) { margin: 2px 0; }
.ai-bubble :deep(strong) { font-weight: 600; }
.ai-bubble :deep(code) {
  background: var(--border);
  padding: 1px 5px;
  border-radius: 3px;
  font-size: 13px;
}
.ai-bubble :deep(pre) {
  background: #1e1e2e;
  color: #cdd6f4;
  padding: 12px;
  border-radius: var(--radius-sm);
  overflow-x: auto;
  margin: 8px 0;
}
.ai-bubble :deep(pre code) {
  background: none;
  padding: 0;
  font-size: 13px;
}

/* streaming cursor */
.msg.streaming .ai-bubble::after {
  content: '▌';
  animation: blink 0.8s infinite;
  margin-left: 2px;
}
@keyframes blink { 50% { opacity: 0; } }

/* System message */
.msg.system { align-self: center; max-width: 90%; }
.system-bubble {
  background: var(--border);
  color: var(--text-secondary);
  font-size: 13px;
  text-align: center;
  padding: 6px 20px;
  border-radius: 20px;
}

/* Meta tags */
.meta {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 10px;
  margin-top: 6px;
}
.tag {
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 4px;
  background: var(--border);
  color: var(--text-secondary);
}
.tag.kb { background: #dbeafe; color: #1e40af; }
.tag.tool { background: #fef3c7; color: #92400e; }
.tag.lang { background: #ecfdf5; color: #065f46; }
.tag.latency { background: #f5f5f5; color: #6b7280; }
@media (prefers-color-scheme: dark) {
  .tag.kb { background: #1e3a5f; color: #93c5fd; }
  .tag.tool { background: #422006; color: #fcd34d; }
  .tag.lang { background: #064e3b; color: #6ee7b7; }
  .tag.latency { background: #1f2937; color: #9ca3af; }
}

/* Action buttons */
.msg-actions {
  display: flex;
  gap: 4px;
  margin-top: 4px;
  opacity: 0;
  transition: opacity 0.15s;
}
.msg:hover .msg-actions { opacity: 1; }
.action-btn {
  background: none;
  border: 1px solid var(--border);
  border-radius: 4px;
  padding: 2px 8px;
  font-size: 14px;
  cursor: pointer;
  color: var(--text-secondary);
  transition: all 0.15s;
}
.action-btn:hover { background: var(--surface-hover); color: var(--text); }

/* Handoff button */
.handoff-btn {
  margin-top: 8px;
  background: var(--red);
  color: #fff;
  border: none;
  border-radius: var(--radius-sm);
  padding: 7px 16px;
  font-size: 13px;
  cursor: pointer;
  font-weight: 500;
  transition: background 0.15s;
}
.handoff-btn:hover { background: #dc2626; }
.handoff-btn:disabled { background: #6b7280; cursor: not-allowed; }

/* ── Input ──────────────────────────────────── */
.input-area {
  display: flex;
  gap: 10px;
  padding: 14px 20px;
  border-top: 1px solid var(--border);
  background: var(--surface);
  flex-shrink: 0;
}
.input-box {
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
  min-height: 42px;
  max-height: 120px;
  line-height: 1.5;
  transition: border-color 0.15s;
}
.input-box:focus { border-color: var(--primary); }
.input-box:disabled { opacity: 0.6; }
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

/* ── History panel ──────────────────────────── */
.history-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0,0,0,0.3);
  z-index: 100;
}
.history-panel {
  position: fixed;
  top: 0;
  right: 0;
  bottom: 0;
  width: 340px;
  max-width: 85vw;
  background: var(--surface);
  z-index: 101;
  transform: translateX(100%);
  transition: transform 0.25s;
  padding: 20px;
  overflow-y: auto;
  box-shadow: -4px 0 16px rgba(0,0,0,0.12);
}
.history-panel.open { transform: translateX(0); }
.history-panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
}
.history-panel-header h2 { font-size: 16px; font-weight: 600; }
.close-btn {
  background: none;
  border: none;
  font-size: 18px;
  cursor: pointer;
  color: var(--text);
  padding: 4px;
}
.history-center {
  text-align: center;
  color: var(--text-secondary);
  font-size: 14px;
  padding: 40px 0;
}
.history-item {
  padding: 12px;
  border-radius: var(--radius-sm);
  cursor: pointer;
  border: 1px solid var(--border);
  margin-bottom: 8px;
  transition: all 0.15s;
}
.history-item:hover { background: var(--surface-hover); }
.history-item.active { border-color: var(--primary); background: var(--primary-light); }
.history-item-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 14px;
}
.human-tag {
  font-size: 11px;
  padding: 1px 8px;
  border-radius: 8px;
  background: #fef2f2;
  color: var(--red);
}
@media (prefers-color-scheme: dark) {
  .human-tag { background: #3b1010; }
}
.history-item-time {
  font-size: 12px;
  color: var(--text-light);
  margin-top: 4px;
}

/* ── Transitions ────────────────────────────── */
.fade-enter-active, .fade-leave-active { transition: opacity 0.2s; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
</style>
