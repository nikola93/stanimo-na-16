import uuid
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.db.models.functions import Concat
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.functional import cached_property

from .municipalities import MUNICIPALITIES
from .quotes import quote, split_quote

# The job in the cloud usually needs a few minutes.
ANSWER_WAIT = timedelta(minutes=15)
# An office must answer a request for information of public importance within 15 days. It can extend this to
# 40 days if it says so within the 15 (Zakon o slobodnom pristupu informacijama od javnog značaja, član 16).
INFORMATION_DEADLINE = timedelta(days=15)


def municipality_choices():
    return [(name, name) for name in MUNICIPALITIES]


def last(objects):
    """The newest of them, or None."""
    return max(objects, key=lambda item: item.pk, default=None)


def photo_path(instance, filename):
    # The original file name can identify the sender, so it is never kept.
    return f"reports/{uuid.uuid4().hex}.jpg"


def attachment_path(instance, filename):
    # The name from the email is kept only in the database. A file must never get an extension that a stranger chose.
    return f"mail/{uuid.uuid4().hex}"


class BuildingType(models.TextChoices):
    SCHOOL = "school", "Škola, vrtić ili fakultet"
    HEALTH = "health", "Bolnica ili dom zdravlja"
    TRANSPORT = "transport", "Stanica ili stajalište"
    CULTURE_SPORT = "culture_sport", "Objekat kulture ili sporta"
    ADMINISTRATION = "administration", "Opština, sud, pošta ili druga ustanova"
    BRIDGE = "bridge", "Most, nadvožnjak ili podzemni prolaz"
    OTHER = "other", "Drugi javni objekat"


class Issue(models.TextChoices):
    CRACKS = "cracks", "Pukotine u zidovima, stubovima ili plafonu"
    FALLING = "falling", "Plafon, malter ili fasada se kruni ili otpada"
    LEAK = "leak", "Krov prokišnjava, nešto curi ili ima vlage"
    SAGGING = "sagging", "Nešto je nagnuto, ulegnuto ili se pomera"
    CANOPY = "canopy", "Nestabilna nadstrešnica, terasa ili krov"
    STAIRS = "stairs", "Oštećeno stepenište, ograda ili pod"
    ELECTRICAL = "electrical", "Ogoljene žice ili oštećene instalacije"
    EXITS = "exits", "Zaključani ili zakrčeni izlazi"
    OTHER = "other", "Nešto drugo"


class Report(models.Model):
    """An anonymous report. Nothing about the sender is stored, by design."""

    class Status(models.TextChoices):
        NEW = "new", "Nova"
        REVIEWING = "reviewing", "U proveri"
        FORWARDED = "forwarded", "Prosleđena inspekciji"
        REJECTED = "rejected", "Odbačena"

    # PRIJAVA-1, PRIJAVA-2... It is not a secret, so it must never be enough to see a report.
    reference = models.GeneratedField(
        verbose_name="broj prijave",
        expression=Concat(models.Value("PRIJAVA-"), "id", output_field=models.CharField()),
        output_field=models.CharField(max_length=30),
        db_persist=True,
        unique=True,
    )
    status = models.CharField("status", max_length=20, choices=Status, default=Status.NEW)
    created_at = models.DateTimeField("primljena", auto_now_add=True)
    # When somebody first opened it in the admin. Until then it counts as new in the menu.
    opened_at = models.DateTimeField("otvorena", null=True, editable=False)
    # One building can have many reports and one public article about it.
    case = models.ForeignKey(
        "cases.Case",
        verbose_name="slučaj",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reports",
        help_text="Ako ga nema, napraviće se uz predstavku. Vidi se samo u administraciji.",
    )
    # A report has only one petition. Everything after it is sent goes through its messages.
    petition = models.ForeignKey(
        "Petition",
        verbose_name="predstavka",
        null=True,
        on_delete=models.SET_NULL,
        related_name="reports",
        editable=False,
    )
    internal_note = models.TextField(
        "interna beleška",
        blank=True,
        help_text="Vidi je samo administracija. Na primer: kome je prijava prosleđena, kada i šta je odgovoreno.",
    )

    building_type = models.CharField("vrsta objekta", max_length=20, choices=BuildingType)
    building_name = models.CharField("naziv objekta", max_length=200)
    municipality = models.CharField("opština ili grad", max_length=60, choices=municipality_choices)
    address = models.CharField("adresa", max_length=300)
    # Five decimals are about a meter. The limits are a box around Serbia, the same as in LocationMap.vue.
    latitude = models.DecimalField(
        "geografska širina",
        max_digits=7,
        decimal_places=5,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("41.8")), MaxValueValidator(Decimal("46.2"))],
    )
    longitude = models.DecimalField(
        "geografska dužina",
        max_digits=7,
        decimal_places=5,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("18.8")), MaxValueValidator(Decimal("23.1"))],
    )

    issues = ArrayField(models.CharField(max_length=20, choices=Issue), verbose_name="šta je primećeno")
    location_in_building = models.CharField("mesto u objektu", max_length=200, blank=True)
    description = models.TextField("opis", max_length=5000)
    noticed_on = models.DateField("datum kada je primećeno", null=True, blank=True)
    previous_reports = models.TextField("ranije prijave i odgovori", max_length=2000, blank=True)

    class Meta:
        verbose_name = "prijava"
        verbose_name_plural = "prijave"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.reference}: {self.building_name}"

    @property
    def map_url(self):
        """The place in Google Maps, or nothing if it is not marked."""
        if self.latitude is None:
            return ""
        return f"https://www.google.com/maps/search/?api=1&query={self.latitude},{self.longitude}"


class ReportPhoto(models.Model):
    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField("fotografija", upload_to=photo_path)
    # From the metadata of the photo, before they are removed. See taken_on() in images.py.
    taken_on = models.DateField("snimljena", null=True, blank=True, editable=False)

    class Meta:
        verbose_name = "fotografija"
        verbose_name_plural = "fotografije"

    def __str__(self):
        return f"Fotografija {self.pk}"

    @property
    def download_name(self):
        return f"{self.report.reference}-{self.pk}.jpg"


class Petition(models.Model):
    """A petition to the inspections about one building, from one or more reports.

    Once it is sent, it is a record of what was sent, so it also stays when its reports are deleted.
    """

    building = models.CharField("objekat", max_length=200)
    municipality = models.CharField("opština ili grad", max_length=60)
    # Keys from inspections_for().
    inspections = ArrayField(models.CharField(max_length=20), verbose_name="kome se šalje", blank=True, default=list)
    subject = models.CharField("naslov", max_length=700)
    text = models.TextField("tekst")
    photos = models.ManyToManyField(ReportPhoto, verbose_name="fotografije", blank=True)
    reply_to = models.EmailField("adresa za odgovor", blank=True)
    checked = models.TextField(
        "provera",
        blank=True,
        help_text="Ko je i kako proverio da prijave i fotografije zaista prikazuju ovaj objekat. Ne šalje se inspekciji.",
    )
    created_at = models.DateTimeField("napravljena", auto_now_add=True)
    # Made by the daily job, see assistant.py, and not yet saved by a person.
    automatic = models.BooleanField("automatski nacrt", default=False, editable=False)
    # The page of a published case shows the text without personal data, see cases/correspondence.py.
    # A person can hide it if something was not removed.
    hide_text = models.BooleanField("tekst sakriven", default=False, editable=False)

    sent_at = models.DateTimeField("poslata", null=True, blank=True, editable=False)
    sent_to = ArrayField(models.EmailField(), verbose_name="poslata na", default=list, editable=False)
    sent_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="poslao nalog",
        null=True,
        on_delete=models.SET_NULL,
        related_name="+",
        editable=False,
    )

    class Meta:
        verbose_name = "predstavka"
        verbose_name_plural = "predstavke"
        ordering = ["-created_at"]

    def __str__(self):
        return self.building

    @property
    def state(self):
        if self.sent_at:
            return f"Poslata {date_format(timezone.localtime(self.sent_at), 'j.n.Y.')}"
        return "Automatski nacrt" if self.automatic else "Nacrt"


class Message(models.Model):
    """An email received on the address of the site, or one that we write about a petition, see mail.py."""

    petition = models.ForeignKey(
        Petition,
        verbose_name="predstavka",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="messages",
    )
    incoming = models.BooleanField("primljena", editable=False)
    answers = models.ForeignKey(
        "self", verbose_name="odgovor na", null=True, on_delete=models.SET_NULL, related_name="drafts", editable=False
    )
    # Only for a request without a petition, see is_request. A city, not a part of Belgrade.
    municipality = models.CharField("opština ili grad", max_length=60, blank=True)
    # A message that we sent without a petition, such as a request for information, and that this one is about:
    # a reply to it, or our answer to such a reply. See is_request.
    request = models.ForeignKey(
        "self",
        verbose_name="zahtev",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="replies",
        help_text="Naša poruka bez predstavke, na primer zahtev za informacije, na koju se ova poruka odnosi.",
    )
    # The petition itself, as the first message of its conversation: the list of messages shows a sent petition
    # also before anyone answers. It is not one of petition.messages, which are the emails about the petition.
    letter_of = models.OneToOneField(
        Petition, null=True, on_delete=models.CASCADE, related_name="letter", editable=False
    )
    # The other side: who sent it, or who it is sent to.
    address = models.EmailField("adresa", editable=False)
    name = models.CharField("ime", max_length=200, blank=True, editable=False)
    subject = models.CharField("naslov", max_length=700)
    text = models.TextField("tekst")
    message_id = models.CharField(max_length=995, blank=True, editable=False)
    created_at = models.DateTimeField("stigla ili napravljena", auto_now_add=True)
    # A received email that only confirms that the petition arrived. It does not count as the answer on the site.
    is_receipt = models.BooleanField(
        "samo potvrda prijema",
        default=False,
        help_text="Na primer automatski odgovor ili broj predmeta. Na sajtu se ne računa kao odgovor inspekcije.",
    )
    # Anyone can write any address in From. Only an email that the domain of that address signed (DKIM) is shown
    # on the site by itself, see signed_by_sender() in mail.py. A person can confirm the others.
    sender_checked = models.BooleanField(
        "pošiljalac je proveren",
        default=False,
        help_text="Označite kada ste sigurni da je imejl zaista poslala ova adresa, na primer kada ste proverili "
        "broj predmeta. Tek tada se vidi na sajtu.",
    )
    # See hide_text in Petition.
    hide_text = models.BooleanField("tekst sakriven", default=False, editable=False)
    # The same as in Report, for received emails.
    opened_at = models.DateTimeField("otvorena", null=True, editable=False)
    # When a person asked the assistant to write an answer to this email.
    answer_requested_at = models.DateTimeField(null=True, editable=False)
    # The same as in Petition.
    automatic = models.BooleanField("automatski nacrt", default=False, editable=False)
    sent_at = models.DateTimeField("poslata", null=True, editable=False)
    sent_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="poslao nalog",
        null=True,
        on_delete=models.SET_NULL,
        related_name="+",
        editable=False,
    )

    class Meta:
        verbose_name = "poruka"
        verbose_name_plural = "poruke"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["message_id"], condition=~models.Q(message_id=""), name="message_received_once"
            )
        ]

    def __str__(self):
        return self.subject or "(bez naslova)"

    @property
    def state(self):
        if self.incoming:
            return "Primljena"
        if self.sent_at:
            return "Poslata"
        return "Automatski nacrt" if self.automatic else "Nacrt"

    def draft_answer(self):
        return self.drafts.filter(sent_at=None).first()

    @property
    def has_written_draft(self):
        """Not counting an empty draft, which somebody opened and left."""
        return any(answer.text and not answer.sent_at for answer in self.drafts.all())

    @property
    def can_be_answered_by_assistant(self):
        """Only an email about a petition or a request of ours. The others are from anybody, about anything."""
        return self.incoming and bool(self.petition_id or self.request_id)

    @property
    def is_answer_missing(self):
        """Whether a person asked the assistant for an answer, and there is still no draft, nor one sent since then."""
        requested = self.answer_requested_at
        return bool(requested) and not any(
            answer.sent_at >= requested if answer.sent_at else answer.text for answer in self.drafts.all()
        )

    @property
    def is_answer_awaited(self):
        """Whether the assistant is still writing. After a while a person can ask again."""
        return self.is_answer_missing and timezone.now() - self.answer_requested_at < ANSWER_WAIT

    @cached_property
    def parts(self):
        """The text of the email itself, and the earlier emails that it repeats, which the admin folds."""
        return split_quote(self.text) if self.incoming else (self.text, "")

    @property
    def quotation(self):
        """The email that this one answers, with all that it repeats. It is sent under our text, which is without it."""
        answered = self.answers
        if not answered or not answered.text:
            return ""
        sender = f"{answered.name} <{answered.address}>" if answered.name else answered.address
        return quote(answered.text, sender, timezone.localtime(answered.created_at))

    @property
    def is_request(self):
        """A message of ours that starts a conversation without a petition, such as a request for information."""
        with_others = self.petition_id or self.letter_of_id or self.answers_id or self.request_id
        return not self.incoming and not with_others

    @property
    def about(self):
        """The petition of the conversation: this is an email about it, or the petition itself, see letter_of."""
        return self.petition or self.letter_of

    @property
    def request_state(self):
        """Whether a sent request was answered in time, or None for other messages."""
        if not self.is_request or not self.sent_at:
            return None
        deadline = timezone.localdate(self.sent_at) + INFORMATION_DEADLINE
        answers = [reply for reply in self.replies.all() if reply.incoming and not reply.is_receipt]
        if answers:
            first = min(answers, key=lambda reply: reply.created_at)
            return f"Odgovoreno {date_format(timezone.localtime(first.created_at), 'j.n.Y.')}"
        if timezone.localdate() > deadline:
            return f"Rok istekao {date_format(deadline, 'j.n.Y.')}, bez odgovora"
        return f"Čeka odgovor do {date_format(deadline, 'j.n.Y.')}"

    @property
    def is_public(self):
        """A received email that the page of the case shows: from an address that the petition went to, and checked."""
        return self.incoming and self.sender_checked and self.is_from_recipient

    @property
    def is_from_recipient(self):
        """Whether it comes from a domain that the petition was sent to. Anyone can write, so a person must know."""
        domains = {address.rpartition("@")[2].lower() for address in self.petition.sent_to} if self.petition else set()
        return self.address.rpartition("@")[2].lower() in domains


class Notice(models.Model):
    """Something on the server that a person should know about, such as a failed backup or an error. See notices.py."""

    class Level(models.TextChoices):
        INFO = "info", "Obaveštenje"
        ERROR = "error", "Greška"

    level = models.CharField("vrsta", max_length=10, choices=Level, default=Level.ERROR)
    source = models.CharField("odakle", max_length=100)
    text = models.TextField("šta se desilo")
    # The same error again, before anybody opened it, only counts up.
    count = models.PositiveIntegerField("puta", default=1)
    created_at = models.DateTimeField("prvi put", auto_now_add=True)
    last_at = models.DateTimeField("poslednji put", default=timezone.now)
    # The same as in Report. Only errors are new: the menu shows how many nobody has seen.
    opened_at = models.DateTimeField("otvoreno", null=True, editable=False)

    class Meta:
        verbose_name = "obaveštenje"
        verbose_name_plural = "obaveštenja"
        ordering = ["-last_at"]

    def __str__(self):
        return f"{self.source}: {self.text[:60]}"


class MessageAttachment(models.Model):
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="attachments")
    name = models.CharField("naziv", max_length=200)
    file = models.FileField("fajl", upload_to=attachment_path)

    class Meta:
        verbose_name = "prilog"
        verbose_name_plural = "prilozi"

    def __str__(self):
        return self.name


@receiver(post_delete, sender=MessageAttachment)
def delete_attachment_file(instance, **kwargs):
    transaction.on_commit(lambda: instance.file.delete(save=False))


@receiver(post_delete, sender=ReportPhoto)
def delete_photo_file(instance, **kwargs):
    """Django keeps the file when a row is deleted, but a deleted report must not leave photos behind."""
    transaction.on_commit(lambda: instance.image.delete(save=False))
