<template>
  <div class="knowledge-view">
    <!-- Header -->
    <div class="view-header">
      <h1>📚 知识库管理</h1>
      <button class="btn primary" @click="openAddModal">+ 新增规则</button>
    </div>

    <!-- Stats -->
    <div class="stats-row mini">
      <div class="stat-pill">总计: {{ meta.total }} 条</div>
      <div
        v-for="(count, cat) in meta.category_counts"
        :key="cat"
        class="stat-pill"
      >{{ cat }}: {{ count }}</div>
    </div>

    <!-- Search + Filter -->
    <div class="toolbar">
      <input
        v-model="searchQuery"
        class="search-input"
        placeholder="搜索标题或内容..."
        @input="debouncedSearch"
      />
      <select v-model="categoryFilter" class="filter-select" @change="fetchEntries(1)">
        <option value="all">全部分类</option>
        <option v-for="(_, cat) in meta.category_counts" :key="cat" :value="cat">{{ cat }}</option>
      </select>
      <button class="btn outline" @click="rebuildKnowledge" :disabled="rebuilding">
        {{ rebuilding ? '重建中...' : '🔄 重建 ChromaDB' }}
      </button>
    </div>

    <!-- Entries Table -->
    <div class="table-wrap">
      <div v-if="loading" class="table-empty">加载中...</div>
      <div v-else-if="entries.length === 0" class="table-empty">暂无知识库条目</div>
      <table v-else class="data-table">
        <thead>
          <tr>
            <th>ID</th>
            <th>标题</th>
            <th>分类</th>
            <th>语言</th>
            <th>内容预览</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="e in entries" :key="e.id">
            <td class="cell-mono">{{ e.id }}</td>
            <td class="cell-title">{{ e.title }}</td>
            <td><span class="cat-tag">{{ e.category }}</span></td>
            <td>{{ e.language }}</td>
            <td class="cell-preview">{{ preview(e.content) }}</td>
            <td class="cell-actions">
              <button class="table-btn" @click="openEditModal(e)">编辑</button>
              <button class="table-btn danger" @click="confirmDelete(e)">删除</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Pagination -->
    <div v-if="totalPages > 1" class="pagination">
      <button :disabled="currentPage <= 1" @click="fetchEntries(currentPage - 1)">‹</button>
      <span class="page-info">{{ currentPage }} / {{ totalPages }}</span>
      <button :disabled="currentPage >= totalPages" @click="fetchEntries(currentPage + 1)">›</button>
    </div>

    <!-- Add/Edit Modal -->
    <div v-if="formOpen" class="modal-overlay" @click.self="closeForm">
      <div class="modal form-modal">
        <div class="modal-header">
          <h3>{{ editingEntry ? '编辑规则' : '新增规则' }}</h3>
          <button class="close-btn" @click="closeForm">✕</button>
        </div>
        <div class="modal-body">
          <div class="form-group">
            <label>分类 <span class="required">*</span></label>
            <select v-model="form.category" class="form-input">
              <option value="">请选择</option>
              <option value="return">退货 (return)</option>
              <option value="shipping">物流 (shipping)</option>
              <option value="refund">退款 (refund)</option>
              <option value="general">通用 (general)</option>
              <option value="other">其他 (other)</option>
            </select>
          </div>
          <div class="form-group">
            <label>语言</label>
            <select v-model="form.language" class="form-input">
              <option value="zh">中文</option>
              <option value="en">English</option>
              <option value="ja">日本語</option>
              <option value="ko">한국어</option>
            </select>
          </div>
          <div class="form-group">
            <label>标题 <span class="required">*</span></label>
            <input v-model="form.title" class="form-input" placeholder="输入标题" />
          </div>
          <div class="form-group">
            <label>内容 <span class="required">*</span></label>
            <textarea v-model="form.content" class="form-input form-textarea" placeholder="输入规则内容..." rows="6" />
          </div>
          <div v-if="formError" class="form-error">{{ formError }}</div>
        </div>
        <div class="modal-footer">
          <button class="btn secondary" @click="closeForm">取消</button>
          <button class="btn primary" :disabled="formSaving" @click="saveEntry">
            {{ formSaving ? '保存中...' : '保存' }}
          </button>
        </div>
      </div>
    </div>

    <!-- Delete Confirm -->
    <div v-if="deleteTarget" class="modal-overlay" @click.self="deleteTarget = null">
      <div class="modal confirm-modal">
        <h3>确认删除</h3>
        <p>确定要删除 <strong>{{ deleteTarget.title }}</strong> 吗？</p>
        <div class="modal-actions">
          <button class="btn secondary" @click="deleteTarget = null">取消</button>
          <button class="btn danger" :disabled="deleting" @click="doDelete">
            {{ deleting ? '删除中...' : '确认删除' }}
          </button>
        </div>
      </div>
    </div>

    <!-- Toast -->
    <transition name="fade">
      <div v-if="toast.visible" class="toast" :class="toast.type">{{ toast.message }}</div>
    </transition>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import {
  listKnowledge, createKnowledge, updateKnowledge, deleteKnowledge, rebuildKnowledge as apiRebuild,
} from '../api/index.js'

// ── State ──────────────────────────────────────
const entries = ref([])
const loading = ref(true)
const meta = reactive({ total: 0, category_counts: {} })
const currentPage = ref(1)
const totalPages = ref(1)
const searchQuery = ref('')
const categoryFilter = ref('all')

// ── Form ───────────────────────────────────────
const formOpen = ref(false)
const editingEntry = ref(null)
const formSaving = ref(false)
const formError = ref('')
const form = reactive({ category: '', language: 'zh', title: '', content: '' })

// ── Delete ─────────────────────────────────────
const deleteTarget = ref(null)
const deleting = ref(false)

// ── Rebuild ────────────────────────────────────
const rebuilding = ref(false)

// ── Toast ──────────────────────────────────────
const toast = reactive({ visible: false, message: '', type: 'success' })
let toastTimer = null

function showToast(message, type = 'success') {
  toast.visible = true
  toast.message = message
  toast.type = type
  if (toastTimer) clearTimeout(toastTimer)
  toastTimer = setTimeout(() => { toast.visible = false }, 2500)
}

// ── Fetch ──────────────────────────────────────
async function fetchEntries(page = 1) {
  loading.value = true
  try {
    const data = await listKnowledge({
      page,
      per_page: 20,
      category: categoryFilter.value,
      search: searchQuery.value,
    })
    entries.value = data.entries || []
    currentPage.value = data.page || 1
    totalPages.value = data.total_pages || 1
    meta.total = data.total || 0
    meta.category_counts = data.category_counts || {}
  } catch {
    entries.value = []
  } finally {
    loading.value = false
  }
}

let searchTimer = null
function debouncedSearch() {
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(() => fetchEntries(1), 300)
}

// ── Form ───────────────────────────────────────
function openAddModal() {
  editingEntry.value = null
  form.category = ''
  form.language = 'zh'
  form.title = ''
  form.content = ''
  formError.value = ''
  formOpen.value = true
}

function openEditModal(entry) {
  editingEntry.value = entry
  form.category = entry.category || ''
  form.language = entry.language || 'zh'
  form.title = entry.title || ''
  form.content = entry.content || ''
  formError.value = ''
  formOpen.value = true
}

function closeForm() {
  formOpen.value = false
  editingEntry.value = null
}

async function saveEntry() {
  if (!form.category || !form.title.trim() || !form.content.trim()) {
    formError.value = '请填写所有必填字段'
    return
  }
  formError.value = ''
  formSaving.value = true
  try {
    const payload = { category: form.category, language: form.language, title: form.title.trim(), content: form.content.trim() }
    if (editingEntry.value) {
      await updateKnowledge(editingEntry.value.id, payload)
      showToast('规则已更新')
    } else {
      await createKnowledge(payload)
      showToast('规则已创建')
    }
    closeForm()
    await fetchEntries(currentPage.value)
  } catch {
    formError.value = '保存失败，请重试'
  } finally {
    formSaving.value = false
  }
}

// ── Delete ─────────────────────────────────────
function confirmDelete(entry) {
  deleteTarget.value = entry
}

async function doDelete() {
  if (!deleteTarget.value) return
  deleting.value = true
  try {
    await deleteKnowledge(deleteTarget.value.id)
    showToast('规则已删除')
    deleteTarget.value = null
    await fetchEntries(currentPage.value)
  } catch {
    showToast('删除失败', 'error')
  } finally {
    deleting.value = false
  }
}

// ── Rebuild ────────────────────────────────────
async function rebuildKnowledge() {
  rebuilding.value = true
  try {
    const data = await apiRebuild()
    showToast(`ChromaDB 重建完成，共 ${data.count} 条规则`)
  } catch {
    showToast('重建失败', 'error')
  } finally {
    rebuilding.value = false
  }
}

// ── Utils ──────────────────────────────────────
function preview(text) {
  if (!text) return '-'
  return text.length > 80 ? text.slice(0, 80) + '...' : text
}

onMounted(() => fetchEntries())
</script>

<style scoped>
.knowledge-view {
  height: 100%;
  overflow-y: auto;
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.view-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.view-header h1 { font-size: 18px; font-weight: 600; }

/* ── Buttons ─────────────────────────────────── */
.btn {
  padding: 8px 18px;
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
.btn.secondary { background: var(--bg); color: var(--text); border: 1px solid var(--border); }
.btn.secondary:hover { background: var(--surface-hover); }
.btn.danger { background: var(--red); color: #fff; }
.btn.danger:hover { background: #dc2626; }
.btn:disabled { opacity: 0.5; cursor: not-allowed; }
.btn.outline {
  background: transparent;
  color: var(--text);
  border: 1px solid var(--border);
}
.btn.outline:hover { background: var(--surface-hover); }

/* ── Stats ───────────────────────────────────── */
.stats-row.mini {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.stat-pill {
  padding: 4px 14px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 20px;
  font-size: 12px;
  color: var(--text-secondary);
}

/* ── Toolbar ─────────────────────────────────── */
.toolbar {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
}
.search-input {
  flex: 1;
  min-width: 200px;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 8px 14px;
  font-size: 13px;
  background: var(--surface);
  color: var(--text);
  outline: none;
  transition: border-color 0.15s;
}
.search-input:focus { border-color: var(--primary); }
.filter-select {
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 8px 14px;
  font-size: 13px;
  background: var(--surface);
  color: var(--text);
  outline: none;
}

/* ── Table ───────────────────────────────────── */
.table-wrap {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  overflow: hidden;
  flex: 1;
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
  vertical-align: top;
}
.data-table tr:last-child td { border-bottom: none; }
.data-table tr:hover { background: var(--surface-hover); }
.cell-mono { font-family: monospace; font-size: 12px; white-space: nowrap; }
.cell-title { font-weight: 500; max-width: 200px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.cell-preview { max-width: 280px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--text-secondary); font-size: 12px; }
.cell-actions { white-space: nowrap; }

.cat-tag {
  display: inline-block;
  padding: 2px 10px;
  border-radius: 10px;
  font-size: 12px;
  background: var(--primary-light);
  color: var(--primary);
}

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

/* ── Modal ───────────────────────────────────── */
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
  max-height: 85vh;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}
.form-modal { width: 520px; max-width: 90vw; }
.confirm-modal { width: 400px; max-width: 90vw; padding: 24px; }
.confirm-modal h3 { font-size: 16px; margin-bottom: 12px; }
.confirm-modal p { font-size: 14px; color: var(--text-secondary); }
.confirm-modal strong { color: var(--text); }

.modal-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 16px 20px; border-bottom: 1px solid var(--border);
}
.modal-header h3 { font-size: 15px; font-weight: 600; }
.close-btn { background: none; border: none; font-size: 18px; cursor: pointer; color: var(--text); padding: 4px; }

.modal-body { padding: 20px; overflow-y: auto; flex: 1; }
.form-group { margin-bottom: 14px; }
.form-group label { display: block; font-size: 13px; font-weight: 500; margin-bottom: 5px; color: var(--text); }
.required { color: var(--red); }
.form-input {
  width: 100%;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 8px 12px;
  font-size: 13px;
  background: var(--bg);
  color: var(--text);
  outline: none;
  transition: border-color 0.15s;
}
.form-input:focus { border-color: var(--primary); }
.form-textarea { resize: vertical; min-height: 100px; font-family: inherit; line-height: 1.5; }
.form-error { color: var(--red); font-size: 13px; margin-top: 8px; }

.modal-footer {
  padding: 14px 20px;
  border-top: 1px solid var(--border);
  display: flex;
  gap: 10px;
  justify-content: flex-end;
}

.modal-actions {
  display: flex;
  gap: 10px;
  margin-top: 20px;
  justify-content: flex-end;
}

/* ── Toast ───────────────────────────────────── */
.toast {
  position: fixed;
  bottom: 24px;
  left: 50%;
  transform: translateX(-50%);
  padding: 10px 24px;
  border-radius: var(--radius-sm);
  font-size: 13px;
  font-weight: 500;
  z-index: 300;
  box-shadow: var(--shadow-lg);
}
.toast.success { background: var(--green); color: #fff; }
.toast.error { background: var(--red); color: #fff; }
.fade-enter-active, .fade-leave-active { transition: opacity 0.3s; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
</style>
