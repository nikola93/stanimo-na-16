import { createRouter, createWebHistory } from 'vue-router'
import { casesPage } from './content/casesPage'
import { reportPage } from './content/reportPage'
import { setPageTitle } from './lib/pageTitle'
import LandingPage from './pages/LandingPage.vue'

declare module 'vue-router' {
  interface RouteMeta {
    title?: string
  }
}

export const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', component: LandingPage },
    { path: '/prijava', component: () => import('./pages/ReportPage.vue'), meta: { title: reportPage.title } },
    { path: reportPage.guide.href, component: () => import('./pages/GuidePage.vue'), meta: { title: reportPage.guide.title } },
    { path: reportPage.inspections.href, component: () => import('./pages/InspectionsPage.vue'), meta: { title: reportPage.inspections.title } },
    { path: '/slucajevi', component: () => import('./pages/CasesPage.vue'), meta: { title: casesPage.title } },
    // The case page sets its own title once the case is loaded.
    { path: '/slucajevi/:slug', component: () => import('./pages/CasePage.vue'), props: true, meta: { title: casesPage.title } },
    { path: '/slucajevi/:slug/prepiska', component: () => import('./pages/CorrespondencePage.vue'), props: true, meta: { title: casesPage.correspondence.title } },
    { path: '/:path(.*)*', redirect: '/' },
  ],
  scrollBehavior: (to, _from, savedPosition) => savedPosition ?? (to.hash ? { el: to.hash } : { top: 0 }),
})

router.afterEach((to) => setPageTitle(to.meta.title))
