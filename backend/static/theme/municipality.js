// The list of municipalities next to the search, see templates/admin/search_form.html.
// It works as SearchSelect.vue on the public site, and a picked municipality is searched at once.
const input = document.getElementById('municipality-search')

// The same as foldText() in frontend/src/lib/search.ts: "cacak", "Čačak" and "Чачак" are equal.
const DIGRAPHS = { љ: 'lj', њ: 'nj', џ: 'dz', ђ: 'd' }
const CYRILLIC = 'абвгдежзијклмнопрстћуфхцчш'
const LATIN = 'abvgdezzijklmnoprstcufhccs'
const fold = (text) =>
  text
    .toLowerCase()
    .replace(/[љњџђ]/g, (letter) => DIGRAPHS[letter])
    .replace(/[а-шћј]/g, (letter) => LATIN[CYRILLIC.indexOf(letter)] ?? letter)
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .replace(/đ|dj/g, 'd')
    .trim()

if (input) {
  const list = document.getElementById('municipalities')
  const options = [...list.querySelectorAll('[role=option]')]
  const places = options.filter((option) => option.dataset.value)
  const names = new Map(places.map((option) => [option, fold(option.textContent)]))
  const nothing = list.querySelector('.no-results')
  const chosen = input.value
  let active

  const setActive = (option) => {
    active?.classList.remove('is-active')
    active = option
    active?.classList.add('is-active')
    active?.scrollIntoView({ block: 'nearest' })
    if (active) input.setAttribute('aria-activedescendant', active.id)
    else input.removeAttribute('aria-activedescendant')
  }

  const show = () => {
    // The field shows the chosen municipality, and then the list offers everything again.
    const query = input.value === chosen ? '' : fold(input.value)
    const startsWord = (option) => ` ${names.get(option)}`.includes(` ${query}`)
    const matches = places.filter((option) => names.get(option).includes(query))
    for (const option of options) option.hidden = option.dataset.value ? !matches.includes(option) : Boolean(query)
    // Those with a word that starts with the query come first.
    const isSecond = (option) => query && !startsWord(option)
    nothing.before(...places.filter((option) => !isSecond(option)), ...places.filter(isSecond))
    nothing.hidden = matches.length > 0
    list.hidden = false
    input.setAttribute('aria-expanded', 'true')
    setActive(query ? undefined : options.find((option) => option.getAttribute('aria-selected') === 'true'))
  }

  const hide = () => {
    list.hidden = true
    input.setAttribute('aria-expanded', 'false')
    setActive()
  }

  const pick = (option) => {
    input.value = option.dataset.value
    hide()
    input.form.requestSubmit()
  }

  const move = (step) => {
    const visible = [...list.querySelectorAll('[role=option]:not([hidden])')]
    const index = visible.indexOf(active)
    const next = index < 0 ? (step > 0 ? 0 : visible.length - 1) : (index + step + visible.length) % visible.length
    setActive(visible[next])
  }

  input.addEventListener('focus', () => input.select())
  input.addEventListener('click', show)
  input.addEventListener('input', show)
  input.addEventListener('blur', hide)
  input.addEventListener('keydown', (event) => {
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault()
      if (list.hidden) show()
      else move(event.key === 'ArrowDown' ? 1 : -1)
    } else if (event.key === 'Escape' && !list.hidden) {
      event.preventDefault()
      hide()
    } else if (event.key === 'Enter' && active && !list.hidden) {
      // Without a picked one, Enter searches what is written, such as "beograd" for all its parts.
      event.preventDefault()
      pick(active)
    }
  })

  // The field keeps the focus while the list is used with the mouse.
  list.addEventListener('mousedown', (event) => event.preventDefault())
  list.addEventListener('click', (event) => {
    const option = event.target.closest('[role=option]')
    if (option) pick(option)
  })
  list.addEventListener('mousemove', (event) => {
    const option = event.target.closest('[role=option]')
    if (option && option !== active) setActive(option)
  })

  // An arrow that opens the list, or an X when the list is searched by a municipality.
  const button = input.nextElementSibling
  button.addEventListener('mousedown', (event) => event.preventDefault())
  button.addEventListener('click', () => {
    if (button.matches('.clear')) return pick(options[0])
    if (!list.hidden) return hide()
    input.focus()
    show()
  })
}
