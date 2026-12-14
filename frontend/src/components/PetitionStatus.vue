<script setup lang="ts">
import type { CasePetition } from '../api/cases'
import { casesPage } from '../content/casesPage'
import { formatDate } from '../lib/dates'

defineProps<{ petition: CasePetition; slug: string }>()

const copy = casesPage.petitions

function lower(date: string) {
  return formatDate(date).toLowerCase()
}
</script>

<template>
  <div class="border-ink border-l-8 bg-white px-5 py-4 sm:px-6">
    <p class="text-sm font-bold tracking-wide uppercase">{{ copy.title }}</p>
    <p class="mt-2 text-lg">
      {{ copy.sent }} <time :datetime="petition.sent_on">{{ lower(petition.sent_on) }}</time>.
      {{ copy.to }} {{ petition.to.join(', ') }}
    </p>
    <p class="mt-2 text-lg font-bold" :class="{ 'text-minium': petition.status === 'overdue' }">
      <template v-if="petition.status === 'answered' && petition.answered_on">
        {{ copy.answered }} <time :datetime="petition.answered_on">{{ lower(petition.answered_on) }}</time>.
      </template>
      <template v-else-if="petition.status === 'overdue'">
        {{ copy.overdue }} <time :datetime="petition.deadline">{{ lower(petition.deadline) }}</time>.
      </template>
      <template v-else>
        {{ copy.waiting }} <time :datetime="petition.deadline">{{ lower(petition.deadline) }}</time>.
      </template>
    </p>
    <RouterLink
      :to="`/slucajevi/${slug}/prepiska`"
      class="mt-3 inline-block font-semibold underline decoration-2 underline-offset-4 hover:decoration-4"
    >
      {{ copy.link }}
    </RouterLink>
  </div>
</template>
