<script setup lang="ts">
import { context } from '../content/landing'
import ImageSlot from './ImageSlot.vue'
</script>

<template>
  <section class="mx-auto grid max-w-6xl gap-10 px-5 py-16 sm:px-8 sm:py-24 md:grid-cols-2 md:gap-16">
    <ImageSlot :image="context.image" />
    <div class="self-center">
      <h2>{{ context.title }}</h2>
      <p v-for="paragraph in context.paragraphs" :key="paragraph" class="mt-6 max-w-[60ch] text-lg leading-relaxed">
        {{ paragraph }}
      </p>
    </div>
  </section>
</template>
