"""The petition (predstavka) that asks an inspection to check a reported building.

The wording and the articles of the law follow the example in frontend/src/content/guidePage.ts.
What only the sender of the petition can know is left in square brackets.
"""

import re
from email.utils import parseaddr

from django.conf import settings
from django.core.mail import EmailMessage
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.text import slugify

from cases.models import Case

from .inspections import inspections_for
from .models import BuildingType, Issue, Message, Petition, Report, ReportPhoto, last
from .similar import similar_cases, similar_reports, simplify

LETTER = """\
Predmet: Predstavka i zahtev za hitan vanredni inspekcijski nadzor objekta {building}

Na osnovu člana 6. stav 4. i člana 18. Zakona o inspekcijskom nadzoru i čl. 175, 178. i 179. Zakona o planiranju i izgradnji podnosim predstavku zbog stanja objekta {building}.

{findings}

Objekat svakodnevno koristi [ko i koliko ljudi]. Ovakvo stanje može da ugrozi život i zdravlje ljudi.

Predlažem da inspekcija hitno izađe na teren, utvrdi stanje objekta i po potrebi naloži otklanjanje nedostataka ili zabrani korišćenje objekta ili njegovog dela.

Na osnovu člana 18. st. 6. i 7. Zakona o inspekcijskom nadzoru tražim da me obavestite kako ste postupili po predstavci i kakav je ishod nadzora, na {reply_to}.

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


def describe_findings(report):
    """What was reported. What the sender wrote about earlier reports is left out, because it can reveal them."""
    parts = ["\n".join(f"- {Issue(value).label}" for value in report.issues)]
    if report.location_in_building:
        parts.append(f"Mesto u objektu: {report.location_in_building}")
    parts.append(f"Opis iz prijave:\n{report.description}")
    if report.latitude is not None:
        parts.append(f"Mesto na mapi: {report.latitude}, {report.longitude}\n{report.map_url}")
    return "\n\n".join(parts)


def describe_reports(reports):
    first, *others = reports
    if not others:
        noticed = (
            f"Prema prijavi, {format_date(first.noticed_on)} primećeno je sledeće"
            if first.noticed_on
            else "U prijavi je navedeno sledeće"
        )
        return (
            f"Predstavku podnosim na osnovu anonimne prijave {first.reference}, koju je "
            f"{format_date(timezone.localtime(first.created_at))} primio sajt {settings.SITE_DOMAIN}. {noticed}:\n\n"
            f"{describe_findings(first)}"
        )

    parts = [
        f"Predstavku podnosim na osnovu više anonimnih prijava koje je primio sajt {settings.SITE_DOMAIN} "
        f"(ukupno {len(reports)}). U njima je navedeno sledeće:"
    ]
    for number, report in enumerate(reports, 1):
        title = f"{number}. {report.reference}, primljena {format_date(timezone.localtime(report.created_at))}"
        if report.noticed_on:
            title += f" Primećeno {format_date(report.noticed_on)}"
        if describe_building(report) != describe_building(first):
            title += f"\nObjekat je u njoj naveden kao: {describe_building(report)}"
        parts += [title, describe_findings(report)]
    return "\n\n".join(parts)


def petition_text(reports, reply_to, user):
    return LETTER.format(
        building=describe_building(reports[0]),
        findings=describe_reports(reports),
        reply_to=reply_to or "[adresa ili imejl za odgovor]",
        today=format_date(timezone.localdate()),
        sender=(user and user.get_full_name()) or "[ime i prezime ili naziv podnosioca]",
    )


def make_case(report):
    """A case that is not published. A person can write about it later."""
    start = slug = slugify(simplify(report.building_name))[:60].strip("-") or "slucaj"
    number = 1
    while Case.objects.filter(slug=slug).exists():
        number += 1
        slug = f"{start}-{number}"
    return Case.objects.create(
        title=report.building_name[:120],
        slug=slug,
        place=f"{report.building_name[:80]}, {report.municipality.split(': ')[0]}",
        municipality=report.municipality,
    )


def give_case(reports, case=None):
    """Every petition belongs to a case, through its reports. Without a chosen one, finds it or makes a new one."""
    without = [report for report in reports if not report.case]
    if not without:
        return
    case = case or last(report.case for report in reports if report.case)
    if not case:
        # One building has one case, also when a new report about it comes later.
        same_building = {
            other.case
            for other, reasons in similar_reports(reports).items()
            if other.case and {"sličan naziv", "slična adresa"} <= set(reasons)
        }
        # Or a case about it that has no reports yet. When more than one fits, a person chooses in the draft.
        if not same_building:
            same_building = set(similar_cases(reports[0]))
        case = same_building.pop() if len(same_building) == 1 else make_case(reports[0])
    for report in without:
        report.case = case
    Report.objects.filter(pk__in=[report.pk for report in without]).update(case=case)


# Stations, railways and bridges on state roads are often for the republic inspection (Zakon o planiranju i izgradnji,
# član 133), but not always. When it is not clear, the petition goes to both, and they pass it on.
FOR_BOTH = {BuildingType.TRANSPORT, BuildingType.BRIDGE}


def first_inspections(reports):
    """The inspections that a new draft goes to: the most likely one, or both when the type of building leaves it open."""
    municipal, republic = (inspection.key for inspection in inspections_for(reports[0].municipality)[:2])
    if any(report.building_type in FOR_BOTH for report in reports):
        return [municipal, republic]
    return [municipal]


def make_petition(reports, user=None, automatic=False, case=None):
    """Saves a draft for the most likely inspections, with all photos. The reports must be for the same inspection."""
    give_case(reports, case)
    petition = Petition.objects.create(
        municipality=reports[0].municipality,
        inspections=first_inspections(reports),
        reply_to=parseaddr(settings.PETITION_SENDER)[1],
        automatic=automatic,
    )
    petition.reports.set(reports)
    petition.photos.set(ReportPhoto.objects.filter(report__in=reports))
    write_petition(petition, user)
    return petition


def write_petition(petition, user):
    """Writes the text again from the reports. The oldest one names the building."""
    reports = list(petition.reports.order_by("created_at"))
    give_case(reports)
    petition.building = reports[0].building_name
    # The number finds the petition when the inspection answers, see find_petition() in mail.py.
    petition.subject = f"{petition_subject(reports[0])} (predstavka {petition.pk})"
    petition.text = petition_text(reports, petition.reply_to, user)
    petition.save()


def chosen_inspections(petition):
    return [
        inspection for inspection in inspections_for(petition.municipality) if inspection.key in petition.inspections
    ]


def whole_letter(petition):
    """The text with the parts that depend on the chosen inspections and photos."""
    recipients = "\n".join(inspection.name for inspection in chosen_inspections(petition))
    return f"{recipients}\n\n{petition.text}{describe_photos(petition)}"


def describe_photos(petition):
    """The list of attached photos, with the day on which each was taken, if the photo says it."""
    photos = list(petition.photos.select_related("report").order_by("pk"))
    if not photos:
        return ""
    lines = [
        f"- {photo.download_name}"
        + (f", snimljena {format_date(photo.taken_on)} (prema podacima iz fotografije)" if photo.taken_on else "")
        for photo in photos
    ]
    return f"\n\nPrilozi: fotografije ({len(photos)})\n" + "\n".join(lines)


def can_send():
    return settings.DEBUG or bool(settings.RESEND_API_KEY)


def send_petition(petition, user):
    """Sends the petition to the chosen inspections and records it. Raises an error if it is not accepted."""
    petition.text = whole_letter(petition)
    petition.sent_to = [inspection.email for inspection in chosen_inspections(petition)]
    petition.sent_at = timezone.now()
    petition.sent_by = user
    # If the answer gets lost and somebody tries again, Resend does not send a petition with the same key twice.
    key = f"petition-{petition.pk}-{petition.created_at:%Y%m%d%H%M%S}"
    make_email(petition, petition.sent_to, headers={"Resend-Idempotency-Key": key}).send()
    petition.save()
    # The first message of its conversation, see Message.letter_of.
    Message.objects.update_or_create(
        letter_of=petition,
        defaults={
            "incoming": False,
            "address": petition.sent_to[0],
            "subject": petition.subject,
            "text": petition.text,
            "sent_at": petition.sent_at,
            "sent_by": user,
        },
    )
    petition.reports.update(status=Report.Status.FORWARDED)


def send_trial(petition):
    """Sends the same email only to the address for replies."""
    email = make_email(petition, [petition.reply_to])
    email.subject = f"PROBA: {email.subject}"
    email.body = whole_letter(petition)
    email.send(using="trial")


def make_email(petition, recipients, headers=None):
    email = EmailMessage(
        subject=petition.subject,
        body=petition.text,
        from_email=settings.PETITION_SENDER,
        to=recipients,
        reply_to=[petition.reply_to],
        headers=headers,
    )
    for photo in petition.photos.all():
        with photo.image.open("rb") as image:
            email.attach(photo.download_name, image.read(), "image/jpeg")
    return email
