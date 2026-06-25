<template>
  <div class="specific-page">
    <div class="page-header">
      <button class="btn-back" @click="$router.push('/tasks')">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <polyline points="15 18 9 12 15 6"/>
        </svg>
        返回
      </button>
      <h1>{{ isEdit ? '编辑特定任务' : '创建特定任务' }}</h1>
    </div>

    <!-- 任务名称 -->
    <div class="form-section">
      <label class="form-label">任务名称</label>
      <input v-model="form.name" class="form-input" placeholder="请输入任务名称（最多15个字符）" maxlength="15" />
    </div>

    <!-- 任务内容 -->
    <div class="form-section">
      <div class="section-header">
        <span class="section-title">任务内容</span>
        <button class="btn-add-item" @click="addContentItem">+ 添加</button>
      </div>

      <!-- 空状态 -->
      <div v-if="form.items.length === 0" class="empty-content">
        <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#CBD5E0" stroke-width="1.5">
          <rect x="3" y="3" width="18" height="18" rx="2" ry="2"/>
          <line x1="12" y1="8" x2="12" y2="16"/>
          <line x1="8" y1="12" x2="16" y2="12"/>
        </svg>
        <p>暂无任务内容，点击「添加」按钮添加内容</p>
      </div>

      <!-- 内容项列表 -->
      <div v-else class="content-items">
        <div v-for="(item, idx) in form.items" :key="idx" class="content-item">
          <div class="item-type-badge">{{ item.type === 'text' ? '文本' : '文件' }}</div>
          <div class="item-body">
            <input v-if="item.type === 'text'" v-model="item.value" class="item-input" placeholder="输入消息内容" />
            <input v-else v-model="item.value" class="item-input" placeholder="输入文件路径" />
          </div>
          <button class="btn-item-del" @click="form.items.splice(idx, 1)" title="删除">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
            </svg>
          </button>
        </div>
      </div>
    </div>

    <!-- 定时配置 -->
    <div class="form-section">
      <div class="section-header">
        <span class="section-title">定时配置</span>
        <button class="btn-add-item" @click="showScheduleModal = true">
          {{ form.schedule ? '修改配置' : '+ 配置' }}
        </button>
      </div>

      <div v-if="!form.schedule" class="empty-schedule">
        <p>未配置定时规则，点击「配置」按钮设置执行时间</p>
      </div>

      <div v-else class="schedule-summary">
        <div class="schedule-badge">{{ form.schedule.type === 'cron' ? '周期任务' : '一次性任务' }}</div>
        <div class="schedule-text">{{ scheduleDisplay }}</div>
      </div>
    </div>

    <!-- 联系人 -->
    <div class="form-section">
      <label class="form-label">目标联系人</label>
      <input v-model="form.contacts" class="form-input" placeholder="输入联系人群组名称，多个用逗号分隔，例如：客户群,VIP群" />
      <p class="form-hint">Bot 将在微信中搜索这些群组/联系人名并发送消息</p>
    </div>

    <!-- 保存 -->
    <div class="form-footer">
      <button class="btn-save" :disabled="saving" @click="saveTask">
        {{ saving ? '保存中...' : '保存' }}
      </button>
    </div>

    <!-- 定时配置弹窗 -->
    <div v-if="showScheduleModal" class="modal-overlay" @click.self="showScheduleModal = false">
      <div class="modal-box">
        <div class="modal-header">
          <h3>定时配置</h3>
          <button class="modal-close" @click="showScheduleModal = false">×</button>
        </div>

        <div class="schedule-form">
          <div class="radio-group">
            <label class="radio-item" :class="{ active: schedForm.type === 'cron' }">
              <input type="radio" value="cron" v-model="schedForm.type" />
              <span>周期执行</span>
            </label>
            <label class="radio-item" :class="{ active: schedForm.type === 'once' }">
              <input type="radio" value="once" v-model="schedForm.type" />
              <span>一次性执行</span>
            </label>
          </div>

          <div v-if="schedForm.type === 'cron'" class="sched-field">
            <label>Cron 表达式</label>
            <input v-model="schedForm.cron" class="form-input" placeholder="例如: 0 9 * * 1-5 （工作日9点）" />
            <p class="form-hint">分 时 日 月 周，支持标准5段 cron 语法</p>
          </div>

          <div v-else class="sched-field">
            <label>执行时间</label>
            <input v-model="schedForm.run_at" class="form-input" type="datetime-local" />
          </div>

          <button class="btn-save modal-save" @click="applySchedule">确定</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'

const router = useRouter()
const route = useRoute()
const isEdit = computed(() => !!route.params.id)

const form = ref({
  name: '',
  items: [],
  contacts: '',
  schedule: null,
})

const saving = ref(false)
const showScheduleModal = ref(false)

const schedForm = ref({ type: 'cron', cron: '', run_at: '' })

const scheduleDisplay = computed(() => {
  const s = form.value.schedule
  if (!s) return ''
  if (s.type === 'cron') return `Cron: ${s.cron}`
  return `执行时间: ${s.run_at}`
})

function addContentItem() {
  form.value.items.push({ type: 'text', value: '' })
}

function applySchedule() {
  if (schedForm.value.type === 'cron') {
    if (!schedForm.value.cron.trim()) { alert('请输入 cron 表达式'); return }
    form.value.schedule = { type: 'cron', cron: schedForm.value.cron }
  } else {
    if (!schedForm.value.run_at) { alert('请选择执行时间'); return }
    form.value.schedule = { type: 'once', run_at: schedForm.value.run_at }
  }
  showScheduleModal.value = false
}

async function saveTask() {
  if (!form.value.name.trim()) { alert('请输入任务名称'); return }
  if (form.value.items.length === 0) { alert('请至少添加一条任务内容'); return }

  saving.value = true
  try {
    const config = {
      items: form.value.items,
      contacts: form.value.contacts.split(',').map(s => s.trim()).filter(Boolean),
      schedule: form.value.schedule,
    }
    const body = { name: form.value.name, type: 'specific', config }

    let res
    if (isEdit.value) {
      res = await fetch(`/api/tasks/${route.params.id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
    } else {
      res = await fetch('/api/tasks', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
    }

    if (res.ok) {
      router.push('/tasks')
    } else {
      const err = await res.json()
      alert(err.detail || '保存失败')
    }
  } catch (e) {
    alert('网络错误: ' + e.message)
  } finally {
    saving.value = false
  }
}

async function loadTask() {
  if (!isEdit.value) return
  try {
    const res = await fetch(`/api/tasks/${route.params.id}`)
    if (res.ok) {
      const task = await res.json()
      form.value.name = task.name
      form.value.items = task.config?.items || []
      form.value.contacts = (task.config?.contacts || []).join(', ')
      form.value.schedule = task.config?.schedule || null
      if (form.value.schedule) {
        schedForm.value.type = form.value.schedule.type
        schedForm.value.cron = form.value.schedule.cron || ''
        schedForm.value.run_at = form.value.schedule.run_at || ''
      }
    }
  } catch (e) { console.error(e) }
}

onMounted(loadTask)
</script>

<style scoped>
.specific-page { max-width: 640px; }

.page-header { margin-bottom: 28px; }

.btn-back {
  display: flex; align-items: center; gap: 4px;
  background: none; border: none; color: var(--text-muted);
  font-size: 13px; cursor: pointer; padding: 0; margin-bottom: 16px;
}
.btn-back:hover { color: var(--text-dark); }

.page-header h1 { font-size: 20px; font-weight: 700; color: var(--text-dark); }

.form-section {
  background: var(--bg-card); border: 1px solid var(--border);
  border-radius: var(--radius); padding: 20px 24px;
  margin-bottom: 16px; box-shadow: var(--shadow);
}

.form-label {
  display: block; font-size: 13px; font-weight: 600;
  color: var(--text-dark); margin-bottom: 10px;
}

.form-input {
  width: 100%; padding: 10px 14px;
  border: 1px solid var(--border); border-radius: 8px;
  font-size: 14px; color: var(--text-dark); outline: none;
  transition: border-color 0.15s;
}
.form-input:focus { border-color: var(--primary-light); }

.form-hint { font-size: 12px; color: var(--text-muted); margin-top: 6px; }

.section-header {
  display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px;
}
.section-title { font-size: 14px; font-weight: 700; color: var(--text-dark); }

.btn-add-item {
  background: none; border: 1px solid var(--primary-light); color: var(--primary);
  padding: 5px 12px; border-radius: 6px; font-size: 13px; cursor: pointer;
  transition: all 0.15s;
}
.btn-add-item:hover { background: var(--primary-bg); }

.empty-content, .empty-schedule {
  display: flex; flex-direction: column; align-items: center;
  justify-content: center; padding: 32px 0; gap: 12px;
}
.empty-content p, .empty-schedule p { font-size: 13px; color: var(--text-muted); text-align: center; }

.content-items { display: flex; flex-direction: column; gap: 10px; }

.content-item {
  display: flex; align-items: center; gap: 10px;
  padding: 10px 14px; border: 1px solid var(--border);
  border-radius: 8px; background: #FAFBFD;
}

.item-type-badge {
  font-size: 11px; font-weight: 700; padding: 2px 8px;
  border-radius: 4px; background: var(--primary-bg); color: var(--primary);
  white-space: nowrap;
}

.item-body { flex: 1; }

.item-input {
  width: 100%; border: none; background: transparent;
  font-size: 13px; color: var(--text-dark); outline: none;
}

.btn-item-del {
  background: none; border: none; color: var(--text-muted);
  cursor: pointer; padding: 4px; border-radius: 4px;
  transition: all 0.15s;
}
.btn-item-del:hover { color: #E53E3E; background: #FFF0F0; }

.schedule-summary {
  display: flex; align-items: center; gap: 12px;
  padding: 12px 14px; background: #F8FAFF;
  border: 1px solid var(--primary-light); border-radius: 8px;
}

.schedule-badge {
  font-size: 11px; font-weight: 700; padding: 3px 8px;
  border-radius: 4px; background: #E8F0FE; color: var(--primary);
}

.schedule-text { font-size: 13px; color: var(--text-dark); }

.form-footer { display: flex; justify-content: flex-end; margin-top: 24px; }

.btn-save {
  padding: 10px 36px; background: var(--primary); color: #fff;
  border: none; border-radius: 8px; font-size: 14px;
  font-weight: 600; cursor: pointer; transition: opacity 0.15s;
}
.btn-save:hover { opacity: 0.88; }
.btn-save:disabled { opacity: 0.5; cursor: not-allowed; }

/* Modal */
.modal-overlay {
  position: fixed; inset: 0; background: rgba(0,0,0,0.3);
  display: flex; align-items: center; justify-content: center; z-index: 1000;
}
.modal-box {
  background: #fff; border-radius: var(--radius); padding: 24px;
  width: 440px; box-shadow: 0 8px 32px rgba(0,0,0,0.15);
}
.modal-header {
  display: flex; align-items: center; justify-content: space-between; margin-bottom: 20px;
}
.modal-header h3 { font-size: 16px; font-weight: 700; }
.modal-close {
  background: none; border: none; font-size: 22px;
  color: var(--text-muted); cursor: pointer; line-height: 1;
}

.schedule-form { display: flex; flex-direction: column; gap: 16px; }

.radio-group { display: flex; gap: 12px; }

.radio-item {
  flex: 1; display: flex; align-items: center; justify-content: center;
  gap: 6px; padding: 10px; border: 1px solid var(--border);
  border-radius: 8px; cursor: pointer; font-size: 14px;
  color: var(--text-muted); transition: all 0.15s;
}
.radio-item input { display: none; }
.radio-item.active {
  border-color: var(--primary); color: var(--primary);
  background: var(--primary-bg); font-weight: 600;
}

.sched-field label {
  display: block; font-size: 13px; font-weight: 600;
  color: var(--text-dark); margin-bottom: 8px;
}

.modal-save {
  align-self: flex-end; padding: 8px 28px;
}
</style>
