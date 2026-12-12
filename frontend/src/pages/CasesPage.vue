<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { fetchCases, type CaseArticle } from '../api/cases'
import CaseCover from '../components/CaseCover.vue'
import ImageSlot from '../components/ImageSlot.vue'
import { casesPage as copy } from '../content/casesPage'

const cases = ref<CaseArticle[]>()
const failed = ref(false)

onMounted(async () => {
  try {
    cases.value = await fetchCases()
  } catch {
    failed.value = true
  }
})
</script>

<template>
  <header class="bg-concrete-deep">
    <div class="mx-auto max-w-6xl px-5 py-12 sm:px-8 sm:py-16">
      <h1 class="text-minium text-5xl leading-none sm:text-7xl">{{ copy.title }}</h1>
      <p class="mt-8 max-w-[50ch] text-xl leading-snug">{{ copy.intro }}</p>
    </div>
  </header>

  <div class="mx-auto max-w-6xl px-5 pt-12 pb-24 sm:px-8 sm:pt-16">
    <p v-if="failed" role="alert" class="text-minium text-lg font-bold">{{ copy.failed }}</p>
    <p v-else-if="!cases" class="text-lg">{{ copy.loading }}</p>
    <p v-else-if="!cases.length" class="text-lg">{{ copy.empty }}</p>
    <ul v-else class="grid gap-x-16 gap-y-14 md:grid-cols-2">
      <!-- The link in the title covers the whole card. -->
      <li v-for="article in cases" :key="article.slug" class="group border-ink relative border-t-2 pt-5">
        <ImageSlot v-if="article.image" class="mb-5" :image="{ src: article.image.src, alt: article.image.alt }" />
        <CaseCover v-else class="mb-5" />
        <p class="text-ink-soft">{{ article.place }}</p>
        <h2 class="mt-2 text-3xl sm:text-4xl">
          <RouterLink :to="`/slucajevi/${article.slug}`" class="after:absolute after:inset-0">{{ article.title }}</RouterLink>
        </h2>
        <p class="mt-4 max-w-[50ch] text-lg leading-relaxed">{{ article.summary }}</p>
        <p
          aria-hidden="true"
          class="mt-4 text-lg font-semibold underline decoration-2 underline-offset-4 group-hover:decoration-4"
        >
          {{ copy.readMore }}
        </p>
      </li>
    </ul>
  </div>
</template>
