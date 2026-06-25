import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  { path: '/', redirect: '/tasks' },
  { path: '/tasks', name: 'TaskList', component: () => import('../views/TaskList.vue') },
  { path: '/tasks/create', name: 'TaskCreate', component: () => import('../views/TaskCreate.vue') },
  { path: '/tasks/create/long-term', name: 'LongTermTask', component: () => import('../views/LongTermTask.vue') },
  { path: '/tasks/create/specific', name: 'SpecificTask', component: () => import('../views/SpecificTask.vue') },
  { path: '/tasks/edit/:id', name: 'TaskEdit', component: () => import('../views/LongTermTask.vue') },
  { path: '/strategy', name: 'StrategyConfig', component: () => import('../views/StrategyConfig.vue') },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

export default router
