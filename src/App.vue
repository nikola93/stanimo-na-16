<script setup lang="ts">
import AccountabilitySection from './components/AccountabilitySection.vue'
import BuildingsSection from './components/BuildingsSection.vue'
import CapacitySection from './components/CapacitySection.vue'
import ContextSection from './components/ContextSection.vue'
import DemandsSection from './components/DemandsSection.vue'
import HeroSection from './components/HeroSection.vue'
import ReportSection from './components/ReportSection.vue'
import SiteFooter from './components/SiteFooter.vue'
import SiteHeader from './components/SiteHeader.vue'
</script>

<template>
  <SiteHeader />
  <main>
    <HeroSection />
    <ContextSection />
    <BuildingsSection />
    <DemandsSection />
    <CapacitySection />
    <AccountabilitySection />
    <ReportSection />
  </main>
  <SiteFooter />
</template>
