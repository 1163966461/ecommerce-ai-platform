<script setup lang="ts">
import Sidebar from '@/components/layout/Sidebar.vue';
</script>

<template>
  <div class="flex h-screen overflow-hidden">
    <Sidebar />
    <main class="flex-1 overflow-y-auto">
      <RouterView />
    </main>
  </div>
</template>