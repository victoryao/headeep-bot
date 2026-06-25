<template>
  <div class="app-layout">
    <!-- 侧边栏 -->
    <aside class="sidebar">
      <div class="sidebar-logo">
        <div class="logo-icon">H</div>
        <span class="logo-text">HeadeepBot</span>
      </div>

      <nav class="sidebar-nav">
        <router-link to="/tasks" class="nav-item" :class="{ active: $route.path.startsWith('/tasks') }">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <rect x="3" y="3" width="18" height="18" rx="2" ry="2"/>
            <line x1="9" y1="9" x2="15" y2="9"/>
            <line x1="9" y1="13" x2="15" y2="13"/>
            <line x1="9" y1="17" x2="13" y2="17"/>
          </svg>
          <span>任务管理</span>
        </router-link>

        <router-link to="/strategy" class="nav-item" :class="{ active: $route.path === '/strategy' }">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="12" cy="12" r="3"/>
            <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>
          </svg>
          <span>回复策略</span>
        </router-link>
      </nav>

      <div class="sidebar-footer">
        <div class="bot-status" :class="{ online: botOnline }">
          <span class="status-dot"></span>
          <span class="status-text">{{ botOnline ? 'Bot 运行中' : 'Bot 离线' }}</span>
        </div>
      </div>
    </aside>

    <!-- 主内容区 -->
    <main class="main-content">
      <router-view />
    </main>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'

const botOnline = ref(false)

async function fetchBotStatus() {
  try {
    const res = await fetch('/api/bot/status')
    if (res.ok) {
      const data = await res.json()
      botOnline.value = data.connected || false
    }
  } catch {
    botOnline.value = false
  }
}

onMounted(() => {
  fetchBotStatus()
  setInterval(fetchBotStatus, 15000)
})
</script>

<style>
:root {
  --primary: #3B6DE2;
  --primary-light: #5A8FFC;
  --primary-bg: #E0E7F0;
  --text-dark: #2C3A5C;
  --text-muted: #7A869A;
  --bg-page: #F5F7FA;
  --bg-card: #FFFFFF;
  --border: #E8EDF3;
  --shadow: 0 2px 8px rgba(59, 109, 226, 0.08);
  --radius: 12px;
}

.app-layout {
  display: flex;
  height: 100vh;
  background: var(--bg-page);
  color: var(--text-dark);
}

.sidebar {
  width: 200px;
  background: #FFFFFF;
  border-right: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
}

.sidebar-logo {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 20px 16px;
  border-bottom: 1px solid var(--border);
}

.logo-icon {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  background: linear-gradient(135deg, #3B6DE2, #5A8FFC);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 16px;
  font-weight: 700;
}

.logo-text {
  font-size: 15px;
  font-weight: 700;
  color: var(--text-dark);
}

.sidebar-nav {
  flex: 1;
  padding: 12px 8px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 8px;
  text-decoration: none;
  color: var(--text-muted);
  font-size: 14px;
  font-weight: 500;
  transition: all 0.15s;
  cursor: pointer;
}

.nav-item:hover {
  background: var(--bg-page);
  color: var(--text-dark);
}

.nav-item.active {
  background: var(--primary-bg);
  color: var(--primary);
  font-weight: 600;
}

.sidebar-footer {
  padding: 16px;
  border-top: 1px solid var(--border);
}

.bot-status {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: var(--text-muted);
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #CBD5E0;
}

.bot-status.online .status-dot {
  background: #48BB78;
}

.bot-status.online {
  color: #48BB78;
}

.main-content {
  flex: 1;
  overflow-y: auto;
  padding: 32px 40px;
}
</style>
