<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ text: string }>()

// Splitting on a captured group puts the **bold** parts at odd indexes.
const parts = computed(() => props.text.split(/\*\*(.+?)\*\*/))
</script>

<template>
  <template v-for="(part, index) in parts" :key="index">
    <strong v-if="index % 2" class="font-extrabold">{{ part }}</strong>
    <template v-else>{{ part }}</template>
  </template>
</template>
