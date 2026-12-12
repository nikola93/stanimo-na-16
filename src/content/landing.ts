// All landing page copy lives here, so text and images can change without touching components.
// The copy is a first draft and is meant to be replaced.

export interface PageImage {
  /** Path under /public, e.g. "/images/stanica.jpg". Leave empty to show a placeholder. */
  src: string
  alt: string
}

export interface TextItem {
  title: string
  text: string
}

export const site = {
  name: 'Stanimo na 16',
  nav: [
    { label: 'Objekti', href: '#objekti' },
    { label: 'Zahtevi', href: '#zahtevi' },
    { label: 'Prijava', href: '#prijava' },
  ],
}

export const hero = {
  title: 'Stanimo na 16.',
  lead: 'U padu nadstrešnice na Železničkoj stanici u Novom Sadu život je izgubilo 16 ljudi. Taj broj ne sme da raste.',
  primaryAction: { label: 'Pročitajte zahteve', href: '#zahtevi' },
  secondaryAction: { label: 'Prijavite opasan objekat', href: '#prijava' },
  victims: 16,
  tallyLabel: 'Šesnaest linija za šesnaest izgubljenih života. Iza njih je crvena linija na kojoj se staje.',
  stopLabel: 'Ovde se staje.',
}

export const context = {
  title: '1. novembar 2024.',
  paragraphs: [
    'Ljudi su tog dana čekali voz, prolazili, sedeli na klupi. Bili su na mestu koje je moralo da bude bezbedno.',
    'Svakog dana ulazimo u škole, bolnice i stanice i verujemo da je neko proverio krov iznad nas. Tražimo da to poverenje ima pokriće: pregled, nalaz i potpis odgovorne osobe.',
  ],
  image: { src: '', alt: 'Železnička stanica u Novom Sadu' } satisfies PageImage,
}

export const buildings = {
  title: 'Gde inspekcija mora da uđe',
  intro: 'Objekti koje građani koriste svakog dana, često bez izbora da ih zaobiđu.',
  items: [
    { title: 'Škole i vrtići', text: 'Krovovi, plafoni, fiskulturne sale, stepeništa i električne instalacije.' },
    { title: 'Bolnice i domovi zdravlja', text: 'Noseća konstrukcija, liftovi, protivpožarna zaštita i putevi za evakuaciju.' },
    { title: 'Stanice i stajališta', text: 'Nadstrešnice, peroni, pešački mostovi i podzemni prolazi.' },
    { title: 'Ostali javni objekti', text: 'Domovi kulture, sportske hale, pijace, opštinske zgrade i fasade iznad trotoara.' },
  ] satisfies TextItem[],
}

export const demands = {
  title: 'Zahtevamo',
  items: [
    { title: 'Pregledajte objekte.', text: 'Pošaljite nadležne inspekcije na teren, prvo u škole i bolnice.' },
    { title: 'Objavite nalaze.', text: 'Građani imaju pravo da znaju u kakvom je stanju zgrada u koju ulaze.' },
    { title: 'Zatvorite ono što nije bezbedno.', text: 'Objekat koji ugrožava ljude ne sme da radi dok se ne popravi.' },
    { title: 'Odredite rok i odgovornu osobu.', text: 'Svaki utvrđen nedostatak mora da ima datum popravke i ime onoga ko za nju odgovara.' },
  ] satisfies TextItem[],
}

export const report = {
  title: 'Vidite opasnost? Prijavite je.',
  urgent: 'Ako postoji neposredna opasnost, udaljite se i odmah pozovite vatrogasce i spasioce na 193.',
  steps: [
    { title: 'Zabeležite', text: 'Fotografišite oštećenje sa bezbedne udaljenosti. Zapišite adresu i datum.' },
    { title: 'Prijavite', text: 'Pošaljite prijavu nadležnoj inspekciji i upravi objekta, u pisanom obliku.' },
    { title: 'Sačuvajte dokaz', text: 'Zadržite kopiju i broj prijave, da biste mogli da tražite odgovor.' },
  ] satisfies TextItem[],
  note: 'Kontakti nadležnih inspekcija biće objavljeni ovde.',
}

export const footer = {
  text: 'U znak sećanja na 16 ljudi koji su izgubili život posle pada nadstrešnice u Novom Sadu.',
}
