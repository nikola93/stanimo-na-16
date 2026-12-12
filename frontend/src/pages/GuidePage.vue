<script setup lang="ts">
import { ref } from 'vue'
import GuideTable from '../components/GuideTable.vue'
import RichText from '../components/RichText.vue'
import { guidePage as copy } from '../content/guidePage'
import { reportPage } from '../content/reportPage'

const { options, competence, process, deadlines, silence, petition, contacts, anonymity, crime, sources } = copy
const contents = [process, competence, deadlines, silence, petition, contacts, anonymity, crime]

const copyStatus = ref('')

async function copyLetter() {
  try {
    await navigator.clipboard.writeText(petition.letter)
    copyStatus.value = petition.copied
  } catch {
    copyStatus.value = petition.copyFailed
  }
}
</script>

<template>
  <article>
    <header class="bg-concrete-deep">
      <div class="mx-auto max-w-3xl px-5 py-12 sm:px-8 sm:py-16">
        <h1 class="text-minium text-5xl leading-none sm:text-7xl">{{ reportPage.guide.title }}</h1>
        <p class="mt-8 max-w-[50ch] text-xl leading-snug">{{ copy.intro }}</p>
      </div>
    </header>

    <div class="mx-auto max-w-3xl space-y-12 px-5 pt-12 pb-24 sm:px-8 sm:pt-16">
      <section>
        <h2>{{ options.title }}</h2>
        <p class="mt-5 text-lg leading-relaxed"><RichText :text="options.text" /></p>
        <div class="mt-8 grid gap-x-10 gap-y-8 sm:grid-cols-2">
          <div v-for="option in options.items" :key="option.title" class="border-ink flex flex-col items-start border-t-2 pt-5">
            <h3 class="text-minium text-2xl">{{ option.title }}</h3>
            <p class="mt-2 mb-5 text-lg leading-relaxed">{{ option.text }}</p>
            <RouterLink :to="option.link.href" class="button mt-auto">{{ option.link.label }}</RouterLink>
          </div>
        </div>
      </section>

      <nav aria-labelledby="contents-title" class="pt-8">
        <h2 id="contents-title" class="text-2xl sm:text-3xl">{{ copy.contents }}</h2>
        <ul class="mt-4 gap-x-8 sm:columns-2">
          <li v-for="section in contents" :key="section.id">
            <RouterLink
              :to="`#${section.id}`"
              class="inline-block py-1.5 text-lg font-semibold underline decoration-2 underline-offset-4 hover:decoration-4"
            >
              {{ section.title }}
            </RouterLink>
          </li>
        </ul>
      </nav>

      <section :id="process.id" class="pt-8">
        <h2>{{ process.title }}</h2>
        <ol class="mt-8 space-y-8">
          <li v-for="(step, index) in process.steps" :key="step.title" class="grid grid-cols-[2.5rem_1fr] sm:grid-cols-[4rem_1fr]">
            <span aria-hidden="true" class="text-minium text-2xl font-extrabold sm:text-3xl">{{ index + 1 }}</span>
            <div>
              <h3 class="text-2xl">{{ step.title }}</h3>
              <p class="mt-2 text-lg leading-relaxed">{{ step.text }}</p>
            </div>
          </li>
        </ol>
      </section>

      <section :id="competence.id" class="pt-8">
        <h2>{{ competence.title }}</h2>
        <p v-for="paragraph in competence.paragraphs" :key="paragraph" class="mt-5 text-lg leading-relaxed">
          <RichText :text="paragraph" />
        </p>
        <GuideTable :table="competence.table" class="mt-8" />
        <p class="mt-6 text-lg leading-relaxed">{{ competence.unsure }}</p>
        <h3 class="mt-12 text-2xl">{{ competence.othersTitle }}</h3>
        <GuideTable :table="competence.others" class="mt-6" />
      </section>

      <section v-for="section in [deadlines, silence]" :id="section.id" :key="section.id" class="pt-8">
        <h2>{{ section.title }}</h2>
        <p v-for="paragraph in section.paragraphs" :key="paragraph" class="mt-5 text-lg leading-relaxed">
          <RichText :text="paragraph" />
        </p>
        <GuideTable :table="section.table" class="mt-8" />
      </section>

      <section :id="petition.id" class="pt-8">
        <h2>{{ petition.title }}</h2>
        <p v-for="paragraph in petition.paragraphs" :key="paragraph" class="mt-5 text-lg leading-relaxed">
          <RichText :text="paragraph" />
        </p>

        <h3 class="mt-10 text-2xl">{{ petition.waysTitle }}</h3>
        <ul class="mt-4 list-disc space-y-2 pl-6 text-lg leading-relaxed">
          <li v-for="way in petition.ways" :key="way"><RichText :text="way" /></li>
        </ul>
        <p class="mt-4 text-lg leading-relaxed">
          {{ petition.online.before
          }}<a
            :href="petition.online.href"
            target="_blank"
            rel="noopener noreferrer"
            class="font-semibold underline decoration-2 underline-offset-4 hover:decoration-4"
            >{{ petition.online.label }}<span class="sr-only"> {{ copy.newTab }}</span></a
          >{{ petition.online.after }} {{ petition.proof }}
        </p>

        <h3 class="mt-10 text-2xl">{{ petition.partsTitle }}</h3>
        <ol class="mt-4 list-decimal space-y-2 pl-7 text-lg leading-relaxed">
          <li v-for="part in petition.parts" :key="part" class="pl-1">{{ part }}</li>
        </ol>
        <p class="mt-4 text-lg leading-relaxed">{{ petition.incomplete }}</p>

        <h3 class="mt-10 text-2xl">{{ petition.letterTitle }}</h3>
        <p class="mt-2 text-lg leading-relaxed">{{ petition.letterHint }}</p>
        <div class="border-ink mt-5 rounded-md border-2 bg-white p-5 leading-relaxed wrap-break-word whitespace-pre-line sm:p-8">{{ petition.letter }}</div>
        <div class="mt-5 flex flex-wrap items-center gap-x-6 gap-y-3">
          <button type="button" class="button" @click="copyLetter">{{ petition.copy }}</button>
          <p role="status" class="text-lg font-bold empty:hidden">{{ copyStatus }}</p>
        </div>
      </section>

      <section :id="contacts.id" class="pt-8">
        <h2>{{ contacts.title }}</h2>
        <p class="mt-5 text-lg leading-relaxed">{{ contacts.text }}</p>
        <template v-for="group in contacts.groups" :key="group.title">
          <h3 class="mt-10 text-2xl">{{ group.title }}</h3>
          <ul class="border-ink mt-4 border-t-2 text-lg leading-snug">
            <li v-for="contact in group.items" :key="contact.title" class="border-ink/25 gap-x-6 border-b py-5 sm:grid sm:grid-cols-[2fr_3fr]">
              <div>
                <p class="font-bold">{{ contact.title }}</p>
                <a
                  :href="contact.page"
                  target="_blank"
                  rel="noopener noreferrer"
                  class="text-ink-soft mt-1.5 inline-block text-base underline underline-offset-4 hover:decoration-2"
                  >{{ contacts.page }}<span class="sr-only">: {{ contact.title }} {{ copy.newTab }}</span></a
                >
              </div>
              <div class="mt-3 sm:mt-0">
                <a
                  v-if="contact.email"
                  :href="`mailto:${contact.email}`"
                  class="font-semibold wrap-anywhere underline decoration-2 underline-offset-4 hover:decoration-4"
                  >{{ contact.email.split('@')[0] }}@<wbr />{{ contact.email.split('@')[1] }}</a
                >
                <p v-if="contact.note" :class="{ 'mt-1.5': contact.email }">{{ contact.note }}</p>
              </div>
            </li>
          </ul>
          <RouterLink v-if="group.search" :to="reportPage.inspections.href" class="button mt-6">{{ group.search }}</RouterLink>
        </template>
      </section>

      <section v-for="section in [anonymity, crime]" :id="section.id" :key="section.id" class="pt-8">
        <h2>{{ section.title }}</h2>
        <p v-for="paragraph in section.paragraphs" :key="paragraph" class="mt-5 text-lg leading-relaxed">
          <RichText :text="paragraph" />
        </p>
        <GuideTable :table="section.table" class="mt-8" />
      </section>

      <section>
        <h2 class="text-2xl sm:text-3xl">{{ sources.title }}</h2>
        <p class="mt-4 text-lg leading-relaxed">{{ sources.note }}</p>
        <ul class="border-ink/25 mt-6 border-t">
          <li v-for="source in sources.items" :key="source.href" class="border-ink/25 border-b py-3">
            <a
              :href="source.href"
              target="_blank"
              rel="noopener noreferrer"
              class="font-medium underline underline-offset-4 hover:decoration-2"
              >{{ source.title }}<span class="sr-only"> {{ copy.newTab }}</span></a
            ><template v-if="source.articles">, {{ source.articles }}</template>
          </li>
        </ul>
        <RouterLink to="/prijava" class="button mt-10">{{ reportPage.title }}</RouterLink>
      </section>
    </div>
  </article>
</template>
