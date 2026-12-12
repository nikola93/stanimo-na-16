<script setup lang="ts">
import {
  ComboboxAnchor,
  ComboboxContent,
  ComboboxInput,
  ComboboxItem,
  ComboboxPortal,
  ComboboxRoot,
  ComboboxTrigger,
  ComboboxViewport,
} from 'reka-ui'
import { computed, ref } from 'vue'
import { searchOptions } from '../lib/search'

defineOptions({ inheritAttrs: false })

const props = defineProps<{ options: string[]; placeholder: string; emptyText: string; openLabel: string }>()
const model = defineModel<string>({ required: true })

const search = ref('')
// The input shows the chosen option; reopening the list should then offer everything again.
const matches = computed(() =>
  search.value === model.value ? props.options : searchOptions(props.options, search.value),
)
</script>

<template>
  <ComboboxRoot v-model="model" ignore-filter open-on-click>
    <ComboboxAnchor class="relative block">
      <ComboboxInput
        v-bind="$attrs"
        v-model="search"
        :placeholder="placeholder"
        class="pr-12"
        autocomplete="off"
        @focus="($event.target as HTMLInputElement).select()"
      />
      <ComboboxTrigger :aria-label="openLabel" tabindex="-1" class="absolute inset-y-0 right-0 grid w-12 place-items-center">
        <svg viewBox="0 0 16 16" class="size-4" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
          <path d="m3 6 5 5 5-5" />
        </svg>
      </ComboboxTrigger>
    </ComboboxAnchor>
    <ComboboxPortal>
      <ComboboxContent position="popper" :side-offset="4" class="popup w-(--reka-combobox-trigger-width) overflow-hidden">
        <ComboboxViewport class="max-h-72 overflow-y-auto p-1">
          <p v-if="!matches.length" class="text-ink-soft px-3 py-2.5 text-lg">{{ emptyText }}</p>
          <ComboboxItem
            v-for="option in matches"
            :key="option"
            :value="option"
            class="popup-option"
          >
            {{ option }}
          </ComboboxItem>
        </ComboboxViewport>
      </ComboboxContent>
    </ComboboxPortal>
  </ComboboxRoot>
</template>
