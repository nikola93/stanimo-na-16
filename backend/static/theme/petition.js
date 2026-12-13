// Copying and sending a petition, see templates/admin/reports/petition/change_form.html. The server checks everything again.
const form = document.getElementById('petition_form')

if (form) {
  const text = document.getElementById('id_text')
  const status = form.querySelector('.copy [role="status"]')
  const chosen = () => [...form.querySelectorAll('.inspection:has(:checked)')]
  const photoCount = () => form.querySelectorAll('.photos :checked').length

  document.getElementById('copy-letter').addEventListener('click', async () => {
    // The same parts that whole_letter() in reports/petition.py adds.
    const recipients = chosen().map((inspection) => inspection.querySelector('label').textContent)
    const attachments = photoCount() ? `\n\nPrilozi: fotografije (${photoCount()})` : ''
    try {
      await navigator.clipboard.writeText(`${recipients.join('\n')}\n\n${text.value}${attachments}`)
      status.textContent = /\[[^\]]+\]/.test(text.value)
        ? 'Kopirano. U tekstu ima još nepopunjenih uglastih zagrada.'
        : 'Kopirano.'
    } catch {
      status.textContent = 'Nije kopirano. Označite tekst i kopirajte ga ručno.'
    }
  })

  // Other reports need another text, which only the server can write.
  const reports = [...form.querySelectorAll('[name="reports"]')]
  const before = reports.map((report) => report.checked)
  const apply = document.getElementById('apply-reports')
  const showApply = () => (apply.hidden = reports.every((report, index) => report.checked === before[index]))
  reports.forEach((report) => report.addEventListener('change', showApply))

  const dialog = document.getElementById('confirm')

  document.getElementById('send')?.addEventListener('click', () => {
    if (!apply.hidden) {
      apply.querySelector('button').focus()
      return
    }

    // Straight to the first part that is still in square brackets.
    const blank = /\[[^\]]+\]/.exec(text.value)
    if (blank) {
      text.focus()
      text.setSelectionRange(blank.index, blank.index + blank[0].length)
      text.setCustomValidity(`Dopunite: ${blank[0]}`)
      text.reportValidity()
      return
    }

    const emails = chosen().map((inspection) => inspection.querySelector('[data-email]')?.textContent)
    document.getElementById('confirm-emails').textContent = emails.filter(Boolean).join(', ') || '-'
    document.getElementById('confirm-subject').textContent = document.getElementById('id_subject').value
    document.getElementById('confirm-photos').textContent = photoCount()
    document.getElementById('confirm-reply').textContent = document.getElementById('id_reply_to').value || '-'
    dialog.showModal()
  })
  text.addEventListener('input', () => text.setCustomValidity(''))
  document.getElementById('cancel').addEventListener('click', () => dialog.close())

  // A second click must not send the petition again. Disabled only after the form has taken the name of the button.
  form.addEventListener('submit', () => {
    setTimeout(() => form.querySelectorAll('button').forEach((button) => (button.disabled = true)))
  })
  // Back from the next page, the browser shows the form as it was left.
  addEventListener('pageshow', () => form.querySelectorAll('button').forEach((button) => (button.disabled = false)))
}
