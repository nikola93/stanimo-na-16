// Fixed text around the cases. The cases themselves are written in the admin.
export const casesPage = {
  title: 'Slučajevi',
  intro: 'Objekti za koje javnost traži odgovore. Za svaki navodimo šta je potvrđeno, ko šta tvrdi i šta se još ne zna.',
  readMore: 'Pročitajte',
  updated: 'Poslednja izmena:',
  timeline: 'Šta se dogodilo',
  demands: 'Tražimo',
  sources: 'Izvori',
  // "Predstavka" is the legal word, but most people do not know it, so the public pages say "zahtev".
  petitions: {
    title: 'Zahtev inspekciji',
    sent: 'Poslat',
    to: 'Kome:',
    waiting: 'Čeka se odgovor. Rok:',
    answered: 'Inspekcija je odgovorila',
    overdue: 'Rok je istekao, a odgovor nije stigao. Rok je bio',
    link: 'Pogledajte prepisku',
    // Shown only when a case has more than one request, so that an old one without an answer is not hidden.
    all: (count: number) => `Svi zahtevi za ovaj objekat (${count}):`,
    counts: {
      overdue: 'rok istekao bez odgovora',
      waiting: 'čeka se odgovor',
      answered: 'odgovoreno',
    },
  },
  correspondence: {
    title: 'Prepiska sa inspekcijom',
    back: 'Nazad na slučaj',
    intro:
      'Šta smo poslali nadležnim inspekcijama i šta su odgovorile. Ako inspekcija ne pokrene nadzor, mora da nas obavesti u roku od 30 dana.',
    privacy:
      'Iz poruka uklanjamo podatke o ličnosti, i građana i zaposlenih u inspekciji: imena, potpise, adrese, telefone i lične brojeve. Fotografije i prilozi se ne objavljuju.',
    empty: 'Za ovaj objekat još nismo poslali zahtev inspekciji.',
    unavailable: 'Prepiska je dostupna samo na pravom sajtu.',
    request: 'Zahtev',
    // Older requests are closed, so that the latest one is read first.
    sentOn: 'poslat',
    states: {
      waiting: 'čeka se odgovor',
      answered: 'odgovoreno',
      overdue: 'rok istekao bez odgovora',
    },
    kinds: {
      petition: 'Naš zahtev inspekciji',
      receipt: 'Potvrda prijema',
      answer: 'Odgovor inspekcije',
      followup: 'Naša dopuna ili urgencija',
    },
    to: 'Poslato na:',
    from: 'Stiglo sa:',
    hidden: 'Tekst ove poruke ne objavljujemo.',
    attachments: (count: number) => `Prilozi: ${count}. Ne objavljujemo ih.`,
  },
  newTab: '(otvara se u novom tabu)',
  back: 'Svi slučajevi',
  report: { label: 'Prijavite objekat', href: '/prijava' },
  loading: 'Učitavanje…',
  empty: 'Još nema objavljenih slučajeva.',
  failed: 'Slučajevi trenutno ne mogu da se učitaju. Osvežite stranicu ili pokušajte kasnije.',
}
