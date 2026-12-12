<script setup lang="ts">
import { computed } from 'vue'
import { reportPage } from '../content/reportPage'

const props = defineProps<{ id: string; label: string; hint?: string; error?: string; optional?: boolean }>()

const describedBy = computed(
  () => [props.hint && `${props.id}-hint`, props.error && `${props.id}-error`].filter(Boolean).join(' ') || undefined,
)
</script>

<template>
  <div :data-field="id">
    <label :id="`${id}-label`" :for="id" class="text-lg font-bold">
      {{ label }}
      <span v-if="optional" class="text-ink-soft text-base font-normal">({{ reportPage.optional }})</span>
    </label>
    <p v-if="hint" :id="`${id}-hint`" class="text-ink-soft mt-1">{{ hint }}</p>
    <div class="mt-2">
      <!-- Bind these to the control so that its hint and error are announced with it. -->
      <slot :field="{ id, 'aria-invalid': !!error, 'aria-describedby': describedBy }" />
    </div>
    <p v-if="error" :id="`${id}-error`" class="text-minium mt-2 font-bold">{{ error }}</p>
  </div>
</template>
