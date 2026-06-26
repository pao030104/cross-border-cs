<template>
  <div class="dashboard-view">
    <!-- Stats Cards -->
    <div class="stats-row">
      <div class="stat-card">
        <div class="stat-value">{{ stats.total_sessions }}</div>
        <div class="stat-label">总会话数</div>
      </div>
      <div class="stat-card">
        <div class="stat-value">{{ stats.satisfaction_rate }}%</div>
        <div class="stat-label">满意率</div>
      </div>
      <div class="stat-card">
        <div class="stat-value">{{ stats.handoff_rate }}%</div>
        <div class="stat-label">转人工率</div>
      </div>
      <div class="stat-card">
        <div class="stat-value">{{ formatMs(stats.avg_response_time_ms) }}</div>
        <div class="stat-label">平均响应</div>
      </div>
      <div class="stat-card">
        <div class="stat-value">{{ stats.sessions_today }}</div>
        <div class="stat-label">今日会话</div>
      </div>
    </div>

    <!-- Charts Row -->
    <div class="charts-row">
      <div class="chart-card">
        <h3 class="chart-title">🌐 语言分布</h3>
        <div v-if="langEntries.length === 0" class="chart-empty">暂无数据</div>
        <div v-else class="bar-chart">
          <div v-for="l in langEntries" :key="l.code" class="bar-row">
            <span class="bar-label">{{ l.code.toUpperCase() }}</span>
            <div class="bar-track">
              <div class="bar-fill" :style="{ width: l.pct + '%' }" />
            </div>
            <span class="bar-count">{{ l.count }}</span>
          </div>
        </div>
      </div>
      <div class="chart-card">
        <h3 class="chart-title">💬 反馈分布</h3>
        <div v-if="stats.feedback_good + stats.feedback_bad === 0" class="chart-empty">暂无反馈</div>
        <div v-else class="feedback-chart">
          <div class="feedback-item">
            <span class="feedback-label">👍 好评</span>
            <div class="feedback-track">
              <div class="feedback-fill good" :style="{ width: goodPct + '%' }" />
            </div>
            <span class="feedback-count">{{ stats.feedback_good }}</span>
          </div>
          <div class="feedback-item">
            <span class="feedback-label">👎 差评</span>
            <div class="feedback-track">
              <div class="feedback-fill bad" :style="{ width: badPct + '%' }" />
            </div>
            <span class="feedback-count">{{ stats.feedback_bad }}</span>
          </div>
        </div>
      </div>
    </div>

    <!-- Filters -->
    <div class="filters-bar">
      <div class="filter-group">
        <label>状态</label>
        <select v-model="filterStatus" @change="fetchSessions(1)">
          <option value="all">全部</option>
          <option value="ai">AI</option>
          <option value="human">人工</option>
        </select>
      </div>
      <div class="filter-group">
        <label>每页</label>
        <select v-model="perPage" @change="fetchSessions(1)">
          <option :value="10">10</option>
          <option :value="25">25</option>
          <option :value="50">50</option>
        </select>
      </div>
      <span v-if="sessionsMeta.total" class="filter-total">
        共 {{ sessionsMeta.total }} 条
      </span>
    </div>

    <!-- Sessions Table -->
    <div class="table-wrap">
      <div v-if="sessionsLoading" class="table-empty">加载中...</div>
      <div v-else-if="sessions.length === 0" class="table-empty">暂无会话记录</div>
      <table v-else class="data-table">
        <thead>
          <tr>
            <th>会话 ID</th>
            <th>时间</th>
            <th>消息</th>
            <th>状态</th>
            <th>语言</th>
            <th>反馈</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="s in sessions" :key="s.session_id">
            <td class="cell-mono">{{ s.session_id }}</td>
            <td class="cell-time">{{ formatTime(s.created_at) }}</td>
            <td>{{ s.message_count }}</td>
            <td>
              <span class="status-tag" :class="s.status">{{ s.status === 'human' ? '人工' : 'AI' }}</span>
            </td>
            <td>{{ s.language || '-' }}</td>
            <td>
              <span v-if="s.feedback_count > 0" class="feedback-dot" title="有反馈">💬</span>
              <span v-else class="text-light">-</span>
            </td>
            <td class="cell-actions">
              <button class="table-btn" @click="viewSession(s.session_id)">查看</button>
              <button class="table-btn danger" @click="confirmDelete(s.session_id)">删除</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Pagination -->
    <div v-if="sessionsMeta.total_pages > 1" class="pagination">
      <button :disabled="sessionsMeta.page <= 1" @click="fetchSessions(sessionsMeta.page - 1)">‹</button>
      <span class="page-info">{{ sessionsMeta.page }} / {{ sessionsMeta.total_pages }}</span>
      <button :disabled="sessionsMeta.page >= sessionsMeta.total_pages" @click="fetchSessions(sessionsMeta.page + 1)">›</button>
    </div>

    <!-- View Session Modal -->
    <div v-if="viewModal.session" class="modal-overlay" @click.self="closeViewModal">
      <div class="modal session-modal">
        <div class="modal-header">
          <h3>会话详情 — {{ viewModal.session.session_id }}</h3>
          <button class="close-btn" @click="closeViewModal">✕</button>
        </div>
        <div class="session-msgs">
          <div
            v-for="(msg, idx) in viewModal.session.messages"
            :key="idx"
            class="session-msg"
            :class="msg.role"
          >
            <span class="msg-label">{{ msg.role === 'user' ? '🧑' : '🤖' }}</span>
            <div class="msg-content">{{ msg.content }}</div>
          </div>
          <div v-if="!viewModal.session.messages || viewModal.session.messages.length === 0" class="session-empty">
            暂无消息
          </div>
        </div>
        <div class="modal-footer">
          <span class="session-meta">状态: {{ viewModal.session.status === 'human' ? '人工' : 'AI' }}</span>
          <span class="session-meta">创建: {{ formatTime(viewModal.session.created_at) }}</span>
        </div>
      </div>
    </div>

    <!-- Delete Confirm Modal -->
    <div v-if="deleteTarget" class="modal-overlay" @click.self="cancelDelete">
      <div class="modal confirm-modal">
        <h3>确认删除</h3>
        <p>确定要删除会话 <strong>{{ deleteTarget }}</strong> 吗？此操作不可撤销。</p>
        <div class="modal-actions">
          <button class="btn secondary" @click="cancelDelete" :disabled="deleting">取消</button>
          <button class="btn danger" @click="doDelete" :disabled="deleting">
            {{ deleting ? '删除中...' : '确认删除' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { getSessionStats, listSessions, getSession, deleteSession } from '../api/index.js'

// ── Stats ──────────────────────────────────────
const stats = reactive({
  total_sessions: 0, total_messages: 0,
  satisfaction_rate: 0, handoff_rate: 0,
  avg_response_time_ms: 0,
  sessions_today: 0, sessions_this_week: 0,
  feedback_good: 0, feedback_bad: 0,
  language_distribution: {},
})

const langEntries = computed(() => {
  const dist = stats.language_distribution || {}
  const entries = Object.entries(dist).map(([code, count]) => ({ code, count }))
  const max = Math.max(...entries.map(e => e.count), 1)
  return entries.map(e => ({ ...e, pct: Math.round((e.count / max) * 100) }))
})

const goodPct = computed(() => {
  const total = stats.feedback_good + stats.feedback_bad
  return total === 0 ? 0 : Math.round((stats.feedback_good / total) * 100)
})
const badPct = computed(() => {
  const total = stats.feedback_good + stats.feedback_bad
  return total === 0 ? 0 : Math.round((stats.feedback_bad / total) * 100)
})

// ── Sessions ───────────────────────────────────
const sessions = ref([])
const sessionsLoading = ref(true)
const sessionsMeta = reactive({ page: 1, total_pages: 1, total: 0 })
const filterStatus = ref('all')
const perPage = ref(50)

async function fetchSessions(page = 1) {
  sessionsLoading.value = true
  try {
    const data = await listSessions({ page, per_page: perPage.value, status: filterStatus.value })
    sessions.value = data.sessions || []
    sessionsMeta.page = data.page || 1
    sessionsMeta.total_pages = data.total_pages || 1
    sessionsMeta.total = data.total || 0
  } catch {
    sessions.value = []
  } finally {
    sessionsLoading.value = false
  }
}

// ── View Modal ─────────────────────────────────
const viewModal = reactive({ session: null })

async function viewSession(id) {
  try {
    const session = await getSession(id)
    viewModal.session = session
  } catch {
    // ignore
  }
}

function closeViewModal() {
  viewModal.session = null
}

// ── Delete ─────────────────────────────────────
const deleteTarget = ref(null)
const deleting = ref(false)

function confirmDelete(id) {
  deleteTarget.value = id
}

function cancelDelete() {
  deleteTarget.value = null
}

async function doDelete() {
  if (!deleteTarget.value) return
  deleting.value = true
  try {
    await deleteSession(deleteTarget.value)
    deleteTarget.value = null
    await fetchSessions(sessionsMeta.page)
    await fetchStats()
  } catch {
    // ignore
  } finally {
    deleting.value = false
  }
}

// ── Utils ──────────────────────────────────────
function formatTime(iso) {
  if (!iso) return '-'
  return iso.slice(0, 19).replace('T', ' ')
}

function formatMs(ms) {
  if (!ms || ms === 0) return '-'
  if (ms < 1000) return `${Math.round(ms)}ms`
  return `${(ms / 1000).toFixed(1)}s`
}

async function fetchStats() {
  try {
    const data = await getSessionStats()
    Object.assign(stats, data)
  } catch {
    // keep defaults
  }
}

// ── Init ───────────────────────────────────────
onMounted(async () => {
  await Promise.all([fetchStats(), fetchSessions()])
})
</script>

<style scoped>
.dashboard-view {
  height: 100%;
  overflow-y: auto;
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

/* ── Stats Cards ─────────────────────────────── */
.stats-row {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 12px;
}
.stat-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 20px 16px;
  text-align: center;
  transition: box-shadow 0.15s;
}
.stat-card:hover { box-shadow: var(--shadow); }
.stat-value {
  font-size: 28px;
  font-weight: 700;
  color: var(--primary);
  line-height: 1.2;
}
.stat-label {
  font-size: 13px;
  color: var(--text-secondary);
  margin-top: 4px;
}

/* ── Charts ──────────────────────────────────── */
.charts-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}
@media (max-width: 700px) { .charts-row { grid-template-columns: 1fr; } }

.chart-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 16px;
}
.chart-title {
  font-size: 14px;
  font-weight: 600;
  margin-bottom: 14px;
  color: var(--text);
}
.chart-empty {
  text-align: center;
  color: var(--text-light);
  font-size: 13px;
  padding: 20px 0;
}

.bar-chart { display: flex; flex-direction: column; gap: 10px; }
.bar-row { display: flex; align-items: center; gap: 10px; }
.bar-label { width: 32px; font-size: 12px; font-weight: 600; color: var(--text-secondary); text-align: right; }
.bar-track { flex: 1; height: 22px; background: var(--bg); border-radius: 4px; overflow: hidden; }
.bar-fill { height: 100%; background: var(--primary); border-radius: 4px; transition: width 0.4s; min-width: 4px; }
.bar-count { width: 28px; font-size: 12px; color: var(--text-secondary); text-align: left; }

.feedback-chart { display: flex; flex-direction: column; gap: 12px; padding: 8px 0; }
.feedback-item { display: flex; align-items: center; gap: 10px; }
.feedback-label { width: 60px; font-size: 13px; }
.feedback-track { flex: 1; height: 24px; background: var(--bg); border-radius: 4px; overflow: hidden; }
.feedback-fill { height: 100%; border-radius: 4px; transition: width 0.4s; min-width: 4px; }
.feedback-fill.good { background: var(--green); }
.feedback-fill.bad { background: var(--red); }
.feedback-count { width: 28px; font-size: 12px; color: var(--text-secondary); }

/* ── Filters ─────────────────────────────────── */
.filters-bar {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
}
.filter-group {
  display: flex;
  align-items: center;
  gap: 6px;
}
.filter-group label { font-size: 13px; color: var(--text-secondary); }
.filter-group select {
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 5px 10px;
  font-size: 13px;
  background: var(--surface);
  color: var(--text);
  outline: none;
}
.filter-total { font-size: 13px; color: var(--text-light); }

/* ── Table ───────────────────────────────────── */
.table-wrap {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  overflow: hidden;
}
.table-empty {
  text-align: center;
  padding: 40px;
  color: var(--text-light);
  font-size: 14px;
}
.data-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.data-table th {
  text-align: left;
  padding: 10px 14px;
  font-weight: 600;
  font-size: 12px;
  color: var(--text-secondary);
  background: var(--bg);
  border-bottom: 1px solid var(--border);
  white-space: nowrap;
}
.data-table td {
  padding: 10px 14px;
  border-bottom: 1px solid var(--border);
  color: var(--text);
}
.data-table tr:last-child td { border-bottom: none; }
.data-table tr:hover { background: var(--surface-hover); }
.cell-mono { font-family: monospace; font-size: 12px; }
.cell-time { white-space: nowrap; font-size: 12px; color: var(--text-secondary); }
.cell-actions { white-space: nowrap; }
.text-light { color: var(--text-light); }

.status-tag {
  display: inline-block;
  padding: 2px 10px;
  border-radius: 10px;
  font-size: 12px;
  font-weight: 500;
}
.status-tag.ai { background: var(--primary-light); color: var(--primary); }
.status-tag.human { background: #fef2f2; color: var(--red); }
@media (prefers-color-scheme: dark) { .status-tag.human { background: #3b1010; } }

.table-btn {
  background: none;
  border: 1px solid var(--border);
  border-radius: 4px;
  padding: 3px 12px;
  font-size: 12px;
  cursor: pointer;
  color: var(--text);
  margin-right: 4px;
  transition: all 0.15s;
}
.table-btn:hover { background: var(--surface-hover); }
.table-btn.danger { color: var(--red); border-color: #fca5a5; }
.table-btn.danger:hover { background: #fef2f2; }

/* ── Pagination ──────────────────────────────── */
.pagination {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
}
.pagination button {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 6px 14px;
  font-size: 16px;
  cursor: pointer;
  color: var(--text);
  transition: all 0.15s;
}
.pagination button:hover:not(:disabled) { background: var(--surface-hover); }
.pagination button:disabled { opacity: 0.4; cursor: not-allowed; }
.page-info { font-size: 13px; color: var(--text-secondary); }

/* ── Modals ──────────────────────────────────── */
.modal-overlay {
  position: fixed; inset: 0;
  background: rgba(0,0,0,0.4);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 200;
}
.modal {
  background: var(--surface);
  border-radius: var(--radius);
  box-shadow: var(--shadow-lg);
  max-height: 80vh;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}
.session-modal { width: 600px; max-width: 90vw; }
.confirm-modal { width: 400px; max-width: 90vw; padding: 24px; }
.confirm-modal h3 { font-size: 16px; margin-bottom: 12px; }
.confirm-modal p { font-size: 14px; color: var(--text-secondary); line-height: 1.6; }
.confirm-modal strong { color: var(--text); }

.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 20px;
  border-bottom: 1px solid var(--border);
}
.modal-header h3 { font-size: 15px; font-weight: 600; }
.close-btn { background: none; border: none; font-size: 18px; cursor: pointer; color: var(--text); padding: 4px; }

.session-msgs {
  padding: 16px 20px;
  overflow-y: auto;
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.session-msg { display: flex; gap: 8px; font-size: 13px; }
.session-msg.user { align-self: flex-end; }
.session-msg .msg-label { flex-shrink: 0; }
.session-msg .msg-content {
  background: var(--bg);
  padding: 8px 12px;
  border-radius: var(--radius-sm);
  line-height: 1.5;
  word-break: break-word;
  max-width: 400px;
}
.session-msg.user .msg-content {
  background: var(--primary);
  color: #fff;
}
.session-empty { text-align: center; color: var(--text-light); padding: 20px; }

.modal-footer {
  padding: 12px 20px;
  border-top: 1px solid var(--border);
  display: flex;
  gap: 20px;
  font-size: 12px;
  color: var(--text-secondary);
}

.modal-actions {
  display: flex;
  gap: 10px;
  margin-top: 20px;
  justify-content: flex-end;
}
.btn {
  padding: 8px 20px;
  border-radius: var(--radius-sm);
  font-size: 14px;
  cursor: pointer;
  font-weight: 500;
  border: none;
  transition: all 0.15s;
}
.btn.secondary { background: var(--bg); color: var(--text); border: 1px solid var(--border); }
.btn.secondary:hover { background: var(--surface-hover); }
.btn.danger { background: var(--red); color: #fff; }
.btn.danger:hover { background: #dc2626; }
.btn:disabled { opacity: 0.5; cursor: not-allowed; }
</style>
