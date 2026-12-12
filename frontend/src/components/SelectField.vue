<script setup lang="ts">
import {
  SelectContent,
  SelectItem,
  SelectItemText,
  SelectPortal,
  SelectRoot,
  SelectTrigger,
  SelectValue,
  SelectViewport,
} from 'reka-ui'

defineOptions({ inheritAttrs: false })
defineProps<{ options: { value: string; label: string }[]; placeholder: string }>()
const model = defineModel<string>({ required: true })
</script>

<template>
  <SelectRoot v-model="model">
    <SelectTrigger v-bind="$attrs" class="field data-placeholder:text-ink-soft flex items-center justify-between gap-4 text-left">
      <SelectValue :placeholder="placeholder" />
      <svg viewBox="0 0 16 16" class="text-ink mr-0.5 size-4 shrink-0" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
        <path d="m3 6 5 5 5-5" />
      </svg>
    </SelectTrigger>
    <SelectPortal>
      <SelectContent position="popper" :side-offset="4" :body-lock="false" class="popup w-(--reka-select-trigger-width) overflow-hidden">
        <SelectViewport class="max-h-(--reka-select-content-available-height) p-1">
          <SelectItem v-for="option in options" :key="option.value" :value="option.value" class="popup-option">
            <SelectItemText>{{ option.label }}</SelectItemText>
          </SelectItem>
        </SelectViewport>
      </SelectContent>
    </SelectPortal>
  </SelectRoot>
</template>
