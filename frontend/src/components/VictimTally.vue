<script setup lang="ts">
defineProps<{ count: number; label: string; stopLabel: string }>()
</script>

<template>
  <div>
    <div role="img" :aria-label="label" class="flex h-40 items-stretch justify-between sm:h-64">
      <span v-for="n in count" :key="n" class="bg-ink w-1.5 sm:w-3" />
      <span class="bg-minium -my-4 w-3 sm:-my-6 sm:w-6" />
    </div>
    <p class="text-minium mt-7 text-right text-lg font-bold sm:mt-9 sm:text-xl">{{ stopLabel }}</p>
  </div>
</template>
