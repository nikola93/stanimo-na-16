<script setup lang="ts">
import { accountability } from '../content/landing'
</script>

<template>
  <section id="odgovornost" class="bg-concrete-deep">
    <div class="mx-auto max-w-6xl px-5 py-20 sm:px-8 sm:py-28">
      <h2>{{ accountability.title }}</h2>
      <p class="text-minium mt-6 max-w-[24ch] text-2xl leading-tight font-bold text-balance sm:text-4xl">
        {{ accountability.lead }}
      </p>
      <div class="mt-12 grid gap-x-10 gap-y-6 md:grid-cols-3">
        <p v-for="paragraph in accountability.paragraphs" :key="paragraph" class="max-w-[60ch] text-lg leading-relaxed">
          {{ paragraph }}
        </p>
      </div>
    </div>
  </section>
</template>
