<template>
  <a-config-provider :locale="zhCN" :theme="theme">
    <a-app :message="messageConfig">
      <AppHeader :has-sidebar="!currentRoute.meta.noMobileSidebar" />
      <router-view v-slot="{ Component }">
        <keep-alive>
          <component :is="Component" />
        </keep-alive>
      </router-view>
    </a-app>
  </a-config-provider>
</template>

<script setup lang="ts">
import { useRoute } from 'vue-router'
import { App as AApp, ConfigProvider as AConfigProvider } from 'ant-design-vue'
import zhCN from 'ant-design-vue/es/locale/zh_CN'
import AppHeader from './components/AppHeader.vue'

const currentRoute = useRoute()

const messageConfig = {
  top: '68px',
  maxCount: 3,
}

const theme = {
  token: {
    colorPrimary: '#0f172a',
    colorInfo: '#0f172a',
    colorSuccess: '#16a34a',
    colorWarning: '#d97706',
    colorError: '#dc2626',
    colorTextBase: '#0f172a',
    colorBgLayout: '#f4f6f9',
    borderRadius: 8,
    fontFamily: "'Inter', -apple-system, BlinkMacSystemFont, 'PingFang SC', 'Microsoft YaHei', sans-serif",
  },
}
</script>
