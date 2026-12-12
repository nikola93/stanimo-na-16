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
