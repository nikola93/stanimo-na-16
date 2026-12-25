"""What the public sees of the petitions about a case: when, to whom, and the letters themselves.

Everything is published by itself, so personal data is removed by itself too: email addresses, phone numbers,
long numbers such as a personal identification number, personal names, signatures and the earlier emails that a
reply quotes. Names in quotation marks stay, because buildings and schools are often named after people. Web
addresses stay too, so that the links to sources work, but not those to social networks, which name their author.
Photos and attachments are never shown. A person can still hide a text in the admin, see publish_view() in
reports/admin.py.
"""

import re
from datetime import timedelta

from django.utils import timezone

from reports.petition import chosen_inspections, whole_letter

from .names import HONORIFICS, NAME_FORMS, PLACE_WORDS, TITLES

# The inspection must tell the sender of a petition within 30 days if it does not start a supervision
# (Zakon o inspekcijskom nadzoru, član 18).
ANSWER_DEADLINE = timedelta(days=30)

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
# Serbian numbers start with +381 or 0. Dates and case numbers such as 351-12/2026 or XIV-012-345/26 do not.
PHONE = re.compile(r"(\+\s?381|(?<![A-ZА-Я]-)\b0)[\d\s/().-]{6,}\d")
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
    r"^\s*(sa? poštovanjem|srdačan pozdrav|srdačno|pozdrav|lep pozdrav|hvala|"
    r"са? поштовањем|срдачан поздрав|срдачно|поздрав|леп поздрав|хвала)\b.{0,20}$",
    re.IGNORECASE,
)
UPPER = "A-ZČĆŠĐŽА-ЯЂЈЉЊЋЏ"
# A capitalized word, or one in capitals, as names often are under the signature of an official letter.
WORD = rf"[{UPPER}](?:[a-zčćšđža-яђјљњћџ]+|[{UPPER}]+)"
# Capitalized words in a row, such as "Poštovani Marko Petroviću", "Gradska uprava" or "MARKO PETROVIĆ".
CAPITALIZED = re.compile(rf"\b{WORD}(-{WORD})?([ \t]+{WORD}(-{WORD})?)*\b")
# Most Serbian surnames end in -ić, in any case: Petrović, Petrovića, Petroviću...
SURNAME = re.compile(r"[A-ZČĆŠĐŽА-ЯЂЈЉЊЋЏ][a-zčćšđža-яђјљњћџ]+(ić|ић)(a|u|em|i|e|а|у|ем|и|е)?")
# Text in quotation marks, which is kept as it is.
QUOTED = r"„[^“”\n]*[“”]|\"[^\"\n]*\"|“[^”\n]*”|»[^«\n]*«"
# Web addresses. A long number in a link is not a personal one, and the link is dead without it.
URL = r"(?:https?://|www\.)\S+"
LINKS = re.compile(URL)
# A link to a post usually has the username of its author, which is often a personal name.
SOCIAL_LINK = re.compile(
    r"(?:https?://)?\b(?:[\w-]+\.)*(?:(?:x|twitter|facebook|fb|instagram|threads|linkedin|tiktok)\.(?:com|net)|t\.me)"
    r"/[^\s<>\"“”]*[^\s<>\"“”.,;:!?)\]]",
    re.IGNORECASE,
)
KEPT = re.compile(f"{URL}|{QUOTED}")
# The endings of a surname in other cases: Kovač, Kovača, Kovaču; Drljo, Drlje, Drlji.
CASE_ENDINGS = "(a|e|i|o|u|om|em|а|е|и|о|у|ом|ем)?"

NAME = "[ime uklonjeno]"


def outside(pattern, change, text):
    """Changes the text around the matches of the pattern, which stay as they are."""
    result, end = [], 0
    for match in pattern.finditer(text):
        result += [change(text[end : match.start()]), match.group(0)]
        end = match.end()
    return "".join([*result, change(text[end:])])


def without_j(word):
    """Radojica is also written Radoica."""
    return re.sub(r"(?<=[aeiouаеиоу])[jј](?=[aeiouаеиоу])", "", word.lower())


PLAIN_FORMS = {without_j(name) for name in NAME_FORMS}


def is_first_name(word):
    return word in NAME_FORMS or (word[:1].isupper() and without_j(word) in PLAIN_FORMS)


def is_place(match, tokens):
    """Whether the words are part of the name of a street, a school or another place: Bulevar vojvode Mišića."""
    before = re.findall(r"[\w.]+", match.string[max(0, match.start() - 20) : match.start()])
    words = [word.lower().rstrip(".") for word in (*before[-2:], tokens[0])]
    return any(word in PLACE_WORDS for word in words)


def names_after(word, count):
    """How many of the next words are a name because of this one: gospodin Kovač, dipl. inž. Edin Drljo."""
    # Only the last part of "dipl.inž.građ." says what follows.
    word = (word.lower().rstrip(".").rpartition(".")[2]) if word else ""
    if word in HONORIFICS:
        return min(count, 2)
    return 2 if word in TITLES and count >= 2 else 0


def remove_names(text, surnames):
    """Also collects the surnames that only the words around them gave away, for later_mentions()."""

    def words(match):
        tokens = match.group(0).split()
        # Whether a word is the last one in a cell of a table, or on its line.
        gaps = re.findall(r"[ \t]+", match.group(0))
        at_end = bool(re.match(r"[ \t]*([\n\t,;]|$)", match.string[match.end() :]))
        ends = [*("\t" in gap for gap in gaps), at_end]
        # The checks see "MARKO" as "Marko". The text keeps the words as they were written.
        titled = [token.capitalize() if token.isupper() else token for token in tokens]
        # A first name alone can be an ordinary word, such as Nada or Vera, so it needs a surname after it.
        names = [bool(SURNAME.fullmatch(token)) for token in titled]
        for index in range(len(titled) - 1):
            # In "Petrović Marko Načelnik" the surname is already there, so the next word is not one.
            surname_first = index and names[index - 1] and not (index > 1 and is_first_name(titled[index - 2]))
            if is_first_name(titled[index]) and not surname_first:
                names[index] = names[index + 1] = True
            elif names[index] and is_first_name(titled[index + 1]):
                # The surname first: Petrović Marko.
                names[index + 1] = True
        # A second surname of any form, when nothing else follows it: Marko Petrović Kolarov.
        for index in range(2, len(titled)):
            second = SURNAME.fullmatch(titled[index - 1]) and is_first_name(titled[index - 2])
            if second and ends[index] and not ends[index - 1]:
                names[index] = True
        # The word before each place also says what is there: "inženjer" before the run, or "Inženjer" in it.
        before = re.search(r"([\w.]+)[ \t]+$", match.string[: match.start()])
        for index, word in enumerate([before and before.group(1), *tokens]):
            for following in range(index, index + names_after(word, len(tokens) - index)):
                names[following] = True
        if not any(names) or is_place(match, tokens):
            return match.group(0)
        result, previous = [], False
        for index, (token, name) in enumerate(zip(tokens, names)):
            if not name:
                result.append(token)
            elif not previous:
                result.append(NAME)
            last = name and not any(names[index + 1 : index + 2])
            known = SURNAME.fullmatch(titled[index]) or is_first_name(titled[index]) or token.lower() in PLACE_WORDS
            if last and not known and len(token) > 3:
                # In capitals here, but a later mention is usually written normally: DRLJO, then Drlje.
                surnames.add(titled[index])
            previous = name
        return " ".join(result)

    return CAPITALIZED.sub(words, text)


def later_mentions(surnames):
    """The surnames alone, in any case: after "inženjer Edin Drljo", also "Drljo" and "Drlje"."""
    stems = [re.escape(name[:-1] if name[-1] in "aeiouаеиоу" else name) for name in sorted(surnames)]
    return re.compile(rf"\b({'|'.join(stems)}){CASE_ENDINGS}\b")


def remove_private(text):
    """Without the personal data. Other web addresses stay as they are, and names in quotation marks too."""

    def numbers(part):
        return PHONE.sub("[telefon uklonjen]", LONG_NUMBER.sub("[broj uklonjen]", part))

    surnames = set()
    text = SOCIAL_LINK.sub("[link uklonjen]", text)
    text = outside(LINKS, numbers, EMAIL.sub("[adresa uklonjena]", text))
    text = outside(KEPT, lambda part: remove_names(part, surnames), text)
    if surnames:
        text = outside(KEPT, lambda part: later_mentions(surnames).sub(NAME, part), text)
    return text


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
    return remove_private("\n".join(lines).strip())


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
            # Anyone can write to the address of the site, and with any sender, so only the recipients of the
            # petition count, and only when their domain signed the email or a person confirmed it.
            if not message.is_public:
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
