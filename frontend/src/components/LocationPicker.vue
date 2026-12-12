<script setup lang="ts">
import { computed, defineAsyncComponent, ref, watch } from 'vue'
import { findAddress, type MapArea } from '../api/reports'
import { reportPage } from '../content/reportPage'

const props = defineProps<{ address: string; municipality: string; center?: [number, number]; error?: string }>()
const latitude = defineModel<string>('latitude', { required: true })
const longitude = defineModel<string>('longitude', { required: true })

const copy = reportPage.building.map

// The map comes from another server, so it loads only when asked for.
const LocationMap = defineAsyncComponent(() => import('./LocationMap.vue'))
const open = ref(false)

/** Undefined without a search, null when the address was not found. */
const addressArea = ref<MapArea | null>()

const status = computed(() => {
  if (latitude.value) return open.value ? copy.placed : copy.placedClosed
  if (addressArea.value === null) return copy.addressMissing
  return addressArea.value ? copy.addressFound : copy.instructions
})

// An address found in the previous municipality is wrong for the new one.
watch(
  () => props.municipality,
  () => (addressArea.value = undefined),
)

// A placed pin is more precise than the address, so nothing is searched then.
watch([open, () => props.address, () => props.municipality], async (_values, _previous, onCleanup) => {
  if (!open.value || latitude.value) return
  if (!props.address) return (addressArea.value = undefined)

  let outdated = false
  onCleanup(() => (outdated = true))
  const area = await findAddress(props.address, props.municipality)
  if (!outdated) addressArea.value = area
})

function removePin() {
  latitude.value = ''
  longitude.value = ''
}
</script>

<template>
  <div role="group" aria-labelledby="map-label" aria-describedby="map-hint">
    <p id="map-label" class="text-lg font-bold">
      {{ copy.label }}
      <span class="text-ink-soft text-base font-normal">({{ reportPage.optional }})</span>
    </p>
    <p id="map-hint" class="text-ink-soft mt-1">{{ copy.hint }}</p>

    <LocationMap
      v-if="open"
      v-model:latitude="latitude"
      v-model:longitude="longitude"
      :address-area="addressArea ?? undefined"
      :center="center"
      class="mt-3"
    />
    <p v-if="open || latitude" role="status" class="mt-2">{{ status }}</p>

    <div class="mt-3 flex flex-wrap items-center gap-x-6 gap-y-2">
      <button
        type="button"
        class="border-ink border-2 px-5 py-3 text-lg font-bold hover:bg-white"
        :aria-expanded="open"
        @click="open = !open"
      >
        {{ open ? copy.close : copy.open }}
      </button>
      <button v-if="latitude" type="button" class="py-1 font-semibold underline underline-offset-4" @click="removePin">
        {{ copy.remove }}
      </button>
    </div>

    <p v-if="error" class="text-minium mt-2 font-bold">{{ error }}</p>
  </div>
</template>
