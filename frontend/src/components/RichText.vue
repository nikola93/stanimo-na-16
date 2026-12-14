<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ text: string }>()

// Splitting on captured groups puts **bold** text and [^n] footnote numbers at odd indexes,
// in the order: text, bold, footnote, text, …
type Part = { kind: 'text' | 'bold' | 'note'; value: string }
const parts = computed<Part[]>(() => {
  const pieces = props.text.split(/\*\*(.+?)\*\*|\[\^(\d+)\]/)
  const result: Part[] = []
  for (let i = 0; i < pieces.length; i += 3) {
    if (pieces[i]) result.push({ kind: 'text', value: pieces[i] })
    if (pieces[i + 1]) result.push({ kind: 'bold', value: pieces[i + 1] })
    if (pieces[i + 2]) result.push({ kind: 'note', value: pieces[i + 2] })
  }
  return result
})
</script>

<template>
  <template v-for="(part, index) in parts" :key="index">
    <strong v-if="part.kind === 'bold'" class="font-extrabold">{{ part.value }}</strong>
    <sup v-else-if="part.kind === 'note'"
      ><a :href="`#napomena-${part.value}`" class="underline underline-offset-2"
        ><span class="sr-only">napomena </span>{{ part.value }}</a
      ></sup
    >
    <template v-else>{{ part.value }}</template>
  </template>
</template>
