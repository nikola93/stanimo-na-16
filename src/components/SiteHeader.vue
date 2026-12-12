<script setup lang="ts">
import { site } from '../content/landing'
</script>

<template>
  <header class="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-8 gap-y-2 px-5 py-5 sm:px-8">
    <a href="/" class="text-lg font-extrabold">{{ site.name }}</a>
    <nav aria-label="Glavna navigacija">
      <ul class="flex flex-wrap gap-x-4 sm:gap-x-8">
        <li v-for="link in site.nav" :key="link.href">
          <a :href="link.href" class="inline-block py-2 font-medium underline-offset-4 hover:underline">{{ link.label }}</a>
        </li>
      </ul>
    </nav>
  </header>
</template>
