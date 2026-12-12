<script setup lang="ts">
import { footer, site } from '../content/landing'
import RichText from './RichText.vue'
</script>

<template>
  <footer class="mx-auto max-w-6xl px-5 sm:px-8">
    <div class="border-ink flex flex-col gap-3 border-t-2 py-10 md:flex-row md:justify-between md:gap-16">
      <p class="font-extrabold">{{ site.name }}</p>
      <p class="max-w-[50ch]"><RichText :text="footer.text" /></p>
    </div>
  </footer>
</template>
