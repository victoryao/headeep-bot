<template>
  <div class="long-term-page">
    <div class="page-header">
      <button class="btn-back" @click="$router.push('/tasks')">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <polyline points="15 18 9 12 15 6"/>
        </svg>
        返回
      </button>
      <h1>{{ isEdit ? '编辑长期任务' : '创建长期任务' }}</h1>
    </div>

    <!-- 任务名称 -->
    <div class="form-section">
      <label class="form-label">任务名称</label>
      <input v-model="form.name" class="form-input" placeholder="请输入任务名称（最多15个字符）" maxlength="15" />
    </div>

    <!-- 主动智能分析 -->
    <div class="form-section ai-section">
      <div class="ai-header">
        <div>
          <div class="ai-title">主动智能分析</div>
          <div class="ai-desc">AI 将自动分析已沟通用户状态，生成个性化触达计划并主动发起对话</div>
        </div>
        <button class="toggle-switch" :class="{ on: form.ai_analysis }" @click="form.ai_analysis = !form.ai_analysis">
          <span class="toggle-knob"></span>
        </button>
      </div>
    </div>

    <!-- 任务内容 -->
    <div class="form-section">
      <div class="section-header">
        <span class="section-title">任务内容</span>
        <button class="btn-text" @click="showTemplateModal = true">+ 任务提示词模版</button>
      </div>
      <textarea v-model="form.content" class="form-textarea"
                placeholder="请输入任务内容，例如：&#10;你是一名专业的客服助手，请根据以下知识库回答用户问题...&#10;&#10;【知识库】&#10;..."
                rows="10"></textarea>
      <div class="textarea-footer">
        <span class="char-count">已输入 {{ (form.content || '').length }} 字</span>
        <button class="btn-ai-optimize" @click="aiOptimize">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>
          </svg>
          AI 优化
        </button>
      </div>
    </div>

    <!-- 保存按钮 -->
    <div class="form-footer">
      <button class="btn-save" :disabled="saving" @click="saveTask">
        {{ saving ? '保存中...' : '保存' }}
      </button>
    </div>

    <!-- 模版弹窗 -->
    <div v-if="showTemplateModal" class="modal-overlay" @click.self="showTemplateModal = false">
      <div class="modal-box">
        <div class="modal-header">
          <h3>提示词模版</h3>
          <button class="modal-close" @click="showTemplateModal = false">×</button>
        </div>
        <div class="template-list">
          <div v-for="(tpl, i) in templates" :key="i" class="template-item" @click="applyTemplate(tpl)">
            <div class="tpl-name">{{ tpl.name }}</div>
            <div class="tpl-preview">{{ tpl.content.slice(0, 60) }}...</div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import { useRouter, useRoute } from 'vue-router'

const router = useRouter()
const route = useRoute()
const isEdit = computed(() => !!route.params.id)

const form = ref({
  name: '',
  ai_analysis: false,
  content: '',
})

const saving = ref(false)
const showTemplateModal = ref(false)

const templates = [
  { name: '客服助手', content: '你是一名专业的客服助手。请根据以下知识库，以友善、专业的语气回答用户问题。\n\n【知识库】\n（在此粘贴你的产品知识、FAQ 等内容）\n\n【回复规则】\n1. 如果知识库中有明确答案，直接引用并回答\n2. 如果不确定，告知用户并建议联系人工客服\n3. 回复尽量简洁，不超过3句话' },
  { name: '销售引导', content: '你是一名资深销售顾问。请根据以下产品信息，引导用户了解产品优势并促成交易。\n\n【产品信息】\n（在此填写产品名称、功能、价格等）\n\n【回复策略】\n1. 先了解用户需求\n2. 针对性推荐产品功能\n3. 适时提供优惠信息\n4. 避免过于强硬的推销语气' },
  { name: '技术支持', content: '你是一名技术支持工程师。请根据以下技术文档，帮助用户解决技术问题。\n\n【技术文档】\n（在此粘贴常见问题及解决方案）\n\n【回复规范】\n1. 步骤清晰，使用编号列表\n2. 必要时提供截图说明\n3. 复杂问题建议远程协助或上门服务' },
]

function applyTemplate(tpl) {
  form.value.content = tpl.content
  showTemplateModal.value = false
}

async function aiOptimize() {
  if (!form.value.content.trim()) {
    alert('请先输入任务内容')
    return
  }
  // TODO: 调用后端 AI 优化接口
  alert('AI 优化功能需要后端 LLM 支持，暂未接入')
}

async function saveTask() {
  if (!form.value.name.trim()) {
    alert('请输入任务名称')
    return
  }
  saving.value = true
  try {
    const config = { content: form.value.content }
    const body = {
      name: form.value.name,
      type: 'long_term',
      config,
      ai_analysis: form.value.ai_analysis,
    }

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

// 编辑模式加载数据
async function loadTask() {
  if (!isEdit.value) return
  try {
    const res = await fetch(`/api/tasks/${route.params.id}`)
    if (res.ok) {
      const task = await res.json()
      form.value.name = task.name
      form.value.ai_analysis = !!task.ai_analysis
      form.value.content = task.config?.content || ''
    }
  } catch (e) { console.error(e) }
}

onMounted(loadTask)
</script>

<style scoped>
.long-term-page {
  max-width: 640px;
}

.page-header {
  margin-bottom: 28px;
}

.btn-back {
  display: flex;
  align-items: center;
  gap: 4px;
  background: none;
  border: none;
  color: var(--text-muted);
  font-size: 13px;
  cursor: pointer;
  padding: 0;
  margin-bottom: 16px;
}
.btn-back:hover { color: var(--text-dark); }

.page-header h1 {
  font-size: 20px;
  font-weight: 700;
  color: var(--text-dark);
}

.form-section {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 20px 24px;
  margin-bottom: 16px;
  box-shadow: var(--shadow);
}

.form-label {
  display: block;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-dark);
  margin-bottom: 10px;
}

.form-input {
  width: 100%;
  padding: 10px 14px;
  border: 1px solid var(--border);
  border-radius: 8px;
  font-size: 14px;
  color: var(--text-dark);
  outline: none;
  transition: border-color 0.15s;
}
.form-input:focus { border-color: var(--primary-light); }

.ai-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.ai-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--text-dark);
  margin-bottom: 4px;
}

.ai-desc {
  font-size: 12px;
  color: var(--text-muted);
  line-height: 1.5;
}

.toggle-switch {
  width: 44px;
  height: 24px;
  border-radius: 12px;
  border: none;
  background: #CBD5E0;
  cursor: pointer;
  position: relative;
  flex-shrink: 0;
  transition: background 0.2s;
  padding: 0;
}
.toggle-switch.on { background: var(--primary); }
.toggle-knob {
  position: absolute;
  top: 3px;
  left: 3px;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: #fff;
  box-shadow: 0 1px 3px rgba(0,0,0,0.2);
  transition: transform 0.2s;
}
.toggle-switch.on .toggle-knob { transform: translateX(20px); }

.section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.section-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--text-dark);
}

.btn-text {
  background: none;
  border: none;
  color: var(--primary);
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
}
.btn-text:hover { text-decoration: underline; }

.form-textarea {
  width: 100%;
  padding: 14px;
  border: 2px solid var(--primary-light);
  border-radius: 10px;
  font-size: 13px;
  color: var(--text-dark);
  line-height: 1.6;
  resize: vertical;
  outline: none;
  min-height: 180px;
  font-family: inherit;
}
.form-textarea:focus { border-color: var(--primary); }

.textarea-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 10px;
}

.char-count {
  font-size: 12px;
  color: var(--text-muted);
}

.btn-ai-optimize {
  display: flex;
  align-items: center;
  gap: 5px;
  padding: 7px 14px;
  background: linear-gradient(135deg, #3B6DE2, #5A8FFC);
  color: #fff;
  border: none;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: opacity 0.15s;
}
.btn-ai-optimize:hover { opacity: 0.88; }

.form-footer {
  display: flex;
  justify-content: flex-end;
  margin-top: 24px;
}

.btn-save {
  padding: 10px 36px;
  background: var(--primary);
  color: #fff;
  border: none;
  border-radius: 8px;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: opacity 0.15s;
}
.btn-save:hover { opacity: 0.88; }
.btn-save:disabled { opacity: 0.5; cursor: not-allowed; }

/* Modal */
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0,0,0,0.3);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}

.modal-box {
  background: #fff;
  border-radius: var(--radius);
  padding: 24px;
  width: 480px;
  max-height: 70vh;
  overflow-y: auto;
  box-shadow: 0 8px 32px rgba(0,0,0,0.15);
}

.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
}
.modal-header h3 { font-size: 16px; font-weight: 700; }
.modal-close {
  background: none;
  border: none;
  font-size: 22px;
  color: var(--text-muted);
  cursor: pointer;
  line-height: 1;
}

.template-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.template-item {
  padding: 12px 14px;
  border: 1px solid var(--border);
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.15s;
}
.template-item:hover {
  border-color: var(--primary-light);
  background: #F8FAFF;
}

.tpl-name { font-size: 14px; font-weight: 600; color: var(--text-dark); margin-bottom: 4px; }
.tpl-preview { font-size: 12px; color: var(--text-muted); }
</style>
