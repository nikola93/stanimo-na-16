<script setup lang="ts">
import { report } from '../content/landing'
</script>

<template>
  <section class="mx-auto grid max-w-6xl gap-x-16 gap-y-10 px-5 py-20 sm:px-8 sm:py-28 md:grid-cols-2">
    <div>
      <h2>{{ report.title }}</h2>
      <p class="mt-6 max-w-[45ch] text-lg leading-relaxed">{{ report.intro }}</p>
      <RouterLink :to="report.action.href" class="button mt-8">{{ report.action.label }}</RouterLink>
      <p class="text-ink-soft mt-4">{{ report.note }}</p>
    </div>
    <div>
      <h3>{{ report.signsTitle }}</h3>
      <ul class="border-ink mt-4 border-t-2">
        <li v-for="sign in report.signs" :key="sign" class="border-ink/25 border-b py-4 text-lg">{{ sign }}</li>
      </ul>
    </div>
  </section>
</template>
