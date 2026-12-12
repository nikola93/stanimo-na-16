<script setup lang="ts">
import { onUnmounted, ref, watch } from 'vue'
import { reportPage } from '../content/reportPage'

const props = defineProps<{ maxPhotos: number; maxPhotoMb: number }>()
const photos = defineModel<File[]>({ required: true })
const error = defineModel<string | undefined>('error')

const copy = reportPage.photos
const previews = ref<string[]>([])

function revokePreviews() {
  previews.value.forEach((url) => URL.revokeObjectURL(url))
}

watch(
  photos,
  (files) => {
    revokePreviews()
    previews.value = files.map((file) => URL.createObjectURL(file))
  },
  { immediate: true },
)
onUnmounted(revokePreviews)

function addPhotos(event: Event) {
  const input = event.target as HTMLInputElement
  const added = [...(input.files ?? [])]
  // Reset the input so that the same file can be picked again after removing it.
  input.value = ''

  const tooLarge = added.find((file) => file.size > props.maxPhotoMb * 1024 * 1024)
  if (tooLarge) {
    error.value = copy.tooLarge(tooLarge.name, props.maxPhotoMb)
  } else if (photos.value.length + added.length > props.maxPhotos) {
    error.value = copy.tooMany(props.maxPhotos)
  } else {
    error.value = undefined
    photos.value = [...photos.value, ...added]
  }
}

function removePhoto(index: number) {
  error.value = undefined
  photos.value = photos.value.filter((_, i) => i !== index)
}
</script>

<template>
  <fieldset>
    <legend class="text-2xl font-extrabold">
      {{ copy.legend }}
      <span class="text-ink-soft text-base font-normal">({{ reportPage.optional }})</span>
    </legend>
    <p id="photos-hint" class="text-ink-soft mt-2">{{ copy.hint(maxPhotos, maxPhotoMb) }}</p>

    <ul v-if="previews.length" class="mt-5 grid grid-cols-2 gap-4 sm:grid-cols-3">
      <li v-for="(url, index) in previews" :key="url">
        <img :src="url" :alt="photos[index]?.name" class="aspect-4/3 w-full object-cover" />
        <button type="button" class="mt-1 py-1 font-semibold underline underline-offset-4" @click="removePhoto(index)">
          {{ copy.remove }}<span class="sr-only"> {{ photos[index]?.name }}</span>
        </button>
      </li>
    </ul>

    <label
      v-if="photos.length < maxPhotos"
      class="border-ink has-focus-visible:outline-minium mt-5 inline-block cursor-pointer border-2 px-5 py-3 text-lg font-bold outline-offset-4 hover:bg-white has-focus-visible:outline-3"
    >
      {{ copy.add }}
      <input
        id="photos"
        type="file"
        multiple
        accept="image/jpeg,image/png,image/webp"
        class="sr-only"
        :aria-invalid="!!error"
        aria-describedby="photos-hint photos-error"
        @change="addPhotos"
      />
    </label>
    <p id="photos-error" class="text-minium mt-2 font-bold" role="alert">{{ error }}</p>
  </fieldset>
</template>
