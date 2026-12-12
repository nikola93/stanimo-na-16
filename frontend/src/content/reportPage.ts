// Copy for the report form at /prijava. The choices (building types, issues, municipalities) come from the API.

export const reportPage = {
  title: 'Prijavite nebezbedan objekat',
  intro: 'Opišite šta ste primetili i gde. Ne morate da budete stručnjak niti da budete sigurni.',
  privacy:
    'Prijava je anonimna. Ne tražimo ime, telefon ni imejl. Iz fotografija brišemo lokaciju i podatke o uređaju. Nemojte upisivati lične podatke, svoje ni tuđe.',
  disclaimer: 'Ovo nije zvanična prijava državnoj inspekciji.',
  // The titles are here and not with the rest of their pages, so that the router does not load those pages.
  guide: {
    title: 'Kome se šta prijavljuje',
    href: '/kome-se-prijavljuje',
    label: 'Saznajte kome pišemo na osnovu vaše prijave i kako možete da pišete i sami',
  },
  inspections: { title: 'Nađite građevinsku inspekciju', href: '/inspekcije' },
  optional: 'nije obavezno',

  // Shown only on the GitHub Pages preview.
  preview: {
    title: 'Ovo je probna verzija sajta.',
    text: 'Obrazac možete da isprobate, ali se prijave još ne šalju i ne čuvaju.',
    notSent: 'Prijava nije poslata, jer je ovo probna verzija sajta.',
  },

  building: {
    legend: 'Koji je objekat u pitanju?',
    type: 'Vrsta objekta',
    name: 'Naziv objekta',
    nameHint: 'Na primer: Osnovna škola „Đura Jakšić“',
    municipality: 'Opština ili grad',
    municipalitySearch: {
      placeholder: 'Unesite opštinu ili grad',
      emptyText: 'Nema opštine ili grada sa tim nazivom.',
      openLabel: 'Prikažite sve opštine i gradove',
    },
    address: 'Adresa',
    addressHint: 'Ulica, broj i mesto. Ako ne znate adresu, opišite gde se objekat nalazi.',
    choose: 'Izaberite',
    map: {
      label: 'Mesto na mapi',
      hint: 'Označite objekat pinom, da se tačno zna o kom je reč.',
      open: 'Otvorite mapu',
      close: 'Zatvorite mapu',
      instructions: 'Postavite pin na objekat. Mapa se tada približi, da možete da ga namestite tačnije.',
      addressFound: 'Mapa prikazuje mesto koje ste upisali. Postavite pin na objekat.',
      addressMissing: 'Adresa nije nađena na mapi. Pronađite objekat i postavite pin.',
      placed: 'Pin je postavljen. Ako nije na pravom mestu, prevucite ga.',
      placedClosed: 'Pin je postavljen.',
      remove: 'Uklonite pin',
      failed: 'Mapa trenutno ne može da se učita. Prijavu možete da pošaljete i bez nje.',
      mapLabel: 'Mapa. Strelicama je pomerate, a tasterom Enter postavljate pin na njenu sredinu.',
      pinLabel: 'Označeno mesto',
      viewLabel: 'Prikaz mape',
      street: 'Mapa',
      satellite: 'Satelit',
      zoomIn: 'Približite',
      zoomOut: 'Udaljite',
    },
  },

  problem: {
    legend: 'Šta ste primetili?',
    issues: 'Izaberite sve što važi',
    location: 'Gde tačno u objektu?',
    locationHint: 'Na primer: drugi sprat, učionica 12, plafon iznad prozora',
    description: 'Opis',
    descriptionHint: 'Koliko je oštećenje veliko, da li se širi i da li ljudi i dalje koriste taj prostor.',
    noticedOn: 'Kada ste to primetili?',
    datePicker: {
      placeholder: 'Izaberite datum',
      calendar: 'Kalendar',
      previousYear: 'Prethodna godina',
      previousMonth: 'Prethodni mesec',
      nextMonth: 'Sledeći mesec',
      nextYear: 'Sledeća godina',
      today: 'Danas',
      clear: 'Obrišite datum',
    },
    previousReports: 'Da li je problem već nekome prijavljen?',
    previousReportsHint: 'Ako znate, napišite kome, kada i šta je odgovoreno.',
  },

  photos: {
    legend: 'Fotografije',
    hint: (count: number, megabytes: number) =>
      `Do ${count} fotografija, svaka do ${megabytes} MB. Slikajte sa bezbedne udaljenosti i bez ljudi u kadru.`,
    add: 'Dodajte fotografije',
    remove: 'Uklonite',
    tooMany: (count: number) => `Možete da pošaljete najviše ${count} fotografija.`,
    tooLarge: (name: string, megabytes: number) => `Fotografija „${name}“ je veća od ${megabytes} MB.`,
  },

  submit: 'Pošaljite prijavu',
  submitting: 'Prijava se šalje…',
  loading: 'Učitavanje…',

  errors: {
    required: 'Popunite ovo polje.',
    requiredChoice: 'Izaberite jednu od ponuđenih opcija.',
    requiredIssues: 'Izaberite bar jednu stavku.',
    summary: 'Prijava nije poslata. Proverite označena polja.',
    tooManyReports: 'Poslato je previše prijava za kratko vreme. Pokušajte ponovo za sat vremena.',
    failed: 'Prijava nije poslata zbog greške u vezi sa serverom. Vaš unos je sačuvan na stranici, pokušajte ponovo.',
    optionsFailed: 'Obrazac trenutno ne može da se učita. Osvežite stranicu ili pokušajte kasnije.',
  },

  success: {
    title: 'Prijava je primljena.',
    reference: 'Broj prijave',
    text: 'Zapišite ovaj broj. Pošto je prijava anonimna, ne možemo da vam ga pošaljemo naknadno.',
    again: 'Pošaljite još jednu prijavu',
    home: 'Nazad na početnu',
  },
}
