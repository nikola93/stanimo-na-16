<script setup lang="ts">
import { report } from '../content/landing'
</script>

<template>
  <section id="prijava" class="mx-auto max-w-6xl px-5 py-20 sm:px-8 sm:py-28">
    <h2 class="max-w-[14ch]">{{ report.title }}</h2>
    <p class="text-minium mt-6 max-w-[45ch] text-xl leading-snug font-bold">{{ report.urgent }}</p>
    <ol class="mt-12 grid gap-10 md:grid-cols-3">
      <li v-for="step in report.steps" :key="step.title">
        <h3>{{ step.title }}</h3>
        <p class="mt-2 max-w-[45ch] text-lg leading-relaxed">{{ step.text }}</p>
      </li>
    </ol>
    <p class="text-ink-soft mt-12 text-lg">{{ report.note }}</p>
  </section>
</template>
