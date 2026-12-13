// Cloudflare Email Worker: forwards every received email to the mailbox of the project, and delivers a copy
// to the site. See "Receiving replies" in README.md for the settings MAIL_KEY and FORWARD_TO.
const MAIL_URL = 'https://bezbednagradnja.org/api/mail/'

export default {
  async email(message, env) {
    // Read first, because the email can be read only once.
    const email = await new Response(message.raw).arrayBuffer()
    // The mailbox is the safe copy, so it goes before the site. If this fails, the sender is told.
    await message.forward(env.FORWARD_TO)

    for (let attempt = 1; attempt <= 3; attempt++) {
      try {
        const response = await fetch(MAIL_URL, {
          method: 'POST',
          headers: { Authorization: `Bearer ${env.MAIL_KEY}`, 'Content-Type': 'message/rfc822' },
          body: email,
        })
        if (response.ok) return
        console.error(`The site answered ${response.status}`)
      } catch (error) {
        console.error(`The site cannot be reached: ${error.message}`)
      }
    }
  },
}
