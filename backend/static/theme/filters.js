// The button that opens the filters of a list, and the filters in use next to it. See templates/admin/change_list.html.
const toggle = document.getElementById('filter-toggle')
const panel = document.getElementById('changelist-filter')

toggle?.addEventListener('click', () => {
  panel.hidden = !panel.hidden
  toggle.setAttribute('aria-expanded', String(!panel.hidden))
})

const active = document.createElement('div')
active.className = 'active-filters'

// The first choice of every filter is "all", so anything else that is selected narrows the list.
for (const filter of panel?.querySelectorAll('details') ?? []) {
  const selected = filter.querySelector('li.selected:not(:first-child)')
  if (!selected) continue

  const remove = document.createElement('a')
  remove.href = filter.querySelector('li:first-child a').href
  remove.title = 'Ukloni filter'
  // Without the number of reports at the end.
  remove.textContent = `${filter.dataset.filterTitle}: ${selected.textContent.trim().replace(/ \(\d+\)$/, '')}`
  active.append(remove)
}

if (active.hasChildNodes()) toggle.after(active)
