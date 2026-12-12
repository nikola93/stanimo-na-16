<script setup lang="ts">
import { hero } from '../content/landing'
import VictimTally from './VictimTally.vue'
</script>

<template>
  <section class="mx-auto max-w-6xl px-5 pt-10 pb-16 sm:px-8 sm:pt-16 sm:pb-24">
    <h1 class="text-[clamp(3.25rem,13vw,10rem)] leading-[0.9]">{{ hero.title }}</h1>

    <div class="mt-8 grid gap-8 md:grid-cols-[3fr_2fr] md:items-end">
      <p class="max-w-[34ch] text-xl leading-snug sm:text-2xl">{{ hero.lead }}</p>
      <div class="flex flex-col items-start gap-4 md:items-end">
        <a :href="hero.primaryAction.href" class="bg-ink text-concrete hover:bg-minium px-6 py-4 text-lg font-bold">
          {{ hero.primaryAction.label }}
        </a>
        <a
          :href="hero.secondaryAction.href"
          class="py-1 text-lg font-semibold underline decoration-2 underline-offset-4 hover:decoration-4"
        >
          {{ hero.secondaryAction.label }}
        </a>
      </div>
    </div>

    <VictimTally class="mt-16 sm:mt-24" :count="hero.victims" :label="hero.tallyLabel" :stop-label="hero.stopLabel" />
  </section>
</template>
