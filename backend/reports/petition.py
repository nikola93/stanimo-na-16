"""The petition (predstavka) that asks an inspection to check a reported building.

The wording and the articles of the law follow the example in frontend/src/content/guidePage.ts.
What only the sender of the petition can know is left in square brackets.
"""

import re

from django.utils import timezone
from django.utils.formats import date_format

from .models import Issue

LETTER = """\
{recipients}

Predmet: Predstavka i zahtev za hitan vanredni inspekcijski nadzor objekta {building}

Na osnovu člana 6. stav 4. i člana 18. Zakona o inspekcijskom nadzoru i čl. 175, 178. i 179. Zakona o planiranju i izgradnji podnosim predstavku zbog stanja objekta {building}.

Predstavku podnosim na osnovu anonimne prijave broj {reference}, koju je {received} primio sajt „Stanimo na 16“. {noticed}:

{issues}
{details}
Objekat svakodnevno koristi [ko i koliko ljudi]. Ovakvo stanje može da ugrozi život i zdravlje ljudi.

Predlažem da inspekcija hitno izađe na teren, utvrdi stanje objekta i po potrebi naloži otklanjanje nedostataka ili zabrani korišćenje objekta ili njegovog dela.

Na osnovu člana 18. st. 6. i 7. Zakona o inspekcijskom nadzoru tražim da me obavestite kako ste postupili po predstavci i kakav je ishod nadzora, na {reply_to}.
{attachments}
[mesto], {today}
{sender}"""


def format_date(date):
    return date_format(date, "j.n.Y.")


def describe_building(report):
    """The name and the full address, without repeating a place that the sender already wrote."""
    parts = [report.building_name, report.address]
    # "Beograd: Zemun" is written as "Zemun, Beograd".
    for place in reversed(report.municipality.split(": ")):
        if not re.search(rf"\b{re.escape(place)}\b", report.address, re.IGNORECASE):
            parts.append(place)
    return ", ".join(parts)


def petition_subject(report):
    return f"Predstavka za građevinsku inspekciju: {describe_building(report)}"


def petition_text(report, inspections, user):
    details = []
    if report.location_in_building:
        details.append(f"Mesto u objektu: {report.location_in_building}")
    details.append(f"Opis iz prijave:\n{report.description}")
    if report.latitude is not None:
        details.append(f"Mesto na mapi: {report.latitude}, {report.longitude}")

    photo_count = report.photos.count()
    return LETTER.format(
        recipients="\n".join(inspection.name for inspection in inspections),
        building=describe_building(report),
        reference=report.reference,
        received=format_date(timezone.localtime(report.created_at)),
        noticed=f"Prema prijavi, {format_date(report.noticed_on)} primećeno je sledeće"
        if report.noticed_on
        else "U prijavi je navedeno sledeće",
        issues="\n".join(f"- {Issue(value).label}" for value in report.issues),
        details="".join(f"\n{detail}\n" for detail in details),
        reply_to=user.email or "[adresa ili imejl za odgovor]",
        attachments=f"\nPrilozi: fotografije ({photo_count})\n" if photo_count else "",
        today=format_date(timezone.localdate()),
        sender=user.get_full_name() or "[ime i prezime ili naziv podnosioca]",
    )
