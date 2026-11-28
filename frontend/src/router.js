import { createRouter, createWebHistory } from 'vue-router'
import HomeView from './views/HomeView.vue'
import AnalysisView from './views/AnalysisView.vue'
import ReportView from './views/ReportView.vue'

// Exactly three pages, as frozen in docs/PRODUCT_SPEC.md.
const routes = [
  { path: '/', name: 'home', component: HomeView },
  { path: '/analysis', name: 'analysis', component: AnalysisView },
  { path: '/report', name: 'report', component: ReportView },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior() {
    return { top: 0 }
  },
})

export default router
