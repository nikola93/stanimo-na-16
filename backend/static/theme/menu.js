// "Podešavanja" in the menu closes on a click elsewhere or on Escape, like other menus. See base_site.html.
const menus = () => document.querySelectorAll('.settings-menu[open]')

document.addEventListener('click', (event) => {
  for (const menu of menus()) if (!menu.contains(event.target)) menu.open = false
})

document.addEventListener('keydown', (event) => {
  if (event.key !== 'Escape') return
  for (const menu of menus()) {
    menu.open = false
    menu.querySelector('summary').focus()
  }
})
