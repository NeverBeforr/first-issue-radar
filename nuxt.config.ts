import type { NitroConfig } from 'nitropack'
import { productName, siteUrl, titles } from './utils/brand'

// 预渲染只需三个静态入口，内存缓存可避免 Windows 文件 URL 解析问题。
const nitro = {
  prerender: { failOnError: true },
  storage: { 'internal:nuxt:prerender': { driver: 'memory' } }
} satisfies NitroConfig

export default defineNuxtConfig({
  compatibilityDate: '2025-07-15',
  ssr: false,
  nitro,
  telemetry: false,
  devtools: { enabled: false },
  modules: ['@nuxtjs/tailwindcss'],
  tailwindcss: { viewer: false },
  css: ['~/assets/pulse.css'],
  app: {
    head: {
      title: titles.zh,
      htmlAttrs: { lang: 'zh-CN' },
      link: [{ rel: 'icon', href: '/pulse.svg', type: 'image/svg+xml' }, { rel: 'canonical', href: siteUrl + '/' }],
      meta: [
        { name: 'description', content: '浏览真实的 GitHub Issue，核对负责人、认领讨论和关联 PR，找到可以动手的第一项开源任务。' },
        { property: 'og:site_name', content: productName },
        { property: 'og:url', content: siteUrl + '/' },
        { property: 'og:title', content: titles.zh },
        { property: 'og:description', content: '根据公开认领信号、关联 PR 和维护者反馈，找到你的第一项开源贡献。' }
      ]
    }
  }
})
