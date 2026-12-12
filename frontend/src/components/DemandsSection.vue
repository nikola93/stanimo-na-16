<script setup lang="ts">
import { demands } from '../content/landing'
</script>

<template>
  <section id="zahtevi" class="bg-ink text-concrete">
    <div class="mx-auto grid max-w-6xl gap-12 px-5 py-20 sm:px-8 sm:py-28 md:grid-cols-[1fr_2fr]">
      <h2>{{ demands.title }}</h2>
      <ol class="space-y-12">
        <li v-for="(item, index) in demands.items" :key="item.title" class="grid grid-cols-[2.5rem_1fr] sm:grid-cols-[4rem_1fr]">
          <span aria-hidden="true" class="text-minium-light text-2xl font-extrabold sm:text-3xl">{{ index + 1 }}</span>
          <div>
            <h3 class="text-2xl text-balance sm:text-3xl">{{ item.title }}</h3>
            <p class="text-concrete-deep mt-3 max-w-[55ch] text-lg leading-relaxed">{{ item.text }}</p>
          </div>
        </li>
      </ol>
    </div>
  </section>
</template>
