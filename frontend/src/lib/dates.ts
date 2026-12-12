const formats: Record<'day' | 'month' | 'year', Intl.DateTimeFormatOptions> = {
  day: { day: 'numeric', month: 'long', year: 'numeric' },
  month: { month: 'long', year: 'numeric' },
  year: { year: 'numeric' },
}

/** Formats YYYY-MM-DD as "10. decembar 2026.", "Decembar 2026." or "2026.". */
export function formatDate(date: string, precision: keyof typeof formats = 'day'): string {
  const text = new Intl.DateTimeFormat('sr-Latn-RS', { ...formats[precision], timeZone: 'UTC' }).format(new Date(date))
  return text.charAt(0).toUpperCase() + text.slice(1)
}
