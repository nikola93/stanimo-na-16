<script setup lang="ts">
import { getLocalTimeZone, parseDate, today, type DateValue } from '@internationalized/date'
import {
  CalendarCell,
  CalendarCellTrigger,
  CalendarGrid,
  CalendarGridBody,
  CalendarGridHead,
  CalendarGridRow,
  CalendarHeadCell,
  CalendarHeading,
  CalendarNext,
  CalendarPrev,
  CalendarRoot,
  PopoverContent,
  PopoverPortal,
  PopoverRoot,
  PopoverTrigger,
} from 'reka-ui'
import { computed, ref } from 'vue'

export interface DatePickerCopy {
  placeholder: string
  calendar: string
  previousYear: string
  previousMonth: string
  nextMonth: string
  nextYear: string
  today: string
  clear: string
}

defineOptions({ inheritAttrs: false })
defineProps<{ copy: DatePickerCopy }>()

/** A date as YYYY-MM-DD, or an empty string. Dates after today cannot be picked. */
const model = defineModel<string>({ required: true })

const LOCALE = 'sr-Latn-RS'
const timeZone = getLocalTimeZone()
const maxDate = today(timeZone)
const formatter = new Intl.DateTimeFormat(LOCALE, { dateStyle: 'long' })

const open = ref(false)
const selected = computed(() => (model.value ? parseDate(model.value) : undefined))
const label = computed(() => selected.value && formatter.format(selected.value.toDate(timeZone)))

function pick(date: DateValue | undefined) {
  model.value = date?.toString() ?? ''
  open.value = false
}

const navigation = 'grid size-10 place-items-center rounded hover:bg-concrete disabled:opacity-30'
</script>

<template>
  <PopoverRoot v-model:open="open">
    <PopoverTrigger
      v-bind="$attrs"
      type="button"
      :aria-labelledby="`${$attrs.id}-label ${$attrs.id}-value`"
      class="field flex items-center justify-between gap-4 text-left"
    >
      <span :id="`${$attrs.id}-value`" :class="{ 'text-ink-soft': !label }">{{ label ?? copy.placeholder }}</span>
      <svg viewBox="0 0 20 20" class="size-5 shrink-0" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
        <path d="M3 5h14v12H3zM3 9h14M7 2.5V6M13 2.5V6" />
      </svg>
    </PopoverTrigger>
    <PopoverPortal>
      <PopoverContent
        align="start"
        :side-offset="4"
        :collision-padding="12"
        :aria-label="copy.calendar"
        class="popup max-h-(--reka-popover-content-available-height) overflow-y-auto p-3"
      >
        <CalendarRoot
          v-slot="{ grid, weekDays }"
          :model-value="selected"
          :default-placeholder="selected ?? maxDate"
          :max-value="maxDate"
          :locale="LOCALE"
          :week-starts-on="1"
          :calendar-label="copy.calendar"
          weekday-format="short"
          prevent-deselect
          initial-focus
          @update:model-value="pick"
        >
          <div class="flex items-center justify-between">
            <CalendarPrev :aria-label="copy.previousYear" :class="navigation" :prev-page="(date) => date.subtract({ years: 1 })">
              <svg viewBox="0 0 16 16" class="size-4" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                <path d="m8 3-5 5 5 5M14 3 9 8l5 5" />
              </svg>
            </CalendarPrev>
            <CalendarPrev :aria-label="copy.previousMonth" :class="navigation">
              <svg viewBox="0 0 16 16" class="size-4" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                <path d="m10 3-5 5 5 5" />
              </svg>
            </CalendarPrev>
            <CalendarHeading class="grow text-center font-bold" />
            <CalendarNext :aria-label="copy.nextMonth" :class="navigation">
              <svg viewBox="0 0 16 16" class="size-4" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                <path d="m6 3 5 5-5 5" />
              </svg>
            </CalendarNext>
            <CalendarNext :aria-label="copy.nextYear" :class="navigation" :next-page="(date) => date.add({ years: 1 })">
              <svg viewBox="0 0 16 16" class="size-4" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                <path d="m2 3 5 5-5 5M8 3l5 5-5 5" />
              </svg>
            </CalendarNext>
          </div>
          <CalendarGrid v-for="month in grid" :key="month.value.toString()" class="mt-2">
            <CalendarGridHead>
              <CalendarGridRow class="grid grid-cols-7">
                <CalendarHeadCell v-for="day in weekDays" :key="day" class="text-ink-soft w-10 py-1 text-sm font-normal">
                  {{ day }}
                </CalendarHeadCell>
              </CalendarGridRow>
            </CalendarGridHead>
            <CalendarGridBody>
              <CalendarGridRow v-for="week in month.rows" :key="week[0]?.toString()" class="grid grid-cols-7">
                <CalendarCell v-for="day in week" :key="day.toString()" :date="day">
                  <CalendarCellTrigger
                    :day="day"
                    :month="month.value"
                    class="hover:bg-concrete data-selected:bg-ink data-selected:text-concrete data-today:font-extrabold data-today:underline data-outside-view:invisible data-disabled:pointer-events-none data-disabled:opacity-30 grid size-10 cursor-pointer place-items-center rounded underline-offset-4"
                  />
                </CalendarCell>
              </CalendarGridRow>
            </CalendarGridBody>
          </CalendarGrid>
        </CalendarRoot>
        <div class="border-ink/25 mt-2 flex justify-between border-t pt-2">
          <button type="button" class="hover:bg-concrete rounded px-3 py-2 font-semibold" @click="pick(maxDate)">
            {{ copy.today }}
          </button>
          <button v-if="selected" type="button" class="hover:bg-concrete rounded px-3 py-2 font-semibold" @click="pick(undefined)">
            {{ copy.clear }}
          </button>
        </div>
      </PopoverContent>
    </PopoverPortal>
  </PopoverRoot>
</template>
