<script setup lang="ts">
import { AccordionContent, AccordionHeader, AccordionItem, AccordionRoot, AccordionTrigger } from 'reka-ui'
import { computed, ref, watch } from 'vue'
import { fetchCorrespondence, type Correspondence } from '../api/cases'
import { casesPage } from '../content/casesPage'
import { formatDate } from '../lib/dates'
import { setPageTitle } from '../lib/pageTitle'

const props = defineProps<{ slug: string }>()

const copy = casesPage.correspondence
const data = ref<Correspondence | null>()
const failed = ref(false)

watch(
  () => props.slug,
  async (slug) => {
    data.value = undefined
    failed.value = false
    try {
      const found = await fetchCorrespondence(slug)
      // Another page may have been opened in the meantime.
      if (slug !== props.slug) return
      data.value = found
      if (found) setPageTitle(`${copy.title}: ${found.title}`)
    } catch {
      failed.value = true
    }
  },
  { immediate: true },
)

/** The latest request first and open, as on the page of the case. The numbers still count from the oldest. */
const requests = computed(() =>
  (data.value?.petitions ?? []).map((petition, index) => ({ petition, number: index + 1 })).reverse(),
)
const opened = ref<string[]>([])
watch(requests, (all) => (opened.value = all.length ? [String(all[0]!.petition.id)] : []))

/** The day and the time in Serbia, where the letters are sent and received, also for a visitor abroad. */
function dateTime(at: string) {
  const time = new Intl.DateTimeFormat('sr-Latn-RS', {
    hour: '2-digit',
    minute: '2-digit',
    timeZone: 'Europe/Belgrade',
  }).format(new Date(at))
  return `${formatDate(at.slice(0, 10))}, ${time}`
}
</script>

<template>
  <div v-if="!data" class="mx-auto min-h-[60vh] max-w-3xl px-5 py-16 text-lg sm:px-8">
    <p v-if="failed" role="alert" class="text-minium font-bold">{{ casesPage.failed }}</p>
    <p v-else-if="data === null">
      {{ copy.unavailable }}
      <RouterLink :to="`/slucajevi/${slug}`" class="underline underline-offset-4">{{ copy.back }}</RouterLink>
    </p>
    <p v-else>{{ casesPage.loading }}</p>
  </div>

  <article v-else>
    <header class="bg-concrete-deep">
      <div class="mx-auto max-w-3xl px-5 py-12 sm:px-8 sm:py-16">
        <RouterLink
          :to="`/slucajevi/${data.slug}`"
          class="font-semibold underline decoration-2 underline-offset-4 hover:decoration-4"
        >
          {{ copy.back }}
        </RouterLink>
        <h1 class="mt-8 text-4xl leading-none sm:text-6xl">{{ copy.title }}</h1>
        <p class="mt-6 text-xl leading-snug font-bold">{{ data.title }}</p>
        <p class="text-ink-soft mt-2">{{ data.place }}</p>
        <p class="mt-6 max-w-[60ch] text-lg leading-relaxed">{{ copy.intro }}</p>
        <p class="text-ink-soft mt-4 max-w-[60ch]">{{ copy.privacy }}</p>
      </div>
    </header>

    <div class="mx-auto max-w-3xl space-y-16 px-5 pt-12 pb-24 sm:px-8 sm:pt-16">
      <p v-if="!data.petitions.length" class="text-lg">{{ copy.empty }}</p>

      <AccordionRoot v-if="requests.length > 1" v-model="opened" type="multiple" class="space-y-6">
        <AccordionItem
          v-for="{ petition, number } in requests"
          :key="petition.id"
          :value="String(petition.id)"
          class="border-ink border-t-4"
        >
          <AccordionHeader as="h2">
            <AccordionTrigger
              class="group flex w-full items-start justify-between gap-4 py-5 text-left hover:underline hover:decoration-2 hover:underline-offset-4"
            >
              <span>
                <span class="block text-2xl sm:text-3xl">{{ copy.request }} {{ number }}</span>
                <span class="text-ink-soft mt-2 block text-base font-normal">
                  {{ copy.sentOn }} {{ formatDate(petition.sent_on).toLowerCase() }} ·
                  <span :class="{ 'text-minium font-bold': petition.status === 'overdue' }">{{
                    copy.states[petition.status]
                  }}</span>
                </span>
              </span>
              <svg
                viewBox="0 0 16 16"
                class="mt-2 size-6 shrink-0 transition-transform group-data-[state=open]:rotate-180"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                aria-hidden="true"
              >
                <path d="M4 6l4 4 4-4" />
              </svg>
            </AccordionTrigger>
          </AccordionHeader>
          <AccordionContent>
            <ol class="space-y-6 pb-6">
              <li
                v-for="message in petition.messages"
                :key="message.at + message.kind"
                class="border-ink border-t-2 pt-5"
                :class="{ 'bg-concrete-deep -mx-5 px-5 pb-5 sm:-mx-6 sm:px-6': message.kind === 'answer' || message.kind === 'receipt' }"
              >
                <p class="text-sm font-bold tracking-wide uppercase">{{ copy.kinds[message.kind] }}</p>
                <p class="text-ink-soft mt-1">
                  <time :datetime="message.at">{{ dateTime(message.at) }}</time> ·
                  {{ message.kind === 'answer' || message.kind === 'receipt' ? copy.from : copy.to }} {{ message.address }}
                </p>
                <template v-if="message.text">
                  <p v-if="message.subject" class="mt-4 text-lg font-bold">{{ message.subject }}</p>
                  <p class="mt-3 text-lg leading-relaxed whitespace-pre-line">{{ message.text }}</p>
                </template>
                <p v-else class="mt-4 italic">{{ copy.hidden }}</p>
                <p v-if="message.attachments" class="text-ink-soft mt-3 text-sm">{{ copy.attachments(message.attachments) }}</p>
              </li>
            </ol>
          </AccordionContent>
        </AccordionItem>
      </AccordionRoot>

      <ol v-else-if="requests.length" class="space-y-6">
          <li
            v-for="message in requests[0]!.petition.messages"
            :key="message.at + message.kind"
            class="border-ink border-t-2 pt-5"
            :class="{ 'bg-concrete-deep -mx-5 px-5 pb-5 sm:-mx-6 sm:px-6': message.kind === 'answer' || message.kind === 'receipt' }"
          >
            <p class="text-sm font-bold tracking-wide uppercase">{{ copy.kinds[message.kind] }}</p>
            <p class="text-ink-soft mt-1">
              <time :datetime="message.at">{{ dateTime(message.at) }}</time> ·
              {{ message.kind === 'answer' || message.kind === 'receipt' ? copy.from : copy.to }} {{ message.address }}
            </p>
            <template v-if="message.text">
              <p v-if="message.subject" class="mt-4 text-lg font-bold">{{ message.subject }}</p>
              <p class="mt-3 text-lg leading-relaxed whitespace-pre-line">{{ message.text }}</p>
            </template>
            <p v-else class="mt-4 italic">{{ copy.hidden }}</p>
            <p v-if="message.attachments" class="text-ink-soft mt-3 text-sm">{{ copy.attachments(message.attachments) }}</p>
          </li>
      </ol>
    </div>
  </article>
</template>
