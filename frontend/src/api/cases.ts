import type { PageImage } from '../content/landing'
import { isPreview } from './reports'

export interface CaseEvent {
  /** YYYY-MM-DD. The precision says how much of it is known. */
  date: string
  precision: 'day' | 'month' | 'year'
  text: string
}

export interface CaseSource {
  publisher: string
  title: string
  url: string
  published_on: string | null
}

/** A request (petition) that we sent to the inspections about the building. */
export interface CasePetition {
  id: number
  sent_on: string
  /** Names of the inspections. */
  to: string[]
  deadline: string
  status: 'waiting' | 'answered' | 'overdue'
  answered_on: string | null
}

export interface CorrespondenceMessage {
  /** ISO date and time. */
  at: string
  kind: 'petition' | 'receipt' | 'answer' | 'followup'
  /** The domain of the inspection, never a whole address. */
  address: string
  /** Without personal data. Empty if a person has hidden the text. */
  subject: string
  text: string
  attachments: number
}

export interface Correspondence {
  slug: string
  title: string
  place: string
  petitions: (CasePetition & { messages: CorrespondenceMessage[] })[]
}

export interface CaseArticle {
  slug: string
  title: string
  place: string
  summary: string
  updated_on: string
  image: PageImage | null
  events: CaseEvent[]
  /** The title is empty for text before the first one. */
  sections: { title: string; paragraphs: string[] }[]
  demands: string[]
  sources: CaseSource[]
  /** Empty unless the case shows them. Missing in an older cases.json of the preview. */
  petitions?: CasePetition[]
}

let loaded: Promise<CaseArticle[]> | undefined

async function load(): Promise<CaseArticle[]> {
  const response = await fetch(isPreview ? `${import.meta.env.BASE_URL}cases.json` : '/api/cases/')
  if (!response.ok) throw new Error(`Unexpected status ${response.status}`)
  return response.json()
}

/** All published cases. They are loaded once per visit, and again if that failed. */
export function fetchCases(): Promise<CaseArticle[]> {
  loaded ??= load().catch((error) => {
    loaded = undefined
    throw error
  })
  return loaded
}

/** Everything that we sent to the inspections about a case, and what they answered. Not in the preview. */
export async function fetchCorrespondence(slug: string): Promise<Correspondence | null> {
  if (isPreview) return null
  const response = await fetch(`/api/cases/${encodeURIComponent(slug)}/prepiska/`)
  if (response.status === 404) return null
  if (!response.ok) throw new Error(`Unexpected status ${response.status}`)
  return response.json()
}
