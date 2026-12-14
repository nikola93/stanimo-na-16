<script setup lang="ts">
import { computed, ref } from 'vue'
import FormField from '../components/FormField.vue'
import SearchSelect from '../components/SearchSelect.vue'
import { inspections } from '../content/inspections'
import { inspectionsPage as copy } from '../content/inspectionsPage'
import { reportPage } from '../content/reportPage'

const names = Object.keys(inspections)
const selected = ref('')
const contact = computed(() => inspections[selected.value])

// Short numbers, such as 11011 in Belgrade, have no area code and work only without the country code.
const phoneHref = (phone: string) => {
  const digits = phone.replace(/\D/g, '')
  return digits.startsWith('0') ? `tel:+381${digits.slice(1)}` : `tel:${digits}`
}
</script>

<template>
  <article>
    <header class="bg-concrete-deep">
      <div class="mx-auto max-w-3xl px-5 py-12 sm:px-8 sm:py-16">
        <h1 class="text-minium text-5xl leading-none sm:text-7xl">{{ reportPage.inspections.title }}</h1>
        <p class="mt-8 max-w-[50ch] text-xl leading-snug">{{ copy.intro }}</p>
      </div>
    </header>

    <div class="mx-auto max-w-3xl space-y-12 px-5 pt-12 pb-24 sm:px-8 sm:pt-16">
      <div>
        <FormField id="municipality" v-slot="{ field }" :label="copy.field">
          <SearchSelect v-bind="{ ...field, ...reportPage.building.municipalitySearch }" v-model="selected" :options="names" />
        </FormField>

        <div aria-live="polite">
          <section v-if="contact" class="border-ink mt-10 border-t-2 pt-6 text-lg leading-snug">
            <h2 class="text-minium text-3xl sm:text-4xl">{{ selected }}</h2>
            <p v-if="selected.startsWith('Beograd')" class="mt-3 leading-relaxed">{{ copy.belgrade }}</p>

            <p v-if="!contact.email" class="mt-5 leading-relaxed">{{ contact.unchecked ? copy.unchecked : copy.noEmail }}</p>
            <dl v-if="contact.email || contact.phone || contact.generalPhone" class="mt-5 space-y-5">
              <div v-if="contact.email">
                <dt class="text-ink-soft text-base">{{ copy.email }}</dt>
                <dd class="mt-1">
                  <a
                    :href="`mailto:${contact.email}`"
                    class="text-xl font-semibold wrap-anywhere underline decoration-2 underline-offset-4 hover:decoration-4"
                    >{{ contact.email.split('@')[0] }}@<wbr />{{ contact.email.split('@')[1] }}</a
                  >
                  <p v-if="contact.kind" class="mt-2">{{ copy.emailKinds[contact.kind] }}</p>
                </dd>
              </div>
              <div v-if="contact.phone || contact.generalPhone">
                <dt class="text-ink-soft text-base">{{ contact.phone ? copy.phone : copy.generalPhone }}</dt>
                <dd class="mt-1">
                  <a
                    :href="phoneHref((contact.phone ?? contact.generalPhone)!)"
                    class="text-xl font-semibold underline decoration-2 underline-offset-4 hover:decoration-4"
                    >{{ contact.phone ?? contact.generalPhone }}</a
                  >
                </dd>
              </div>
            </dl>
            <a
              :href="contact.page"
              target="_blank"
              rel="noopener noreferrer"
              class="text-ink-soft mt-6 inline-block text-base underline underline-offset-4 hover:decoration-2"
              >{{ copy.page }}<span class="sr-only">: {{ selected }} {{ copy.newTab }}</span></a
            >
          </section>
        </div>
      </div>

      <div class="space-y-5 text-lg leading-relaxed">
        <p>{{ copy.checked }}</p>
        <p>
          {{ copy.scope }}
          <RouterLink
            :to="reportPage.guide.href + copy.competence.hash"
            class="font-semibold underline decoration-2 underline-offset-4 hover:decoration-4"
            >{{ copy.competence.label }}</RouterLink
          >.
        </p>
        <RouterLink :to="reportPage.guide.href + copy.petition.hash" class="button mt-5">{{ copy.petition.label }}</RouterLink>
      </div>
    </div>
  </article>
</template>
