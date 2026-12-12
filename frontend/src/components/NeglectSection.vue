<script setup lang="ts">
import { neglect } from '../content/landing'
</script>

<template>
  <section class="bg-minium text-white">
    <div class="mx-auto max-w-6xl px-5 py-20 sm:px-8 sm:py-28">
      <h2 class="max-w-[16ch] sm:text-7xl">{{ neglect.title }}</h2>
      <p class="mt-8 max-w-[52ch] text-xl leading-relaxed">{{ neglect.text }}</p>
    </div>
  </section>
</template>
