<template>
  <div class="app-layout">
    <Sidebar v-if="!isLoginPage" :handoffCount="handoffCount" />
    <div class="main-content" :class="{ full: isLoginPage }">
      <router-view />
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import Sidebar from './components/Sidebar.vue'
import { listHandoffSessions } from './api/index.js'

const route = useRoute()
const handoffCount = ref(0)
let pollTimer = null

const isLoginPage = computed(() => route.path === '/login')

async function fetchHandoffCount() {
  try {
    const sessions = await listHandoffSessions()
    handoffCount.value = Array.isArray(sessions) ? sessions.length : 0
  } catch {
    // Silently fail
  }
}

onMounted(() => {
  fetchHandoffCount()
  pollTimer = setInterval(fetchHandoffCount, 30000)
})

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
})
</script>

<style>
/* ── Global layout ─────────────────────────── */
.app-layout {
  display: flex;
  height: 100vh;
  height: 100dvh;
  overflow: hidden;
}

.main-content {
  flex: 1;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  background: var(--bg);
}

.main-content.full {
  /* When sidebar is hidden, content takes full width */
}
</style>
