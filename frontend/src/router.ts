import { createRouter, createWebHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'
import { ensureAuthChecked, getAuthCheckedSync } from './composables/useAuth'

const routeLoaders: Record<string, () => Promise<unknown>> = {
  '/': () => import('./views/HomeView.vue'),
  '/base': () => import('./views/BaseView.vue'),
  '/agent': () => import('./views/AgentView.vue'),
  '/dataset': () => import('./views/DatasetView.vue'),
  '/policy': () => import('./views/PolicyView.vue'),
  '/calibration': () => import('./views/CalibrationView.vue'),
  '/settings': () => import('./views/SettingsView.vue'),
}

const prefetchedRoutes = new Set<string>()

export function prefetchRoute(path: string): void {
  if (prefetchedRoutes.has(path)) return
  const loader = routeLoaders[path]
  if (!loader) return
  prefetchedRoutes.add(path)
  void loader().catch(() => {
    prefetchedRoutes.delete(path)
  })
}

const routes: RouteRecordRaw[] = [
  { path: '/', component: routeLoaders['/'], meta: { title: '主页 · SO-101 LeKiwi' } },
  { path: '/teach', redirect: '/' },
  { path: '/arm', redirect: '/' },
  {
    path: '/base',
    component: routeLoaders['/base'],
    meta: { title: '底盘 · SO-101 LeKiwi', noMobileSidebar: true },
  },
  {
    path: '/agent',
    component: routeLoaders['/agent'],
    meta: { title: '智能体 · SO-101 LeKiwi' },
  },
  {
    path: '/dataset',
    component: routeLoaders['/dataset'],
    meta: { title: '数采 · SO-101 LeKiwi' },
  },
  {
    path: '/policy',
    component: routeLoaders['/policy'],
    meta: { title: '策略 · SO-101 LeKiwi' },
  },
  { path: '/camera', redirect: { path: '/settings', query: { tab: 'camera' } } },
  {
    path: '/calibration',
    component: routeLoaders['/calibration'],
    meta: { title: '标定 · SO-101 LeKiwi' },
  },
  { path: '/grasp-calib', redirect: '/calibration' },
  {
    path: '/settings',
    component: routeLoaders['/settings'],
    meta: { title: '设置 · SO-101 LeKiwi' },
  },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach(() => {
  if (getAuthCheckedSync() === null) {
    void ensureAuthChecked()
  }
  return true
})

router.afterEach((to) => {
  document.title = (to.meta.title as string | undefined) || 'SO-101 LeKiwi'
})

export default router
