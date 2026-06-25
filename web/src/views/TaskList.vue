<template>
  <div class="task-list-page">
    <!-- 顶部标题 -->
    <div class="page-header">
      <h1>任务管理</h1>
      <button class="btn-add" @click="$router.push('/tasks/create')">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
          <line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>
        </svg>
        添加任务
      </button>
    </div>

    <!-- Tab 切换 -->
    <div class="tabs">
      <button v-for="tab in tabs" :key="tab.value"
              class="tab-btn" :class="{ active: activeTab === tab.value }"
              @click="activeTab = tab.value">
        {{ tab.label }}
      </button>
    </div>

    <!-- 空状态 -->
    <div v-if="filteredTasks.length === 0" class="empty-state">
      <div class="empty-icon">
        <svg width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#CBD5E0" stroke-width="1.5">
          <rect x="3" y="3" width="18" height="18" rx="2" ry="2"/>
          <line x1="9" y1="9" x2="15" y2="9"/>
          <line x1="9" y1="13" x2="15" y2="13"/>
          <line x1="9" y1="17" x2="12" y2="17"/>
        </svg>
      </div>
      <p class="empty-text">暂无任务，点击「添加任务」创建第一个任务</p>
    </div>

    <!-- 任务卡片列表 -->
    <div v-else class="task-cards">
      <div v-for="task in filteredTasks" :key="task.id" class="task-card">
        <div class="card-left">
          <div class="task-type-badge" :class="task.type">
            {{ typeLabel(task.type) }}
          </div>
        </div>

        <div class="card-body">
          <div class="task-name">{{ task.name }}</div>
          <div class="task-meta">
            <span class="task-status" :class="task.status">
              {{ statusLabel(task.status) }}
            </span>
            <span class="task-time">创建于 {{ formatTime(task.created_at) }}</span>
          </div>
        </div>

        <div class="card-actions">
          <!-- 启用/暂停开关 -->
          <button class="btn-icon toggle-btn" :title="task.status === 'active' ? '暂停' : '启用'"
                  @click="toggleTask(task)">
            <span class="toggle-track" :class="{ on: task.status === 'active' }">
              <span class="toggle-thumb"></span>
            </span>
          </button>

          <!-- 立即执行 -->
          <button class="btn-icon" title="立即执行" @click="executeTask(task)" v-if="task.type === 'specific'">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <polygon points="5 3 19 12 5 21 5 3"/>
            </svg>
          </button>

          <!-- 编辑 -->
          <button class="btn-icon" title="编辑" @click="editTask(task)">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/>
              <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/>
            </svg>
          </button>

          <!-- 删除 -->
          <button class="btn-icon btn-delete" title="删除" @click="deleteTask(task)">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <polyline points="3 6 5 6 21 6"/>
              <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>
            </svg>
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()

const tabs = [
  { label: '长期任务', value: 'long_term' },
  { label: '特定任务', value: 'specific' },
  { label: '主动智能', value: 'proactive' },
]

const activeTab = ref('long_term')
const tasks = ref([])

const filteredTasks = computed(() =>
  tasks.value.filter(t => t.type === activeTab.value)
)

function typeLabel(type) {
  const map = { long_term: '长期', specific: '特定', proactive: '智能' }
  return map[type] || type
}

function statusLabel(status) {
  const map = { active: '运行中', paused: '已暂停', completed: '已完成' }
  return map[status] || status
}

function formatTime(ts) {
  if (!ts) return ''
  const d = new Date(ts)
  return `${d.getMonth() + 1}/${d.getDate()} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

async function loadTasks() {
  try {
    const res = await fetch('/api/tasks')
    if (res.ok) tasks.value = await res.json()
  } catch (e) {
    console.error('加载任务失败', e)
  }
}

async function toggleTask(task) {
  try {
    const res = await fetch(`/api/tasks/${task.id}/toggle`, { method: 'PUT' })
    if (res.ok) {
      const updated = await res.json()
      const idx = tasks.value.findIndex(t => t.id === task.id)
      if (idx !== -1) tasks.value[idx] = updated
    }
  } catch (e) { console.error(e) }
}

async function executeTask(task) {
  try {
    const res = await fetch(`/api/tasks/${task.id}/execute`, { method: 'POST' })
    if (res.ok) alert('任务已触发执行')
  } catch (e) { console.error(e) }
}

function editTask(task) {
  if (task.type === 'specific') {
    router.push({ path: `/tasks/edit/${task.id}`, query: { type: 'specific' } })
  } else {
    router.push(`/tasks/edit/${task.id}`)
  }
}

async function deleteTask(task) {
  if (!confirm(`确定删除任务「${task.name}」吗？`)) return
  try {
    const res = await fetch(`/api/tasks/${task.id}`, { method: 'DELETE' })
    if (res.ok) {
      tasks.value = tasks.value.filter(t => t.id !== task.id)
    }
  } catch (e) { console.error(e) }
}

onMounted(loadTasks)
</script>

<style scoped>
.task-list-page {
  max-width: 760px;
}

.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 28px;
}

.page-header h1 {
  font-size: 22px;
  font-weight: 700;
  color: var(--text-dark);
}

.btn-add {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 9px 18px;
  background: var(--primary-bg);
  color: var(--primary);
  border: none;
  border-radius: 8px;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s;
}
.btn-add:hover { background: #d0daf0; }

.tabs {
  display: flex;
  gap: 8px;
  margin-bottom: 24px;
}

.tab-btn {
  padding: 7px 18px;
  border-radius: 20px;
  border: none;
  background: transparent;
  color: var(--text-muted);
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.15s;
}
.tab-btn:hover { background: #EEF2F7; }
.tab-btn.active {
  background: var(--primary-bg);
  color: var(--primary);
  font-weight: 700;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 80px 0;
}
.empty-icon { margin-bottom: 20px; opacity: 0.7; }
.empty-text { color: var(--text-muted); font-size: 14px; }

.task-cards {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.task-card {
  display: flex;
  align-items: center;
  gap: 16px;
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 16px 20px;
  box-shadow: var(--shadow);
  transition: box-shadow 0.15s;
}
.task-card:hover { box-shadow: 0 4px 16px rgba(59, 109, 226, 0.13); }

.task-type-badge {
  font-size: 11px;
  font-weight: 700;
  padding: 3px 8px;
  border-radius: 6px;
  white-space: nowrap;
}
.task-type-badge.long_term { background: #E8F0FE; color: #3B6DE2; }
.task-type-badge.specific  { background: #FFF0F0; color: #E53E3E; }
.task-type-badge.proactive { background: #F0FFF4; color: #38A169; }

.card-body {
  flex: 1;
  min-width: 0;
}

.task-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-dark);
  margin-bottom: 4px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.task-meta {
  display: flex;
  gap: 12px;
  font-size: 12px;
  color: var(--text-muted);
}

.task-status.active   { color: #38A169; font-weight: 600; }
.task-status.paused   { color: #D69E2E; }
.task-status.completed { color: var(--text-muted); }

.card-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

.btn-icon {
  width: 30px;
  height: 30px;
  border-radius: 6px;
  border: none;
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.15s;
}
.btn-icon:hover { background: var(--bg-page); color: var(--text-dark); }
.btn-delete:hover { background: #FFF0F0; color: #E53E3E; }

/* Toggle switch */
.toggle-track {
  display: block;
  width: 34px;
  height: 18px;
  border-radius: 9px;
  background: #CBD5E0;
  position: relative;
  transition: background 0.2s;
}
.toggle-track.on { background: var(--primary); }
.toggle-thumb {
  position: absolute;
  top: 2px;
  left: 2px;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: #fff;
  transition: transform 0.2s;
  box-shadow: 0 1px 3px rgba(0,0,0,0.2);
}
.toggle-track.on .toggle-thumb { transform: translateX(16px); }
</style>
