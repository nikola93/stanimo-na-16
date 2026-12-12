<script setup lang="ts">
import { control, divIcon, latLngBounds, map as createMap, marker, tileLayer, type LatLng, type Map, type Marker, type TileLayerOptions } from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { onMounted, onUnmounted, ref, useTemplateRef, watch } from 'vue'
import type { MapArea } from '../api/reports'
import { reportPage } from '../content/reportPage'

/** The map opens at the pin, or else at the address, the municipality or the whole of Serbia. */
const props = defineProps<{ addressArea?: MapArea; center?: [number, number] }>()

/** Decimal degrees, or empty strings without a pin. */
const latitude = defineModel<string>('latitude', { required: true })
const longitude = defineModel<string>('longitude', { required: true })

const copy = reportPage.building.map

// A box around Serbia. The backend accepts the same range, see Report in models.py.
const SERBIA = latLngBounds([41.8, 18.8], [46.2, 23.1])
const TOWN_ZOOM = 13
const SETTLEMENT_ZOOM = 14
const BUILDING_ZOOM = 17

/** The satellite view is offered only where this is set, see README.md. */
const SATELLITE_TILES: string | undefined = import.meta.env.VITE_SATELLITE_TILES

const container = useTemplateRef('container')
const failed = ref(false)
const satellite = ref(false)
let map: Map
let pin: Marker

function createLayers() {
  const createLayer = (url: string, options: TileLayerOptions) =>
    tileLayer(url, { maxZoom: 19, ...options })
      .on('tileload', () => (failed.value = false))
      .on('tileerror', () => (failed.value = true))

  // The links open in a new tab, so that the filled-in form is not lost.
  return {
    street: createLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>',
    }),
    satellite: SATELLITE_TILES
      ? createLayer(SATELLITE_TILES, {
          // There are no sharper images of Serbia, so the last zoom level enlarges these.
          maxNativeZoom: 18,
          attribution:
            'Powered by <a href="https://www.esri.com" target="_blank" rel="noopener">Esri</a> | Esri, Vantor, Earthstar Geographics, and the GIS User Community',
        })
      : undefined,
  }
}

function showPin() {
  if (latitude.value) pin.setLatLng([Number(latitude.value), Number(longitude.value)]).addTo(map)
  else pin.remove()
}

/** A pin outside Serbia is ignored, and one dragged there returns to where it was. */
function place(point: LatLng) {
  if (!SERBIA.contains(point)) return showPin()
  latitude.value = point.lat.toFixed(5)
  longitude.value = point.lng.toFixed(5)
}

/** Every new pin also zooms in, so that a rough first guess is easy to correct. */
function placeAndZoom(point: LatLng) {
  place(point)
  if (map.getZoom() < BUILDING_ZOOM) map.setView(point, Math.min(map.getZoom() + 2, BUILDING_ZOOM))
}

function showAddress({ center, bounds }: MapArea) {
  const zoom = map.getBoundsZoom(bounds)
  map.setView(center, Math.min(Math.max(zoom, SETTLEMENT_ZOOM), BUILDING_ZOOM))
}

function showArea() {
  if (latitude.value) map.setView([Number(latitude.value), Number(longitude.value)], BUILDING_ZOOM)
  else if (props.addressArea) showAddress(props.addressArea)
  else if (props.center) map.setView(props.center, TOWN_ZOOM)
  else map.fitBounds(SERBIA)
}

onMounted(() => {
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)').matches
  map = createMap(container.value!, {
    maxBounds: SERBIA.pad(0.2),
    minZoom: 6,
    zoomControl: false,
    // A double click would place two pins; a single one already zooms in.
    doubleClickZoom: false,
    zoomAnimation: !reducedMotion,
    fadeAnimation: !reducedMotion,
  })
  map.attributionControl.setPrefix(false)
  control.zoom({ zoomInTitle: copy.zoomIn, zoomOutTitle: copy.zoomOut }).addTo(map)

  const layers = createLayers()
  watch(
    satellite,
    () => {
      failed.value = false
      layers.street.remove()
      layers.satellite?.remove()
      map.addLayer(satellite.value && layers.satellite ? layers.satellite : layers.street)
    },
    { immediate: true },
  )

  pin = marker(SERBIA.getCenter(), {
    draggable: true,
    autoPan: true,
    title: copy.pinLabel,
    alt: copy.pinLabel,
    icon: divIcon({
      className: 'text-minium',
      iconSize: [36, 46],
      iconAnchor: [18, 45],
      html: '<svg viewBox="0 0 36 46" fill="currentColor" stroke="white" stroke-width="2"><path d="M18 45C18 45 34 28 34 17A16 16 0 0 0 2 17C2 28 18 45 18 45Z"/><circle cx="18" cy="17" r="5" fill="white"/></svg>',
    }),
  }).on('dragend', () => place(pin.getLatLng()))

  map.on('click', ({ latlng }) => placeAndZoom(latlng))
  map.on('keydown', ({ originalEvent }) => {
    if (originalEvent.key === 'Enter' && originalEvent.target === container.value) placeAndZoom(map.getCenter())
  })

  showArea()
  showPin()
})
onUnmounted(() => map.remove())

watch([latitude, longitude], showPin)
watch(
  () => [props.addressArea, props.center],
  () => latitude.value || showArea(),
)
</script>

<template>
  <!-- Leaflet uses high z-index values; isolate keeps them below the lists and calendars that open over the form. -->
  <div class="isolate">
    <div class="relative">
      <div ref="container" role="application" :aria-label="copy.mapLabel" class="map" />
      <div
        v-if="SATELLITE_TILES"
        role="group"
        :aria-label="copy.viewLabel"
        class="border-ink absolute top-3 right-3 z-1000 flex overflow-hidden rounded-md border-2 bg-white"
      >
        <button
          v-for="view in [false, true]"
          :key="String(view)"
          type="button"
          class="aria-pressed:bg-ink aria-pressed:text-concrete not-aria-pressed:hover:bg-concrete px-3 py-1.5 font-semibold focus-visible:-outline-offset-3"
          :aria-pressed="satellite === view"
          @click="satellite = view"
        >
          {{ view ? copy.satellite : copy.street }}
        </button>
      </div>
    </div>
    <p v-if="failed" role="alert" class="text-minium mt-2 font-bold">{{ copy.failed }}</p>
  </div>
</template>
