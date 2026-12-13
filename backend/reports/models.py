import secrets
import uuid
from decimal import Decimal

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils import timezone
from django.utils.formats import date_format

from .municipalities import MUNICIPALITIES

# Without 0/O and 1/I/L, so a reference can be read out or copied by hand.
REFERENCE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"


def generate_reference():
    return "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(8))


def municipality_choices():
    return [(name, name) for name in MUNICIPALITIES]


def photo_path(instance, filename):
    # The original file name can identify the sender, so it is never kept.
    return f"reports/{uuid.uuid4().hex}.jpg"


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

    reference = models.CharField("broj prijave", max_length=8, unique=True, default=generate_reference, editable=False)
    status = models.CharField("status", max_length=20, choices=Status, default=Status.NEW)
    created_at = models.DateTimeField("primljena", auto_now_add=True)
    # One building can have many reports and one public article about it.
    case = models.ForeignKey(
        "cases.Case",
        verbose_name="slučaj",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reports",
        help_text="Ako o ovom objektu postoji slučaj, izaberite ga. Vidi se samo u administraciji.",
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

    def draft_petition(self):
        return self.petitions.filter(sent_at=None).first()


class ReportPhoto(models.Model):
    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField("fotografija", upload_to=photo_path)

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

    reports = models.ManyToManyField(Report, verbose_name="prijave", related_name="petitions")
    building = models.CharField("objekat", max_length=200)
    municipality = models.CharField("opština ili grad", max_length=60)
    # Keys from inspections_for().
    inspections = ArrayField(models.CharField(max_length=20), verbose_name="kome se šalje", blank=True, default=list)
    subject = models.CharField("naslov", max_length=700)
    text = models.TextField("tekst")
    photos = models.ManyToManyField(ReportPhoto, verbose_name="fotografije", blank=True)
    reply_to = models.EmailField("adresa za odgovor", blank=True)
    created_at = models.DateTimeField("napravljena", auto_now_add=True)
    # Made by the daily job, see assistant.py, and not yet saved by a person.
    automatic = models.BooleanField("automatski nacrt", default=False, editable=False)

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


@receiver(post_delete, sender=ReportPhoto)
def delete_photo_file(instance, **kwargs):
    """Django keeps the file when a row is deleted, but a deleted report must not leave photos behind."""
    transaction.on_commit(lambda: instance.image.delete(save=False))
