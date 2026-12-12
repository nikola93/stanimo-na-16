<script setup lang="ts">
import type { PageImage } from '../content/landing'

defineProps<{ image: PageImage }>()
</script>

<template>
  <img v-if="image.src" :src="image.src" :alt="image.alt" loading="lazy" class="aspect-4/3 w-full object-cover" />
  <div v-else class="bg-concrete-deep text-ink-soft flex aspect-4/3 w-full items-end p-5">
    <p>Mesto za fotografiju: {{ image.alt }}</p>
  </div>
</template>
