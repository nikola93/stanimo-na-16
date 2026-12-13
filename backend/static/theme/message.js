// While the assistant writes an answer, see templates/admin/reports/conversation.html.
// Not while a person writes one on the same page.
if (document.querySelector('[data-awaited]') && !document.getElementById('answer_form')) {
  setTimeout(() => location.reload(), 15000)
}

// Sending an answer, see templates/admin/reports/message/change_form.html. The server checks everything again.
const form = document.getElementById('answer_form')

if (form) {
  const dialog = document.getElementById('confirm')

  document.getElementById('send')?.addEventListener('click', () => {
    if (form.reportValidity()) dialog.showModal()
  })
  document.getElementById('cancel').addEventListener('click', () => dialog.close())

  // A second click must not send it again. Disabled only after the form has taken the name of the button.
  form.addEventListener('submit', () => {
    setTimeout(() => form.querySelectorAll('button').forEach((button) => (button.disabled = true)))
  })
  // Back from the next page, the browser shows the form as it was left.
  addEventListener('pageshow', () => form.querySelectorAll('button').forEach((button) => (button.disabled = false)))
}
