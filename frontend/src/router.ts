import { createRouter, createWebHistory } from 'vue-router'
import { reportPage } from './content/reportPage'
import LandingPage from './pages/LandingPage.vue'

const siteTitle = document.title

export const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', component: LandingPage },
    { path: '/prijava', component: () => import('./pages/ReportPage.vue'), meta: { title: reportPage.title } },
    { path: '/:path(.*)*', redirect: '/' },
  ],
  scrollBehavior: (to, _from, savedPosition) => savedPosition ?? (to.hash ? { el: to.hash } : { top: 0 }),
})

router.afterEach((to) => {
  document.title = to.meta.title ? `${to.meta.title} | ${siteTitle}` : siteTitle
})
