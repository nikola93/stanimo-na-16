<script setup lang="ts">
import { site } from '../content/landing'
</script>

<template>
  <header class="mx-auto max-w-6xl px-5 sm:px-8">
    <div class="border-ink flex flex-wrap items-center justify-between gap-x-8 gap-y-2 border-b-2 py-3">
      <RouterLink to="/" class="text-lg font-extrabold">{{ site.headerText }}</RouterLink>
      <nav aria-label="Glavna navigacija">
        <ul class="flex flex-wrap gap-x-3 text-sm sm:gap-x-8 sm:text-base">
          <li v-for="link in site.nav" :key="link.href">
            <RouterLink :to="link.href" class="inline-block py-2 font-medium underline-offset-4 hover:underline">{{ link.label }}</RouterLink>
          </li>
        </ul>
      </nav>
    </div>
  </header>
</template>
