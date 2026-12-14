"""What the public sees of the petitions about a case: when, to whom, and the letters themselves.

Everything is published by itself, so personal data is removed by itself too: email addresses, phone numbers,
long numbers such as a personal identification number, personal names, signatures and the earlier emails that a
reply quotes. Names in quotation marks stay, because buildings and schools are often named after people.
Photos and attachments are never shown. A person can still hide a text in the admin, see publish_view() in
reports/admin.py.
"""

import re
from datetime import timedelta

from django.utils import timezone

from reports.petition import chosen_inspections, whole_letter

from .names import NAME_FORMS, PLACE_WORDS

# The inspection must tell the sender of a petition within 30 days if it does not start a supervision
# (Zakon o inspekcijskom nadzoru, član 18).
ANSWER_DEADLINE = timedelta(days=30)

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
# Serbian numbers start with +381 or 0. Dates and case numbers such as 351-12/2026 do not.
PHONE = re.compile(r"(\+\s?381|\b0)[\d\s/().-]{6,}\d")
# Long numbers, such as a personal identification number.
LONG_NUMBER = re.compile(r"\b\d{9,}\b")
# Where an email client starts to quote the earlier emails.
QUOTE_START = re.compile(
    r"^\s*(-{2,}\s*(Original Message|Prosleđena poruka|Forwarded message)"
    r"|On .+ wrote:|.+ (je )?napisa(o|la)( je)?:|.+ је написа(о|ла):"
    r"|From: |Od: |Од: )",
    re.IGNORECASE,
)
# The greeting before a signature. What follows it is the signature.
CLOSING = re.compile(
    r"^\s*(s poštovanjem|srdačan pozdrav|srdačno|pozdrav|lep pozdrav|hvala|"
    r"с поштовањем|срдачан поздрав|срдачно|поздрав|леп поздрав|хвала)\b.{0,20}$",
    re.IGNORECASE,
)
WORD = r"[A-ZČĆŠĐŽА-ЯЂЈЉЊЋЏ][a-zčćšđža-яђјљњћџ]+"
# Capitalized words in a row, such as "Poštovani Marko Petroviću" or "Gradska uprava".
CAPITALIZED = re.compile(rf"\b{WORD}(-{WORD})?([ \t]+{WORD}(-{WORD})?)*\b")
# Most Serbian surnames end in -ić, in any case: Petrović, Petrovića, Petroviću...
SURNAME = re.compile(r"[A-ZČĆŠĐŽА-ЯЂЈЉЊЋЏ][a-zčćšđža-яђјљњћџ]+(ić|ић)(a|u|em|i|e|а|у|ем|и|е)?")
# Text in quotation marks, which is kept as it is.
QUOTED = re.compile(r"(„[^“”\n]*[“”]|\"[^\"\n]*\"|“[^”\n]*”|»[^«\n]*«)")

NAME = "[ime uklonjeno]"


def is_first_name(word):
    return word in NAME_FORMS


def is_place(match, tokens):
    """Whether the words are part of the name of a street, a school or another place: Bulevar vojvode Mišića."""
    before = re.findall(r"[\w.]+", match.string[max(0, match.start() - 20) : match.start()])
    words = [word.lower().rstrip(".") for word in (*before[-2:], tokens[0])]
    return any(word in PLACE_WORDS for word in words)


def remove_names(text):
    def words(match):
        tokens = match.group(0).split()
        # A first name alone can be an ordinary word, such as Nada or Vera, so it needs a surname after it.
        names = [bool(SURNAME.fullmatch(token)) for token in tokens]
        for index in range(len(tokens) - 1):
            if is_first_name(tokens[index]):
                names[index] = names[index + 1] = True
        if not any(names) or is_place(match, tokens):
            return match.group(0)
        result, previous = [], False
        for token, name in zip(tokens, names):
            if not name:
                result.append(token)
            elif not previous:
                result.append(NAME)
            previous = name
        return " ".join(result)

    return CAPITALIZED.sub(words, text)


def public_text(text):
    lines = []
    for line in text.replace("\r\n", "\n").split("\n"):
        if QUOTE_START.match(line):
            break
        if line.lstrip().startswith(">"):
            continue
        lines.append(line)
        if CLOSING.match(line):
            lines.append("[potpis uklonjen]")
            break
    text = "\n".join(lines).strip()
    text = EMAIL.sub("[adresa uklonjena]", text)
    text = LONG_NUMBER.sub("[broj uklonjen]", text)
    text = PHONE.sub("[telefon uklonjen]", text)
    # Names in quotation marks stay: the parts at odd indexes are the quoted ones.
    parts = QUOTED.split(text)
    return "".join(part if index % 2 else remove_names(part) for index, part in enumerate(parts))


def domain(address):
    return address.rpartition("@")[2].lower()


def public_messages(petition):
    """The petition and the emails about it, oldest first. Only from and to the addresses it was sent to."""
    sent_on = timezone.localtime(petition.sent_at)
    items = [
        {
            "at": sent_on,
            "kind": "petition",
            "address": ", ".join(sorted({domain(address) for address in petition.sent_to})),
            "subject": "" if petition.hide_text else public_text(petition.subject),
            "text": "" if petition.hide_text else public_text(petition.text or whole_letter(petition)),
            "attachments": len(petition.photos.all()),
        }
    ]
    for message in petition.messages.all():
        if message.incoming:
            # Anyone can write to the address of the site, so only the recipients of the petition count.
            if not message.is_from_recipient:
                continue
            kind, at = ("receipt" if message.is_receipt else "answer"), message.created_at
        elif message.sent_at:
            kind, at = "followup", message.sent_at
        else:
            continue
        items.append(
            {
                "at": timezone.localtime(at),
                "kind": kind,
                "address": domain(message.address),
                "subject": "" if message.hide_text else public_text(message.subject),
                "text": "" if message.hide_text else public_text(message.text),
                "attachments": len(message.attachments.all()),
            }
        )
    return sorted(items, key=lambda item: item["at"])


def summary(petition, messages=None):
    """The state of a petition, for the top of the case."""
    messages = messages if messages is not None else public_messages(petition)
    sent_on = timezone.localdate(petition.sent_at)
    answered = next((item for item in messages if item["kind"] == "answer"), None)
    deadline = sent_on + ANSWER_DEADLINE
    if answered:
        status = "answered"
    elif timezone.localdate() > deadline:
        status = "overdue"
    else:
        status = "waiting"
    return {
        "id": petition.pk,
        "sent_on": sent_on,
        "to": [inspection.name for inspection in chosen_inspections(petition)],
        "deadline": deadline,
        "status": status,
        "answered_on": answered["at"].date() if answered else None,
        "messages": len(messages),
    }


def sent_petitions(case):
    petitions = {report.petition for report in case.reports.all() if report.petition and report.petition.sent_at}
    return sorted(petitions, key=lambda petition: petition.sent_at)
