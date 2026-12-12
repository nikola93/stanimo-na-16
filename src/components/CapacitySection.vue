<script setup lang="ts">
import { capacity } from '../content/landing'
import RichText from './RichText.vue'
</script>

<template>
  <section class="mx-auto grid max-w-6xl gap-x-16 gap-y-8 px-5 py-20 sm:px-8 sm:py-28 md:grid-cols-2">
    <h2>{{ capacity.title }}</h2>
    <div>
      <div class="space-y-6">
        <p v-for="paragraph in capacity.paragraphs" :key="paragraph" class="max-w-[60ch] text-lg leading-relaxed">
          <RichText :text="paragraph" />
        </p>
      </div>
      <div class="border-ink mt-10 border-t-2 pt-6">
        <h3 class="text-minium text-2xl sm:text-3xl">{{ capacity.appeal.title }}</h3>
        <p class="mt-3 max-w-[60ch] text-lg leading-relaxed">{{ capacity.appeal.text }}</p>
      </div>
    </div>
  </section>
</template>
