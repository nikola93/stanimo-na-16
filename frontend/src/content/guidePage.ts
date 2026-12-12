// Copy for the guide to official reports at /kome-se-prijavljuje.
// Every legal claim was checked against the laws listed in `sources` on 12 December 2026.

/** `law` is the article a row is based on. The cells follow `columns`, without the first one. */
export interface GuideRow {
  title: string
  law?: string
  cells: string[]
}

export interface GuideTable {
  caption: string
  columns: string[]
  rows: GuideRow[]
}

/** An official address. Without a shared e-mail address, `note` says where to write instead. */
export interface Contact {
  title: string
  email?: string
  note?: string
  /** The authority's own page where the address is published. */
  page: string
}

const inspectionLaw = 'Zakon o inspekcijskom nadzoru'
const buildingLaw = 'Zakon o planiranju i izgradnji'
const criminalCode = 'Krivični zakonik'

export const guidePage = {
  intro: 'Vaše prijave obrađujemo mi i na osnovu njih pišemo nadležnoj inspekciji. Ako želite, možete da joj pišete i sami.',
  contents: 'Na ovoj stranici',
  newTab: '(otvara se u novom tabu)',

  options: {
    title: 'Prijavite nama ili pišite sami',
    text: 'Zvanična prijava inspekciji zove se **predstavka**. Do inspekcije može da stigne na dva načina.',
    items: [
      {
        title: 'Prijavite nama',
        text: 'Popunite obrazac na sajtu. Mi utvrđujemo ko je nadležan, pišemo predstavku i pratimo rokove. Vi ostajete anonimni.',
        link: { label: 'Popunite obrazac', href: '/prijava' },
      },
      {
        title: 'Pišite sami',
        text: 'Prekopirajte naš primer, dopunite ga i pošaljite inspekciji u svoje ime. Odgovor tada stiže vama.',
        link: { label: 'Pogledajte primer', href: '#predstavka' },
      },
    ],
  },

  process: {
    id: 'postupak',
    title: 'Šta se dešava posle prijave',
    steps: [
      {
        title: 'Mi obrađujemo prijavu.',
        text: 'Pregledamo ono što ste poslali, utvrđujemo ko je nadležan i podnosimo predstavku u svoje ime.',
      },
      {
        title: 'Inspektor procenjuje rizik.',
        text: 'Nadzor sme da odbije samo ako proceni da je rizik neznatan ili da je reč o zloupotrebi prava. O tome mora da obavesti onoga ko je podneo predstavku.',
      },
      {
        title: 'Inspekcija izlazi na teren.',
        text: 'Vanredni nadzor se sprovodi i po predstavci, a hitno onda kada treba sprečiti neposrednu opasnost po život ili zdravlje ljudi.',
      },
      { title: 'Piše se zapisnik.', text: 'U njega ulazi sve što je inspektor zatekao i utvrdio.' },
      {
        title: 'Inspektor nalaže mere.',
        text: 'Određuje rok za popravku ili zabranjuje korišćenje objekta dok se nedostaci ne otklone. Ako je sve u redu, i to mora da piše u zapisniku.',
      },
      { title: 'Inspektor se vraća.', text: 'Kontrolnim nadzorom proverava da li je naloženo zaista i urađeno.' },
    ],
  },

  competence: {
    id: 'nadleznost',
    title: 'Ko je nadležan',
    paragraphs: [
      'Za bezbednost zgrade koja se koristi nadležna je **građevinska inspekcija**. Ona može da naloži popravku ili da zabrani korišćenje objekta dok se nedostaci ne otklone.',
      'Kojoj građevinskoj inspekciji pišemo zavisi od toga ko izdaje dozvolu za takav objekat.',
    ],
    table: {
      caption: 'Nadležna građevinska inspekcija prema vrsti objekta',
      columns: ['Objekat', 'Kome pišemo'],
      rows: [
        {
          title: 'Većina škola, vrtića, domova zdravlja, bolnica i drugih javnih objekata',
          law: `${buildingLaw}, čl. 134 i 172`,
          cells: ['Građevinskoj inspekciji **grada ili opštine**'],
        },
        {
          title:
            'Železničke stanice i pruge, državni putevi, aerodromi, bolnice sa više od 500 kreveta, stadioni sa 20.000 i više mesta, objekti viši od 50 metara i kulturna dobra od izuzetnog značaja',
          law: `${buildingLaw}, čl. 133 i 172`,
          cells: ['**Republičkoj** građevinskoj inspekciji, u ministarstvu nadležnom za građevinarstvo'],
        },
        {
          title: 'Isti ti objekti, kada su u celini na teritoriji Vojvodine',
          law: `${buildingLaw}, čl. 134 i 172`,
          cells: ['**Pokrajinskoj** građevinskoj inspekciji'],
        },
      ],
    } satisfies GuideTable,
    unsure: 'Kada nije jasno ko je nadležan, pišemo svima koji dolaze u obzir i navodimo kome je predstavka sve poslata. Uradite isto i ako pišete sami.',
    othersTitle: 'Kada pišemo i drugoj inspekciji',
    others: {
      caption: 'Druge inspekcije prema vrsti problema',
      columns: ['Problem', 'Kome pišemo'],
      rows: [
        {
          title: 'Instalacije koje mogu da izazovu požar, zakrčeni izlazi, neispravna oprema za gašenje',
          law: 'Zakon o zaštiti od požara, čl. 73 i 78',
          cells: ['Inspekciji zaštite od požara, u Ministarstvu unutrašnjih poslova'],
        },
        {
          title: 'Opasnost za ljude koji u objektu rade',
          law: 'Zakon o bezbednosti i zdravlju na radu, čl. 91',
          cells: ['Inspekciji rada'],
        },
        {
          title: 'Škola ili vrtić ne sprovodi mere za bezbednost dece',
          law: 'Zakon o osnovama sistema obrazovanja i vaspitanja, čl. 108 i 169',
          cells: ['Prosvetnoj inspekciji'],
        },
        {
          title: 'Prostorije bolnice ili doma zdravlja ne ispunjavaju propisane uslove',
          law: 'Zakon o zdravstvenoj zaštiti, čl. 35 i 247',
          cells: ['Zdravstvenoj inspekciji'],
        },
      ],
    } satisfies GuideTable,
  },

  deadlines: {
    id: 'rokovi',
    title: 'Koji su rokovi',
    paragraphs: [
      'Za sam izlazak na teren zakon ne propisuje rok. Zato u svakoj predstavci tražimo obaveštenje o tome šta je urađeno, jer za odgovor rok postoji.',
      'Isti rokovi važe i kada pišete sami.',
    ],
    table: {
      caption: 'Rokovi u kojima podnosilac predstavke mora da dobije odgovor',
      columns: ['Obaveza inspekcije', 'U kom roku'],
      rows: [
        {
          title: 'Obaveštenje da nadzor neće biti pokrenut',
          law: `${inspectionLaw}, čl. 18 st. 6`,
          cells: ['Što pre, a najkasnije **30 dana** od prijema predstavke'],
        },
        {
          title: 'Odgovor na pitanje šta je urađeno po predstavci',
          law: `${inspectionLaw}, čl. 18 st. 7`,
          cells: ['**15 dana** od prijema zahteva'],
        },
        {
          title: 'Obaveštenje o ishodu nadzora, kada se zatraži',
          law: `${inspectionLaw}, čl. 18 st. 7`,
          cells: ['**15 dana** od kraja postupka'],
        },
        {
          title: 'Odgovor na pritužbu na rad inspektora',
          law: `${inspectionLaw}, čl. 52`,
          cells: ['**15 dana** od podnošenja'],
        },
        {
          title: 'Kopija zapisnika ili rešenja, na zahtev za pristup informacijama',
          law: 'Zakon o slobodnom pristupu informacijama od javnog značaja, čl. 16',
          cells: ['**15 dana**, a **48 sati** ako je informacija važna za zaštitu života ili zdravlja ljudi'],
        },
      ],
    } satisfies GuideTable,
  },

  silence: {
    id: 'bez-odgovora',
    title: 'Ako inspekcija ne odgovori',
    paragraphs: [
      'Podnosilac predstavke nije stranka u postupku, pa ne može tužbom da natera inspektora da izađe na teren. Zato idemo redom, korak po korak, i za svaki čuvamo pisani trag.',
      'Iste korake možete da preduzmete i vi, ako ste predstavku poslali sami.',
    ],
    table: {
      caption: 'Koraci kada inspekcija ne odgovori',
      columns: ['Šta podnosimo', 'Kome', 'Čemu služi'],
      rows: [
        {
          title: '1. Urgencija i zahtev za pristup informacijama',
          law: 'Zakon o slobodnom pristupu informacijama od javnog značaja, čl. 15, 16 i 22',
          cells: [
            'Istoj inspekciji',
            'Tražimo kopije naloga, zapisnika i rešenja. Ako ih ne dobijemo, žalimo se Povereniku za informacije od javnog značaja.',
          ],
        },
        {
          title: '2. Pritužba na rad inspektora',
          law: `${inspectionLaw}, čl. 52 do 54`,
          cells: [
            'Rukovodiocu inspekcije i njenoj unutrašnjoj kontroli, ako postoji',
            'Na pritužbu moraju da odgovore. Kada inspektor ne preduzme mere za koje je ovlašćen, to je teža povreda radne dužnosti.',
          ],
        },
        {
          title: '3. Zahtev da se preuzme predmet',
          law: `${buildingLaw}, čl. 172 st. 3 i 5`,
          cells: [
            'Republičkoj građevinskoj inspekciji, a u Vojvodini i pokrajinskoj',
            'Republički inspektor može da preuzme predmet kada ga gradska ili opštinska inspekcija ne reši u roku.',
          ],
        },
        {
          title: '4. Predstavka zbog kršenja postupka i rokova',
          law: `${inspectionLaw}, čl. 55`,
          cells: ['Upravnoj inspekciji', 'Ona proverava da li druge inspekcije poštuju zakon koji uređuje njihov rad.'],
        },
        {
          title: '5. Pritužba zbog nepostupanja',
          law: 'Zakon o Zaštitniku građana, čl. 28 i 29',
          cells: [
            'Zaštitniku građana, a u Vojvodini i Pokrajinskom zaštitniku građana',
            'Besplatna je i ima rok od tri godine. Po pravilu se podnosi tek posle obraćanja samom organu.',
          ],
        },
        {
          title: '6. Prijava javnom tužilaštvu',
          law: `${inspectionLaw}, čl. 6 st. 4`,
          cells: ['Osnovnom ili višem javnom tužilaštvu', 'Javni tužilac može da zahteva vanredni inspekcijski nadzor.'],
        },
      ],
    } satisfies GuideTable,
  },

  petition: {
    id: 'predstavka',
    title: 'Ako želite da pišete sami',
    paragraphs: [
      'Predstavku može da podnese svako, a zakon ne propisuje obrazac.',
      'Ne morate da birate. Možete da pišete inspekciji i da objekat prijavite i nama. U našem obrascu tada navedite kome ste već pisali.',
    ],
    waysTitle: 'Kako da je predate',
    ways: [
      '**Lično**, na pisarnici organa. Tražite da vam overe primerak koji ostaje vama.',
      '**Poštom**, preporučeno sa povratnicom.',
      '**Imejlom**, na zvaničnu adresu. Spisak je ispod primera.',
    ],
    online: {
      before: 'Republičkim inspekcijama možete da pišete i preko ',
      label: 'zvaničnog onlajn obrasca',
      href: 'https://inspektor.gov.rs/submission',
      after: '.',
    },
    proof: 'Sačuvajte dokaz o prijemu. Od tog datuma se računaju rokovi.',
    partsTitle: 'Šta treba da sadrži',
    parts: [
      'Naziv inspekcije kojoj pišete.',
      'Vaše ime i adresu ili imejl, da bi mogli da vam odgovore.',
      'Naziv i tačnu adresu objekta.',
      'Šta se vidi, gde tačno, od kada i da li se pogoršava. Pišite činjenice, bez zaključaka o krivici.',
      'Zašto je opasno i ko objekat koristi, na primer deca ili pacijenti.',
      'Fotografije sa datumima, ranije prijave i odgovore na njih.',
      'Šta tražite: hitan vanredni nadzor i obaveštenje o tome šta je urađeno.',
    ],
    incomplete: 'Ako predstavka nije jasna, inspekcija traži da je dopunite. Za to imate 8 dana, inače se smatra da ste odustali.',
    letterTitle: 'Primer koji možete da prekopirate',
    letterHint: 'Delove u uglastim zagradama zamenite svojim podacima.',
    letter: `[Naziv inspekcije]
[Adresa inspekcije]

Predmet: Predstavka i zahtev za hitan vanredni inspekcijski nadzor objekta [naziv i adresa]

Na osnovu člana 6. stav 4. i člana 18. Zakona o inspekcijskom nadzoru i čl. 175, 178. i 179. Zakona o planiranju i izgradnji podnosim predstavku zbog stanja objekta [naziv], [adresa].

Dana [datum] primećeno je sledeće: [šta se vidi, gde tačno i da li se pogoršava]. Objekat svakodnevno koristi [ko i koliko ljudi]. Smatram da postoji neposredna opasnost po život i zdravlje ljudi.

Predlažem da inspekcija hitno izađe na teren, utvrdi stanje objekta i po potrebi naloži otklanjanje nedostataka ili zabrani korišćenje objekta ili njegovog dela.

Na osnovu člana 18. st. 6. i 7. Zakona o inspekcijskom nadzoru tražim da me obavestite kako ste postupili po predstavci i kakav je ishod nadzora, na [adresa ili imejl].

Prilozi: [spisak fotografija sa datumima]

[Mesto i datum]
[Ime, prezime i potpis]`,
    copy: 'Kopirajte tekst',
    copied: 'Tekst je kopiran.',
    copyFailed: 'Tekst nije kopiran. Označite ga i kopirajte ručno.',
  },

  contacts: {
    id: 'adrese',
    title: 'Zvanične imejl adrese',
    text: 'Adrese smo 12. decembra 2026. preuzeli sa zvaničnih stranica. Pre slanja otvorite stranicu organa i proverite da li se adresa promenila.',
    page: 'Zvanična stranica',
    groups: [
      {
        title: 'Građevinska inspekcija',
        items: [
          {
            title: 'Republička',
            email: 'inspekcija@mgsi.gov.rs',
            note: 'Ministarstvo građane upućuje na zvanični onlajn obrazac.',
            page: 'https://www.mgsi.gov.rs/cir/kontakt/sektor-za-inspekcijski-nadzor',
          },
          {
            title: 'Pokrajinska',
            email: 'psegs@vojvodina.gov.rs',
            note: 'Opšta adresa sekretarijata u kom je inspekcija.',
            page: 'https://www.psegs.vojvodina.gov.rs/kontakt/',
          },
          {
            title: 'Beograd',
            email: 'inspekcija@beograd.gov.rs',
            page: 'https://www.beograd.rs/cir/gradska-uprava/a88197/Sekretarijat-za-inspekciju-nadzor-i-komunikaciju.html',
          },
          {
            title: 'Novi Sad',
            email: 'dispecer@inspekcija.novisad.rs',
            page: 'https://novisad.rs/gradska-uprava-za-inspektsi-ske-poslove-0',
          },
          { title: 'Niš', email: 'UKDIP.Info@gu.ni.rs', page: 'https://www.ni.rs/gradjevinska-inspekcija/' },
          {
            title: 'Kragujevac',
            email: 'inspekcija@kg.org.rs',
            page: 'https://kragujevac.ls.gov.rs/tekst/2166/gu-za-inspekcijske-poslove-i-komunalnu-miliciju.php',
          },
        ],
        search: 'Pronađite inspekciju svoje opštine ili grada',
      },
      {
        title: 'Druge inspekcije',
        items: [
          {
            title: 'Inspekcija zaštite od požara',
            note: 'Nismo našli zajedničku adresu. Pišite preko zvaničnog onlajn obrasca.',
            page: 'https://inspektor.gov.rs/submission',
          },
          {
            title: 'Inspekcija rada',
            email: 'inspekcija@minrzs.gov.rs',
            note: 'Na zvaničnoj stranici su i adrese po okruzima.',
            page: 'https://www.minrzs.gov.rs/sr/kontakt',
          },
          {
            title: 'Prosvetna inspekcija',
            email: 'prituzbe-prosvetnainspekcija@prosveta.gov.rs',
            note: 'Adresa ministarstva. Prvo se piše školi, pa prosvetnom inspektoru grada ili opštine.',
            page: 'https://prosveta.gov.rs/prosvetna-inspekcija/podnosenje-predstavki-prosvetnoj-inspekciji/',
          },
          {
            title: 'Zdravstvena inspekcija',
            email: 'zdravstvena.inspekcija@zdravlje.gov.rs',
            page: 'https://inspektor.gov.rs/contact/inspections',
          },
        ],
      },
      {
        title: 'Ako inspekcija ne odgovori',
        items: [
          {
            title: 'Upravna inspekcija',
            email: 'upravni.inspektorat@mduls.gov.rs',
            page: 'https://mduls.gov.rs/o-ministarstvu/upravna-inspekcija/',
          },
          { title: 'Zaštitnik građana', email: 'zastitnik@ombudsman.rs', page: 'https://ombudsman.rs/' },
          {
            title: 'Pokrajinski zaštitnik građana',
            email: 'office@ombudsmanapv.org',
            page: 'https://www.ombudsmanapv.org/riv/index.php/kontakt.html',
          },
          {
            title: 'Poverenik za informacije od javnog značaja',
            email: 'office@poverenik.rs',
            page: 'https://poverenik.rs/kontakt/',
          },
        ],
      },
    ] as { title: string; items: Contact[]; search?: string }[],
  },

  anonymity: {
    id: 'anonimno',
    title: 'Anonimno ili sa potpisom',
    paragraphs: [
      'Kada objekat prijavite nama, ostajete anonimni. Predstavku podnosimo mi, pa i odgovor stiže nama.',
      'Kada pišete sami, birate da li ćete se potpisati. Predstavka može da bude i anonimna, ali inspekcija tada nema kome da odgovori.',
    ],
    table: {
      caption: 'Razlika između prijave preko nas i predstavke koju pošaljete sami',
      columns: ['Šta se razlikuje', 'Preko nas', 'Sami, anonimno', 'Sami, sa potpisom'],
      rows: [
        { title: 'Inspekcija zna vaše ime', cells: ['Ne', 'Ne', 'Da'] },
        { title: 'Inspekcija može da postupi', cells: ['Da', 'Da', 'Da'] },
        { title: 'Ko dobija odgovor inspekcije', cells: ['Mi', 'Niko', 'Vi'] },
        { title: 'Ko nastavlja ako odgovora nema', cells: ['Mi', 'Niko', 'Vi'] },
      ],
    } satisfies GuideTable,
  },

  crime: {
    id: 'krivicna-prijava',
    title: 'Kada se podnosi krivična prijava',
    paragraphs: [
      'Kada za to ima osnova, podnosimo i krivičnu prijavu. Može da je podnese i svako od vas, javnom tužilaštvu ili policiji, pisano ili usmeno. Ne morate da znate ko je odgovoran. Opišite šta se dogodilo i priložite dokaze koje imate.',
      'Da li krivično delo postoji, odlučuju tužilaštvo i sud. Lažna prijava je kažnjiva kada podnosilac **zna** da ono što prijavljuje nije tačno.',
    ],
    table: {
      caption: 'Krivična dela koja mogu da dođu u obzir',
      columns: ['Krivično delo', 'Kada dolazi u obzir', 'Zaprećena kazna'],
      rows: [
        {
          title: 'Izazivanje opšte opasnosti',
          law: `${criminalCode}, čl. 278 st. 2 i 3`,
          cells: [
            'Službeno ili odgovorno lice ne postupa po propisima o merama zaštite i time izazove opasnost za ljude.',
            'Zatvor od 6 meseci do 5 godina, a od 1 do 8 godina na mestu gde je okupljen veći broj ljudi, uz novčanu kaznu',
          ],
        },
        {
          title: 'Nepropisno izvođenje građevinskih radova',
          law: `${criminalCode}, čl. 281`,
          cells: [
            'Lice odgovorno za projekat ili radove ne poštuje propise i time izazove opasnost.',
            'Zatvor od 3 meseca do 5 godina',
          ],
        },
        {
          title: 'Teška dela protiv opšte sigurnosti',
          law: `${criminalCode}, čl. 288 st. 1 i 2`,
          cells: [
            'Zbog jednog od prethodna dva dela neko bude teško povređen ili izgubi život.',
            'Zatvor od 1 do 8 godina, a od 2 do 12 godina u slučaju smrti',
          ],
        },
        {
          title: 'Nesavestan rad u službi',
          law: `${criminalCode}, čl. 361`,
          cells: [
            'Službeno lice očigledno nesavesno radi ili propusti nadzor, pa zbog toga nastupi teža povreda prava ili šteta veća od 450.000 dinara.',
            'Novčana kazna ili zatvor do 3 godine, a za teži oblik od 6 meseci do 5 godina',
          ],
        },
        {
          title: 'Zloupotreba službenog položaja',
          law: `${criminalCode}, čl. 359`,
          cells: [
            'Službeno lice ne izvrši svoju dužnost i time nekome pribavi korist, nanese štetu ili teže povredi nečija prava.',
            'Zatvor od 6 meseci do 5 godina, a više kada je korist velika',
          ],
        },
        {
          title: 'Neprijavljivanje krivičnog dela',
          law: `${criminalCode}, čl. 332 st. 2`,
          cells: [
            'Službeno ili odgovorno lice svesno ne prijavi teže krivično delo za koje je saznalo na dužnosti.',
            'Zatvor od 6 meseci do 5 godina',
          ],
        },
      ],
    } satisfies GuideTable,
  },

  sources: {
    title: 'Izvori',
    note: 'Ovo su informacije, a ne pravni savet. Tekstove zakona proverili smo 12. decembra 2026. Za konkretan slučaj obratite se advokatu.',
    items: [
      { title: inspectionLaw, href: 'https://www.paragraf.rs/propisi/zakon_o_inspekcijskom_nadzoru.html', articles: 'čl. 6, 18, 27, 35, 41 i 52 do 55' },
      { title: buildingLaw, href: 'https://www.paragraf.rs/propisi/zakon_o_planiranju_i_izgradnji.html', articles: 'čl. 133, 134, 172, 175, 178 i 179' },
      { title: criminalCode, href: 'https://www.paragraf.rs/propisi/krivicni-zakonik-2019.html', articles: 'čl. 278, 281, 288, 332, 334, 359 i 361' },
      { title: 'Zakonik o krivičnom postupku', href: 'https://www.paragraf.rs/propisi/zakonik_o_krivicnom_postupku.html', articles: 'čl. 280 i 281' },
      {
        title: 'Zakon o slobodnom pristupu informacijama od javnog značaja',
        href: 'https://www.paragraf.rs/propisi/zakon_o_slobodnom_pristupu_informacijama_od_javnog_znacaja.html',
        articles: 'čl. 15, 16 i 22',
      },
      { title: 'Zakon o Zaštitniku građana', href: 'https://www.paragraf.rs/propisi/zakon_o_zastitniku_gradjana.html', articles: 'čl. 28 i 29' },
      { title: 'Zakon o zaštiti od požara', href: 'https://www.paragraf.rs/propisi/zakon_o_zastiti_od_pozara.html', articles: 'čl. 73 i 78' },
      { title: 'Zakon o bezbednosti i zdravlju na radu', href: 'https://www.paragraf.rs/propisi/zakon_o_bezbednosti_i_zdravlju_na_radu.html', articles: 'čl. 91' },
      {
        title: 'Zakon o osnovama sistema obrazovanja i vaspitanja',
        href: 'https://www.paragraf.rs/propisi/zakon_o_osnovama_sistema_obrazovanja_i_vaspitanja.html',
        articles: 'čl. 108 i 169',
      },
      { title: 'Zakon o zdravstvenoj zaštiti', href: 'https://www.paragraf.rs/propisi/zakon_o_zdravstvenoj_zastiti.html', articles: 'čl. 35, 241 i 247' },
      { title: 'Kontakt centar republičkih inspekcija', href: 'https://inspektor.gov.rs/page/718/kontakt-centar', articles: '' },
    ],
  },
}
