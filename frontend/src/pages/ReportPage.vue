<script setup lang="ts">
import { nextTick, onMounted, ref, useTemplateRef } from 'vue'
import {
  fetchReportOptions,
  isPreview,
  submitReport,
  TooManyReportsError,
  ValidationError,
  type FieldErrors,
  type ReportDraft,
  type ReportOptions,
} from '../api/reports'
import DatePicker from '../components/DatePicker.vue'
import FormField from '../components/FormField.vue'
import LocationPicker from '../components/LocationPicker.vue'
import PhotoPicker from '../components/PhotoPicker.vue'
import SearchSelect from '../components/SearchSelect.vue'
import SelectField from '../components/SelectField.vue'
import { reportPage as copy } from '../content/reportPage'

function emptyDraft(): ReportDraft {
  return {
    building_type: '',
    building_name: '',
    municipality: '',
    address: '',
    latitude: '',
    longitude: '',
    location_in_building: '',
    issues: [],
    description: '',
    noticed_on: '',
    previous_reports: '',
    photos: [],
  }
}

const options = ref<ReportOptions>()
const optionsFailed = ref(false)
const draft = ref(emptyDraft())
/** The address once it is typed to the end, for the search on the map. */
const finishedAddress = ref('')
const errors = ref<FieldErrors>({})
const formError = ref('')
const submitting = ref(false)
const reference = ref('')

const form = useTemplateRef('form')
const successTitle = useTemplateRef('successTitle')

onMounted(async () => {
  try {
    options.value = await fetchReportOptions()
  } catch {
    optionsFailed.value = true
  }
})

function validate(): FieldErrors {
  const found: FieldErrors = {}
  if (!draft.value.building_type) found.building_type = copy.errors.requiredChoice
  if (!draft.value.building_name.trim()) found.building_name = copy.errors.required
  if (!draft.value.municipality) found.municipality = copy.errors.requiredChoice
  if (!draft.value.address.trim()) found.address = copy.errors.required
  if (!draft.value.issues.length) found.issues = copy.errors.requiredIssues
  if (!draft.value.description.trim()) found.description = copy.errors.required
  return found
}

async function showErrors(fields: FieldErrors) {
  errors.value = fields
  formError.value = copy.errors.summary
  await nextTick()
  form.value?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus()
}

/**
 * An error disappears once its field is edited, instead of waiting for the next submit.
 * Listen to change, not input: a re-render between the two would undo a checkbox click.
 */
function clearError(event: Event) {
  const field = (event.target as HTMLElement).closest<HTMLElement>('[data-field]')?.dataset.field
  if (field) delete errors.value[field as keyof ReportDraft]
}

async function submit() {
  formError.value = ''
  const found = validate()
  if (Object.keys(found).length) return showErrors(found)

  errors.value = {}
  if (isPreview) {
    formError.value = copy.preview.notSent
    return
  }

  submitting.value = true
  try {
    reference.value = await submitReport(draft.value)
    draft.value = emptyDraft()
    finishedAddress.value = ''
    await nextTick()
    successTitle.value?.focus()
    window.scrollTo({ top: 0 })
  } catch (error) {
    if (error instanceof ValidationError) await showErrors(error.fields)
    else if (error instanceof TooManyReportsError) formError.value = copy.errors.tooManyReports
    else formError.value = copy.errors.failed
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <section v-if="reference" class="mx-auto max-w-3xl px-5 pt-10 pb-24 sm:px-8 sm:pt-16">
    <h1 ref="successTitle" tabindex="-1" class="text-5xl leading-none outline-none sm:text-7xl">{{ copy.success.title }}</h1>
    <p class="mt-10 text-lg">{{ copy.success.reference }}</p>
    <p class="text-4xl font-extrabold tracking-widest sm:text-5xl">{{ reference }}</p>
    <p class="mt-6 max-w-[50ch] text-lg leading-relaxed">{{ copy.success.text }}</p>
    <p class="mt-2 max-w-[50ch] text-lg leading-relaxed">{{ copy.disclaimer }}</p>
    <p class="mt-2 text-lg leading-relaxed">
      <RouterLink :to="copy.guide.href" class="font-semibold underline decoration-2 underline-offset-4 hover:decoration-4">
        {{ copy.guide.label }}
      </RouterLink>
    </p>
    <div class="mt-10 flex flex-wrap items-center gap-x-8 gap-y-4">
      <RouterLink to="/" class="button">{{ copy.success.home }}</RouterLink>
      <button
        type="button"
        class="py-1 text-lg font-semibold underline decoration-2 underline-offset-4 hover:decoration-4"
        @click="reference = ''"
      >
        {{ copy.success.again }}
      </button>
    </div>
  </section>

  <template v-else>
    <header class="bg-concrete-deep sm:py-2">
      <div class="mx-auto max-w-3xl px-5 py-12 sm:px-8 sm:py-16">
        <h1 class="text-minium text-5xl leading-none sm:text-7xl">{{ copy.title }}</h1>
        <p class="mt-8 max-w-[50ch] text-xl leading-snug">{{ copy.intro }}</p>
        <div class="border-ink/25 mt-8 space-y-3 border-t pt-6 text-lg leading-relaxed">
          <p>{{ copy.privacy }}</p>
          <p class="font-bold">{{ copy.disclaimer }}</p>
          <p>
            <RouterLink :to="copy.guide.href" class="font-semibold underline decoration-2 underline-offset-4 hover:decoration-4">
              {{ copy.guide.label }}
            </RouterLink>
          </p>
        </div>
      </div>
    </header>

    <section class="mx-auto max-w-3xl px-5 pt-12 pb-24 sm:px-8 sm:pt-16">
      <div v-if="isPreview" class="border-minium mb-12 border-2 p-5 text-lg leading-relaxed">
        <p class="font-bold">{{ copy.preview.title }}</p>
        <p>{{ copy.preview.text }}</p>
      </div>

      <p v-if="optionsFailed" role="alert" class="text-minium text-lg font-bold">{{ copy.errors.optionsFailed }}</p>
      <p v-else-if="!options" class="text-lg">{{ copy.loading }}</p>

      <form v-else ref="form" novalidate class="space-y-14" @change="clearError" @submit.prevent="submit">
        <fieldset class="space-y-7">
          <legend class="text-2xl font-extrabold">{{ copy.building.legend }}</legend>
          <FormField id="building_type" v-slot="{ field }" :label="copy.building.type" :error="errors.building_type">
            <SelectField
              v-bind="field"
              v-model="draft.building_type"
              :options="options.building_types"
              :placeholder="copy.building.choose"
              aria-required="true"
              @update:model-value="delete errors.building_type"
            />
          </FormField>
          <FormField
            id="building_name"
            v-slot="{ field }"
            :label="copy.building.name"
            :hint="copy.building.nameHint"
            :error="errors.building_name"
          >
            <input v-bind="field" v-model="draft.building_name" type="text" maxlength="200" autocomplete="off" required />
          </FormField>
          <FormField id="municipality" v-slot="{ field }" :label="copy.building.municipality" :error="errors.municipality">
            <SearchSelect
              v-bind="{ ...field, ...copy.building.municipalitySearch }"
              v-model="draft.municipality"
              :options="options.municipalities"
              required
              @update:model-value="delete errors.municipality"
            />
          </FormField>
          <FormField
            id="address"
            v-slot="{ field }"
            :label="copy.building.address"
            :hint="copy.building.addressHint"
            :error="errors.address"
          >
            <input
              v-bind="field"
              v-model="draft.address"
              type="text"
              maxlength="300"
              autocomplete="off"
              required
              @change="finishedAddress = draft.address.trim()"
            />
          </FormField>
          <LocationPicker
            v-model:latitude="draft.latitude"
            v-model:longitude="draft.longitude"
            :address="finishedAddress"
            :municipality="draft.municipality"
            :center="options.municipality_centers[draft.municipality]"
            :error="errors.latitude ?? errors.longitude"
            @update:latitude="((errors.latitude = undefined), (errors.longitude = undefined))"
          />
        </fieldset>

        <fieldset class="space-y-7">
          <legend class="text-2xl font-extrabold">{{ copy.problem.legend }}</legend>
          <div data-field="issues" role="group" aria-labelledby="issues-label" :aria-describedby="errors.issues && 'issues-error'">
            <p id="issues-label" class="text-lg font-bold">{{ copy.problem.issues }}</p>
            <div class="mt-2">
              <label v-for="issue in options.issues" :key="issue.value" class="flex items-center gap-3 py-2 text-lg">
                <input v-model="draft.issues" type="checkbox" :value="issue.value" :aria-invalid="!!errors.issues" />
                {{ issue.label }}
              </label>
            </div>
            <p v-if="errors.issues" id="issues-error" class="text-minium mt-2 font-bold">{{ errors.issues }}</p>
          </div>
          <FormField
            id="location_in_building"
            v-slot="{ field }"
            :label="copy.problem.location"
            :hint="copy.problem.locationHint"
            :error="errors.location_in_building"
            optional
          >
            <input v-bind="field" v-model="draft.location_in_building" type="text" maxlength="200" autocomplete="off" />
          </FormField>
          <FormField
            id="description"
            v-slot="{ field }"
            :label="copy.problem.description"
            :hint="copy.problem.descriptionHint"
            :error="errors.description"
          >
            <textarea v-bind="field" v-model="draft.description" rows="6" maxlength="5000" required />
          </FormField>
          <FormField
            id="noticed_on"
            v-slot="{ field }"
            :label="copy.problem.noticedOn"
            :error="errors.noticed_on"
            optional
          >
            <DatePicker
              v-bind="field"
              v-model="draft.noticed_on"
              :copy="copy.problem.datePicker"
              class="sm:max-w-80"
              @update:model-value="delete errors.noticed_on"
            />
          </FormField>
          <FormField
            id="previous_reports"
            v-slot="{ field }"
            :label="copy.problem.previousReports"
            :hint="copy.problem.previousReportsHint"
            :error="errors.previous_reports"
            optional
          >
            <textarea v-bind="field" v-model="draft.previous_reports" rows="3" maxlength="2000" />
          </FormField>
        </fieldset>

        <PhotoPicker
          v-model="draft.photos"
          v-model:error="errors.photos"
          :max-photos="options.max_photos"
          :max-photo-mb="options.max_photo_mb"
        />

        <div>
          <p role="alert" class="text-minium mb-5 text-lg font-bold empty:hidden">{{ formError }}</p>
          <button type="submit" class="button" :disabled="submitting">
            {{ submitting ? copy.submitting : copy.submit }}
          </button>
        </div>
      </form>
    </section>
  </template>
</template>
