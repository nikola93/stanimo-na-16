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
      <ol class="text-ink-soft mt-10 max-w-[60ch] space-y-2 text-sm">
        <li v-for="(note, index) in capacity.footnotes" :id="`napomena-${index + 1}`" :key="note.href" class="flex gap-2">
          <span>{{ index + 1 }}.</span>
          <a :href="note.href" target="_blank" rel="noopener noreferrer" class="underline underline-offset-4"
            >{{ note.text }}<span class="sr-only"> (otvara se u novom tabu)</span></a
          >
        </li>
      </ol>
    </div>
  </section>
</template>
