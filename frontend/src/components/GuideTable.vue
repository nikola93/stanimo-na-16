<script setup lang="ts">
import type { GuideTable } from '../content/guidePage'
import RichText from './RichText.vue'

defineProps<{ table: GuideTable }>()

/** Keeps "čl. 18" on one line. */
const keepTogether = (law: string) => law.replace(/(čl\.|st\.) /g, '$1\u00a0')
</script>

<!-- On a phone each row becomes a block with its own labels. The roles keep it a table for screen readers. -->
<template>
  <table role="table" class="border-ink block w-full border-t-2 text-left text-lg leading-snug sm:table">
    <caption class="sr-only">
      {{ table.caption }}
    </caption>
    <thead role="rowgroup" class="sr-only sm:not-sr-only sm:table-header-group">
      <tr role="row" class="border-ink/25 sm:border-b">
        <th
          v-for="column in table.columns"
          :key="column"
          role="columnheader"
          scope="col"
          class="text-ink-soft py-3 pr-6 text-base font-semibold last:pr-0"
        >
          {{ column }}
        </th>
      </tr>
    </thead>
    <tbody role="rowgroup" class="block sm:table-row-group">
      <tr v-for="row in table.rows" :key="row.title" role="row" class="border-ink/25 block border-b py-5 sm:table-row sm:py-0">
        <th
          role="rowheader"
          scope="row"
          class="block font-bold sm:table-cell sm:py-5 sm:pr-6 sm:align-top"
          :class="table.columns.length > 2 ? 'sm:w-2/5' : 'sm:w-1/2'"
        >
          {{ row.title }}
          <span v-if="row.law" class="text-ink-soft mt-1.5 block text-base font-normal">{{ keepTogether(row.law) }}</span>
        </th>
        <td
          v-for="(cell, index) in row.cells"
          :key="index"
          role="cell"
          class="mt-3 block sm:mt-0 sm:table-cell sm:py-5 sm:pr-6 sm:align-top sm:last:pr-0"
        >
          <span aria-hidden="true" class="text-ink-soft block text-base sm:hidden">{{ table.columns[index + 1] }}</span>
          <RichText :text="cell" />
        </td>
      </tr>
    </tbody>
  </table>
</template>
