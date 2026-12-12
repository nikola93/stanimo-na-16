<script setup lang="ts">
import { buildings } from '../content/landing'
</script>

<template>
  <section id="objekti" class="mx-auto max-w-6xl px-5 py-16 sm:px-8 sm:py-24">
    <h2 class="max-w-[16ch]">{{ buildings.title }}</h2>
    <p class="mt-5 max-w-[55ch] text-lg leading-relaxed">{{ buildings.intro }}</p>
    <dl class="border-ink mt-12 border-t-2">
      <div
        v-for="item in buildings.items"
        :key="item.title"
        class="border-ink/25 grid gap-x-16 gap-y-1 border-b py-6 md:grid-cols-2"
      >
        <dt class="text-xl font-bold sm:text-2xl">{{ item.title }}</dt>
        <dd class="text-ink-soft text-lg leading-relaxed">{{ item.text }}</dd>
      </div>
    </dl>
  </section>
</template>
