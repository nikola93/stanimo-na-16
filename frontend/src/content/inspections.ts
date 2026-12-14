// Contacts of the building inspections for the search at /inspekcije and the guide.
// The contacts are in backend/reports/inspections.json, because the admin uses them too. Every municipal address and phone
// number was copied from the official page in `page` and checked against it on December 13, 2026.
import data from '../../../backend/reports/inspections.json' with { type: 'json' }

/** Whose address it is, because most municipalities do not publish one for the building inspection itself. */
export type EmailKind = 'inspection' | 'inspector' | 'head' | 'department' | 'service' | 'general' | 'mayor'

export interface InspectionContact {
  email?: string
  kind?: EmailKind
  /** Phone of the inspection or of the department it belongs to. */
  phone?: string
  /** Phone of the municipality, when there is none for the inspection. */
  generalPhone?: string
  /** The official site was down or refused the automated check, so nothing is known about its contacts. */
  unchecked?: boolean
  page: string
}

// The building inspection in Belgrade belongs to the city, not to its municipalities.
const belgradeMunicipalities = [
  'Barajevo',
  'Čukarica',
  'Grocka',
  'Lazarevac',
  'Mladenovac',
  'Novi Beograd',
  'Obrenovac',
  'Palilula',
  'Rakovica',
  'Savski venac',
  'Sopot',
  'Stari grad',
  'Surčin',
  'Voždovac',
  'Vračar',
  'Zemun',
  'Zvezdara',
]

export const inspections: Record<string, InspectionContact> = Object.fromEntries(
  Object.entries(data.municipal as Record<string, InspectionContact>).flatMap(([name, contact]) => [
    [name, contact],
    ...(name === 'Beograd' ? belgradeMunicipalities.map((municipality) => [`Beograd: ${municipality}`, contact]) : []),
  ]),
)

export const { republic, province } = data
