<template>
  <div class="task-create-page">
    <div class="page-header">
      <button class="btn-back" @click="$router.push('/tasks')">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <polyline points="15 18 9 12 15 6"/>
        </svg>
        返回
      </button>
      <h1>选择任务类型</h1>
    </div>

    <div class="type-cards">
      <!-- 长期任务 -->
      <router-link to="/tasks/create/long-term" class="type-card">
        <div class="type-icon blue">
          <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2">
            <circle cx="12" cy="12" r="10"/>
            <path d="M12 6v6l4 2"/>
          </svg>
        </div>
        <div class="type-info">
          <div class="type-name">长期任务</div>
          <div class="type-desc">根据常见问题和知识库自动回复用户咨询</div>
        </div>
        <svg class="arrow" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <polyline points="9 18 15 12 9 6"/>
        </svg>
      </router-link>

      <!-- 特定任务 -->
      <router-link to="/tasks/create/specific" class="type-card">
        <div class="type-icon red">
          <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2">
            <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>
          </svg>
        </div>
        <div class="type-info">
          <div class="type-name">特定任务</div>
          <div class="type-desc">在指定时间向特定标签用户发送固定消息</div>
        </div>
        <svg class="arrow" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <polyline points="9 18 15 12 9 6"/>
        </svg>
      </router-link>
    </div>
  </div>
</template>

<script setup>
</script>

<style scoped>
.task-create-page {
  max-width: 560px;
}

.page-header {
  margin-bottom: 32px;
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
  transition: color 0.15s;
}
.btn-back:hover { color: var(--text-dark); }

.page-header h1 {
  font-size: 20px;
  font-weight: 700;
  color: var(--text-dark);
}

.type-cards {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.type-card {
  display: flex;
  align-items: center;
  gap: 16px;
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 20px 24px;
  box-shadow: var(--shadow);
  text-decoration: none;
  cursor: pointer;
  transition: all 0.18s;
}
.type-card:hover {
  box-shadow: 0 4px 20px rgba(59, 109, 226, 0.15);
  border-color: var(--primary-light);
}

.type-icon {
  width: 52px;
  height: 52px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.type-icon.blue { background: linear-gradient(135deg, #3B6DE2, #5A8FFC); }
.type-icon.red  { background: linear-gradient(135deg, #E53E3E, #FC8181); }

.type-info {
  flex: 1;
  min-width: 0;
}

.type-name {
  font-size: 15px;
  font-weight: 700;
  color: var(--text-dark);
  margin-bottom: 4px;
}

.type-desc {
  font-size: 13px;
  color: var(--text-muted);
  line-height: 1.4;
}

.arrow {
  color: var(--text-muted);
  flex-shrink: 0;
}
</style>
