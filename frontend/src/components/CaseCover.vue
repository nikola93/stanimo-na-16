<script setup lang="ts">
import { hero } from '../content/landing'

// The tab icon, drawn large: one line for each life lost, then the red line where it stops.
const lines = Array.from({ length: hero.victims }, (_, i) => 60 + i * 38)
</script>

<template>
  <!-- Stands in for a photo and says nothing about the building, so screen readers skip it. -->
  <svg viewBox="0 0 800 600" aria-hidden="true" class="bg-ink block w-full">
    <path :d="lines.map((x) => `M${x} 230v370`).join('')" stroke-width="13" class="stroke-concrete" />
    <path d="M706 0v600" stroke-width="36" class="stroke-minium-bright" />
    <text x="52" y="160" class="fill-concrete font-extrabold tracking-tight" style="font-size: 106px; font-stretch: 78%">
      {{ hero.title }}
    </text>
  </svg>
</template>
