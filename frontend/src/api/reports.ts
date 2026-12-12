export interface Option {
  value: string
  label: string
}

export interface ReportOptions {
  building_types: Option[]
  issues: Option[]
  municipalities: string[]
  /** Latitude and longitude, by municipality name. */
  municipality_centers: Record<string, [number, number]>
  max_photos: number
  max_photo_mb: number
}

/** Field names match the API, so its validation errors can be shown next to the fields. */
export interface ReportDraft {
  building_type: string
  building_name: string
  municipality: string
  address: string
  /** Decimal degrees, or empty strings without a pin on the map. */
  latitude: string
  longitude: string
  location_in_building: string
  issues: string[]
  description: string
  noticed_on: string
  previous_reports: string
  photos: File[]
}

export type FieldErrors = Partial<Record<keyof ReportDraft, string>>

export class ValidationError extends Error {
  readonly fields: FieldErrors

  constructor(fields: FieldErrors) {
    super('Validation failed')
    this.fields = fields
  }
}

export class TooManyReportsError extends Error {}

/** Errors are string lists, or for list fields sometimes an object of them keyed by item index. */
function firstMessage(error: unknown): string {
  if (typeof error === 'string') return error
  if (error && typeof error === 'object') return firstMessage(Object.values(error)[0])
  return ''
}

/** The preview on GitHub Pages has no backend: it reads the options from a file and cannot send reports. */
export const isPreview = Boolean(import.meta.env.VITE_PREVIEW)

export async function fetchReportOptions(): Promise<ReportOptions> {
  const response = await fetch(isPreview ? `${import.meta.env.BASE_URL}report-options.json` : '/api/report-options/')
  if (!response.ok) throw new Error(`Unexpected status ${response.status}`)
  return response.json()
}

/** A place on the map. The points are latitude and longitude, the bounds south-west and north-east corners. */
export interface MapArea {
  center: [number, number]
  bounds: [[number, number], [number, number]]
}

/**
 * Returns where the address is, null if it is not found, or undefined in the preview, which cannot search.
 * Call it for a finished address, not while typing.
 */
export async function findAddress(address: string, municipality: string): Promise<MapArea | null | undefined> {
  if (isPreview) return undefined
  try {
    const body = new URLSearchParams({ address, municipality })
    const response = await fetch('/api/address-search/', { method: 'POST', body })
    return response.ok ? (await response.json()).area : null
  } catch {
    // The search only helps with the map, so the form works without it.
    return null
  }
}

/** Sends the report and returns its reference. */
export async function submitReport(draft: ReportDraft): Promise<string> {
  const body = new FormData()
  for (const [name, value] of Object.entries(draft)) {
    for (const item of Array.isArray(value) ? value : [value]) {
      if (item) body.append(name, item)
    }
  }

  const response = await fetch('/api/reports/', { method: 'POST', body })
  if (response.status === 400) {
    const errors: Record<string, unknown> = await response.json()
    throw new ValidationError(
      Object.fromEntries(Object.entries(errors).map(([name, error]) => [name, firstMessage(error)])),
    )
  }
  if (response.status === 429) throw new TooManyReportsError()
  if (!response.ok) throw new Error(`Unexpected status ${response.status}`)

  const { reference }: { reference: string } = await response.json()
  return reference
}
