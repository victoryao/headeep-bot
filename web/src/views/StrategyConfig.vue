<template>
  <div class="strategy-page">
    <div class="page-header">
      <h1>回复策略配置</h1>
    </div>

    <!-- 回复策略卡片 -->
    <div class="strategy-card">
      <h2 class="card-title">回复策略</h2>

      <!-- 黑名单 -->
      <div class="strategy-row">
        <div class="strategy-info">
          <div class="strategy-name">黑名单</div>
          <div class="strategy-desc">永远不回复 / 联系这些用户</div>
        </div>
        <button class="toggle-switch" :class="{ on: form.blacklist_enabled }"
                @click="form.blacklist_enabled = !form.blacklist_enabled">
          <span class="toggle-knob"></span>
        </button>
      </div>
      <div v-if="form.blacklist_enabled" class="contacts-input">
        <textarea v-model="blacklistText" class="contacts-textarea"
                  placeholder="每行一个联系人/群名，例如：&#10;张三&#10;广告群&#10;李四"
                  rows="3"></textarea>
      </div>

      <div class="divider"></div>

      <!-- 白名单 -->
      <div class="strategy-row">
        <div class="strategy-info">
          <div class="strategy-name">白名单</div>
          <div class="strategy-desc">只回复 / 联系这些用户</div>
        </div>
        <button class="toggle-switch" :class="{ on: form.whitelist_enabled }"
                @click="form.whitelist_enabled = !form.whitelist_enabled">
          <span class="toggle-knob"></span>
        </button>
      </div>
      <div v-if="form.whitelist_enabled" class="contacts-input">
        <textarea v-model="whitelistText" class="contacts-textarea"
                  placeholder="每行一个联系人/群名"
                  rows="3"></textarea>
      </div>

      <div class="divider"></div>

      <!-- 群回复模式 -->
      <div class="strategy-row">
        <div class="strategy-info">
          <div class="strategy-name">群回复模式</div>
          <div class="strategy-desc">仅响应 @ 消息，忽略群内普通消息</div>
        </div>
        <button class="toggle-switch" :class="{ on: form.group_reply_mode }"
                @click="form.group_reply_mode = !form.group_reply_mode">
          <span class="toggle-knob"></span>
        </button>
      </div>
    </div>

    <!-- 人工介入卡片 -->
    <div class="strategy-card">
      <h2 class="card-title">人工介入</h2>
      <div class="strategy-row">
        <div class="strategy-info">
          <div class="strategy-name">人工介入模式</div>
          <div class="strategy-desc">
            开启后，Bot 遇到无法回答的问题时将通知人工客服，并暂停对该用户的自动回复，等待人工接管
          </div>
        </div>
        <button class="toggle-switch" :class="{ on: form.manual_intervention }"
                @click="form.manual_intervention = !form.manual_intervention">
          <span class="toggle-knob"></span>
        </button>
      </div>
    </div>

    <!-- 保存 -->
    <div class="form-footer">
      <button class="btn-save" :disabled="saving" @click="saveStrategy">
        {{ saving ? '保存中...' : '保存配置' }}
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch } from 'vue'

const form = ref({
  blacklist_enabled: false,
  blacklist_contacts: [],
  whitelist_enabled: false,
  whitelist_contacts: [],
  group_reply_mode: false,
  manual_intervention: false,
})

const blacklistText = ref('')
const whitelistText = ref('')
const saving = ref(false)

// 同步 textarea <-> array
watch(blacklistText, (v) => {
  form.value.blacklist_contacts = v.split('\n').map(s => s.trim()).filter(Boolean)
})
watch(whitelistText, (v) => {
  form.value.whitelist_contacts = v.split('\n').map(s => s.trim()).filter(Boolean)
})

async function loadStrategy() {
  try {
    const res = await fetch('/api/strategy')
    if (res.ok) {
      const data = await res.json()
      form.value = { ...form.value, ...data }
      blacklistText.value = (data.blacklist_contacts || []).join('\n')
      whitelistText.value = (data.whitelist_contacts || []).join('\n')
    }
  } catch (e) { console.error(e) }
}

async function saveStrategy() {
  saving.value = true
  try {
    const body = {
      blacklist_enabled: form.value.blacklist_enabled,
      blacklist_contacts: form.value.blacklist_contacts,
      whitelist_enabled: form.value.whitelist_enabled,
      whitelist_contacts: form.value.whitelist_contacts,
      group_reply_mode: form.value.group_reply_mode,
      manual_intervention: form.value.manual_intervention,
    }
    const res = await fetch('/api/strategy', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
    if (res.ok) {
      alert('保存成功')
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

onMounted(loadStrategy)
</script>

<style scoped>
.strategy-page { max-width: 640px; }

.page-header { margin-bottom: 28px; }
.page-header h1 { font-size: 22px; font-weight: 700; color: var(--text-dark); }

.strategy-card {
  background: var(--bg-card); border: 1px solid var(--border);
  border-radius: var(--radius); padding: 24px;
  margin-bottom: 16px; box-shadow: var(--shadow);
}

.card-title {
  font-size: 15px; font-weight: 700; color: var(--text-dark);
  margin-bottom: 20px;
}

.strategy-row {
  display: flex; align-items: center; justify-content: space-between; gap: 16px;
}

.strategy-info { flex: 1; min-width: 0; }

.strategy-name {
  font-size: 14px; font-weight: 600; color: var(--text-dark); margin-bottom: 3px;
}
.strategy-desc {
  font-size: 12px; color: var(--text-muted); line-height: 1.5;
}

.toggle-switch {
  width: 44px; height: 24px; border-radius: 12px;
  border: none; background: #CBD5E0; cursor: pointer;
  position: relative; flex-shrink: 0; transition: background 0.2s; padding: 0;
}
.toggle-switch.on { background: var(--primary); }
.toggle-knob {
  position: absolute; top: 3px; left: 3px;
  width: 18px; height: 18px; border-radius: 50%;
  background: #fff; box-shadow: 0 1px 3px rgba(0,0,0,0.2);
  transition: transform 0.2s;
}
.toggle-switch.on .toggle-knob { transform: translateX(20px); }

.divider {
  height: 1px; background: var(--border); margin: 16px 0;
}

.contacts-input { margin-top: 12px; }

.contacts-textarea {
  width: 100%; padding: 10px 14px;
  border: 1px solid var(--border); border-radius: 8px;
  font-size: 13px; color: var(--text-dark); outline: none;
  resize: vertical; font-family: inherit; line-height: 1.6;
}
.contacts-textarea:focus { border-color: var(--primary-light); }

.form-footer { display: flex; justify-content: flex-end; margin-top: 24px; }

.btn-save {
  padding: 10px 36px; background: var(--primary); color: #fff;
  border: none; border-radius: 8px; font-size: 14px;
  font-weight: 600; cursor: pointer; transition: opacity 0.15s;
}
.btn-save:hover { opacity: 0.88; }
.btn-save:disabled { opacity: 0.5; cursor: not-allowed; }
</style>
