<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { fetchCases, type CaseArticle } from '../api/cases'
import CaseCover from '../components/CaseCover.vue'
import ImageSlot from '../components/ImageSlot.vue'
import PetitionStatus from '../components/PetitionStatus.vue'
import RichText from '../components/RichText.vue'
import { casesPage as copy } from '../content/casesPage'
import { formatDate } from '../lib/dates'
import { setPageTitle } from '../lib/pageTitle'

const props = defineProps<{ slug: string }>()
const router = useRouter()

const article = ref<CaseArticle>()
const failed = ref(false)
// The newest request decides what the top of the page says. All of them are on the page of the correspondence.
const latest = computed(() => article.value?.petitions?.at(-1))

watch(
  () => props.slug,
  async (slug) => {
    article.value = undefined
    failed.value = false
    try {
      const found = (await fetchCases()).find((item) => item.slug === slug)
      // Another page may have been opened in the meantime.
      if (slug !== props.slug) return
      if (!found) return void router.replace('/slucajevi')
      article.value = found
      setPageTitle(found.title)
    } catch {
      failed.value = true
    }
  },
  { immediate: true },
)
</script>

<template>
  <div v-if="!article" class="mx-auto min-h-[60vh] max-w-3xl px-5 py-16 text-lg sm:px-8">
    <p v-if="failed" role="alert" class="text-minium font-bold">{{ copy.failed }}</p>
    <p v-else>{{ copy.loading }}</p>
  </div>

  <article v-else>
    <header class="bg-concrete-deep">
      <div class="mx-auto max-w-3xl px-5 py-12 sm:px-8 sm:py-16">
        <RouterLink to="/slucajevi" class="font-semibold underline decoration-2 underline-offset-4 hover:decoration-4">
          {{ copy.back }}
        </RouterLink>
        <h1 class="mt-8 text-4xl leading-none sm:text-6xl">{{ article.title }}</h1>
        <p class="mt-6 max-w-[50ch] text-xl leading-snug">{{ article.summary }}</p>
        <p class="text-ink-soft mt-6">
          {{ article.place }}<br />
          {{ copy.updated }} <time :datetime="article.updated_on">{{ formatDate(article.updated_on) }}</time>
        </p>
        <PetitionStatus
          v-if="latest"
          :petition="latest"
          :all="article.petitions"
          :slug="article.slug"
          class="mt-8"
        />
      </div>
    </header>

    <div class="mx-auto max-w-3xl space-y-14 px-5 pt-12 pb-24 sm:px-8 sm:pt-16">
      <ImageSlot v-if="article.image" :image="article.image" />
      <CaseCover v-else />

      <section v-if="article.events.length">
        <h2>{{ copy.timeline }}</h2>
        <dl class="border-ink mt-8 border-t-2">
          <div
            v-for="event in article.events"
            :key="event.date + event.text"
            class="border-ink/25 grid gap-x-8 gap-y-1 border-b py-5 sm:grid-cols-[12rem_1fr]"
          >
            <dt class="text-lg font-bold">{{ formatDate(event.date, event.precision) }}</dt>
            <dd class="text-lg leading-relaxed">{{ event.text }}</dd>
          </div>
        </dl>
      </section>

      <section v-for="section in article.sections" :key="section.title">
        <h2 v-if="section.title" class="mb-5">{{ section.title }}</h2>
        <p v-for="paragraph in section.paragraphs" :key="paragraph" class="mt-5 text-lg leading-relaxed first:mt-0">
          <RichText :text="paragraph" />
        </p>
      </section>

      <section v-if="article.demands.length" class="border-minium border-l-8 pl-6 sm:pl-8">
        <h2>{{ copy.demands }}</h2>
        <ul class="mt-6 space-y-4">
          <li v-for="demand in article.demands" :key="demand" class="text-xl leading-snug font-bold">{{ demand }}</li>
        </ul>
        <RouterLink :to="copy.report.href" class="button mt-8">{{ copy.report.label }}</RouterLink>
      </section>

      <section v-if="article.sources.length">
        <h2 class="text-2xl sm:text-3xl">{{ copy.sources }}</h2>
        <ul class="border-ink/25 mt-5 border-t">
          <li v-for="source in article.sources" :key="source.url" class="border-ink/25 border-b py-3">
            {{ source.publisher }}:
            <a
              :href="source.url"
              target="_blank"
              rel="noopener noreferrer"
              class="font-medium underline underline-offset-4 hover:decoration-2"
              >{{ source.title }}<span class="sr-only"> {{ copy.newTab }}</span></a
            ><template v-if="source.published_on">, {{ formatDate(source.published_on) }}</template>
          </li>
        </ul>
      </section>
    </div>
  </article>
</template>
