// While the assistant writes an answer, see templates/admin/reports/conversation.html.
// Not while a person writes one on the same page.
if (document.querySelector('[data-awaited]') && !document.getElementById('answer_form')) {
  setTimeout(() => location.reload(), 15000)
}

// Sending an answer, see templates/admin/reports/message/change_form.html. The server checks everything again.
const form = document.getElementById('answer_form')

if (form) {
  const dialog = document.getElementById('confirm')
  const text = document.getElementById('id_text')

  // An empty answer cannot be sent or saved. The page says so, and offers to ask the assistant for one.
  const showEmpty = () => {
    const isEmpty = !text.value.trim()
    document.getElementById('empty-answer').hidden = !isEmpty
    form.querySelectorAll(':scope > .submit-row > button').forEach((button) => (button.hidden = isEmpty))
  }
  text.addEventListener('input', showEmpty)

  document.getElementById('send')?.addEventListener('click', () => {
    if (!form.reportValidity()) return
    // Only a message that answers no email has a choice of recipients.
    const address = document.getElementById('id_address')
    if (address) document.getElementById('confirm-address').textContent = address.value
    dialog.showModal()
  })
  document.getElementById('cancel').addEventListener('click', () => dialog.close())

  // A second click must not send it again. Disabled only after the form has taken the name of the button.
  form.addEventListener('submit', () => {
    setTimeout(() => form.querySelectorAll('button').forEach((button) => (button.disabled = true)))
  })
  // Back from the next page, the browser shows the form as it was left.
  addEventListener('pageshow', () => {
    form.querySelectorAll('button').forEach((button) => (button.disabled = false))
    showEmpty()
  })
}
