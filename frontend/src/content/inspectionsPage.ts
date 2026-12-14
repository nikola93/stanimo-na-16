// Copy for the search for municipal building inspections at /inspekcije.
import type { EmailKind } from './inspections'

export const inspectionsPage = {
  intro: 'Izaberite opštinu ili grad i saznajte kome da pošaljete predstavku.',
  field: 'Opština ili grad',

  email: 'Imejl',
  phone: 'Telefon inspekcije',
  generalPhone: 'Opšti telefon',
  page: 'Zvanična stranica',
  newTab: '(otvara se u novom tabu)',

  emailKinds: {
    inspection: 'Adresa inspekcije.',
    inspector: 'Službena adresa građevinskog inspektora.',
    head: 'Službena adresa rukovodioca odeljenja u kom je inspekcija.',
    department: 'Adresa odeljenja u kom je inspekcija.',
    service: 'Adresa servisnog centra, koji prosleđuje predstavku građevinskoj inspekciji.',
    general: 'Opšta adresa, jer posebnu za inspekciju nismo našli. Navedite da je predstavka za građevinsku inspekciju.',
    mayor: 'Adresa predsednika opštine, jer drugu nismo našli. Navedite da je predstavka za građevinsku inspekciju.',
  } satisfies Record<EmailKind, string>,
  noEmail: 'Imejl adresu nismo našli. Predstavku predajte na pisarnici ili je pošaljite poštom, preporučeno.',
  unchecked: 'Zvanični sajt nismo uspeli da proverimo, pa adresu potražite na njemu. Predstavku možete da predate i na pisarnici ili da je pošaljete poštom, preporučeno.',
  belgrade: 'U Beogradu je za sve opštine nadležna gradska građevinska inspekcija.',

  checked:
    'Podatke smo 13. decembra 2026. preuzeli sa zvaničnih stranica. Pre slanja otvorite zvaničnu stranicu i proverite da li su se promenili.',
  scope:
    'Železničke stanice, velike bolnice i drugi objekti za koje dozvolu ne izdaje opština ili grad u nadležnosti su republičke ili pokrajinske inspekcije.',
  competence: { label: 'Proverite ko je nadležan', hash: '#nadleznost' },
  petition: { label: 'Pogledajte primer predstavke', hash: '#predstavka' },
}
