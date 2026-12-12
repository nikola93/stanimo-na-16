<script setup lang="ts">
import type { PageImage } from '../content/landing'

defineProps<{ image: PageImage }>()

// Files in /public move along when the site is served from a subfolder, as on GitHub Pages.
const base = import.meta.env.BASE_URL.replace(/\/$/, '')
</script>

<template>
  <figure v-if="image.src">
    <img :src="base + image.src" :alt="image.alt" loading="lazy" class="aspect-4/3 w-full object-cover" />
    <figcaption v-if="image.caption" class="text-ink-soft mt-3 text-sm">
      <a v-if="image.source" :href="image.source" target="_blank" rel="noopener noreferrer" class="underline underline-offset-4"
        >{{ image.caption }}<span class="sr-only"> (otvara se u novom tabu)</span></a
      >
      <template v-else>{{ image.caption }}</template>
    </figcaption>
  </figure>
  <div v-else class="bg-concrete-deep text-ink-soft flex aspect-4/3 w-full items-end p-5">
    <p>Mesto za fotografiju: {{ image.alt }}</p>
  </div>
</template>
