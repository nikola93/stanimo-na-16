"""The earlier emails that a reply repeats under its own text."""

import re

# Where an email client starts to quote the earlier emails.
QUOTE_START = re.compile(
    r"^\s*(-{2,}\s*(Original Message|Prosleđena poruka|Forwarded message)"
    r"|On .+ wrote:|.+ (je )?napisa(o|la)( je)?:|.+ је написа(о|ла):"
    r"|From: |Od: |Од: )",
    re.IGNORECASE,
)


def split_quote(text):
    """The text of an email without the emails that it repeats, and those. Nothing is lost between the two."""
    lines = text.replace("\r\n", "\n").split("\n")
    start = next((index for index, line in enumerate(lines) if QUOTE_START.match(line)), len(lines))
    # Some programs only mark the lines. An answer between them stays whole, because it needs what it answers.
    while start and (not lines[start - 1].strip() or lines[start - 1].lstrip().startswith(">")):
        start -= 1
    own, quoted = "\n".join(lines[:start]).strip(), "\n".join(lines[start:]).strip()
    # A forwarded email has nothing of its own, so it is not hidden.
    return (own, quoted) if own else (text, "")
