const CYRILLIC_DIGRAPHS: Record<string, string> = { љ: 'lj', њ: 'nj', џ: 'dz', ђ: 'd' }
const CYRILLIC = 'абвгдежзијклмнопрстћуфхцчш'
const LATIN = 'abvgdezzijklmnoprstcufhccs'

/**
 * Folds case, diacritics and script, so that "cacak", "Čačak" and "Чачак" are equal.
 * "đ" is commonly typed as both "dj" and "d", so all three become "d".
 */
export function foldText(text: string): string {
  return text
    .toLowerCase()
    .replace(/[љњџђ]/g, (letter) => CYRILLIC_DIGRAPHS[letter] ?? letter)
    .replace(/[а-шћј]/g, (letter) => LATIN[CYRILLIC.indexOf(letter)] ?? letter)
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .replace(/đ|dj/g, 'd')
    .trim()
}

/** Options that contain the query. Those with a word that starts with it come first. */
export function searchOptions(options: string[], query: string): string[] {
  const folded = foldText(query)
  const matches = options.filter((option) => foldText(option).includes(folded))
  const startsWord = (option: string) => ` ${foldText(option)}`.includes(` ${folded}`)
  return [...matches.filter(startsWord), ...matches.filter((option) => !startsWord(option))]
}
