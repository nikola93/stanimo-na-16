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

  // While the assistant writes, the page of the draft is read again until it has the text.
  const awaitText = async () => {
    const empty = document.getElementById('empty-answer')
    if (!('awaited' in empty.dataset)) return
    let page
    try {
      const response = await fetch(location.href)
      if (response.ok) page = new DOMParser().parseFromString(await response.text(), 'text/html')
    } catch {
      // No connection. It is tried again.
    }
    const newEmpty = page?.getElementById('empty-answer')
    if (page && !newEmpty) return // Signed out, or the draft is sent or deleted.
    if (!page || 'awaited' in newEmpty.dataset) {
      setTimeout(awaitText, 5000)
      return
    }
    const written = page.getElementById('id_text').value
    if (written && text.value.trim()) {
      // Never over what a person has written.
      document.getElementById('answer-kept').hidden = false
    } else if (written) {
      text.value = written
      document.getElementById('answer-written').hidden = false
    }
    // Now it says that the answer is empty, or that it was not written in time.
    text.removeAttribute('placeholder')
    delete empty.dataset.awaited
    empty.replaceChildren(...newEmpty.childNodes)
    showEmpty()
  }
  setTimeout(awaitText, 5000)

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
