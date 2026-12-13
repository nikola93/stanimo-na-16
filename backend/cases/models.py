import uuid

from django.core.files.storage import FileSystemStorage
from django.db import models, transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from reports.images import anonymize_photo
from reports.models import municipality_choices


def image_path(instance, filename):
    return f"cases/{uuid.uuid4().hex}.jpg"


def image_storage():
    # Unlike the photos in reports, these are public: see case_image in views.py.
    return FileSystemStorage(base_url="/api/")


class Case(models.Model):
    """A public article about one building."""

    title = models.CharField("naslov", max_length=120)
    slug = models.SlugField(
        "adresa stranice",
        max_length=80,
        unique=True,
        help_text="Poslednji deo adrese, na primer „prokop“. Ne menjajte ga kada se stranica podeli.",
    )
    place = models.CharField("objekat", max_length=150, help_text="Pun naziv objekta i mesto.")
    # Only for the search in the admin. The public page shows the place.
    municipality = models.CharField("opština ili grad", max_length=60, choices=municipality_choices)
    summary = models.TextField(
        "sažetak",
        max_length=300,
        blank=True,
        help_text="Jedna do tri rečenice, vide se i na kartici. Bez njega slučaj ne može da se objavi.",
    )
    is_published = models.BooleanField("objavljen", default=False, help_text="Dok nije označeno, slučaj se ne vidi na sajtu.")

    image = models.ImageField(
        "fotografija",
        upload_to=image_path,
        storage=image_storage,
        blank=True,
        help_text="Samo fotografija koju smemo da objavimo. JPEG, PNG ili WebP, najviše 10 MB.",
    )
    image_alt = models.CharField(
        "opis fotografije", max_length=200, blank=True, help_text="Šta se vidi, za ljude koji koriste čitač ekrana."
    )
    image_caption = models.CharField(
        "potpis fotografije", max_length=200, blank=True, help_text="Mesto, datum i autor, na primer „Foto: Ime Prezime“."
    )

    image_source = models.URLField(
        "link na original",
        max_length=500,
        blank=True,
        help_text="Za slobodne fotografije: stranica na kojoj se vide autor i licenca. Na nju vodi potpis.",
    )

    text = models.TextField(
        "tekst",
        blank=True,
        help_text="Podnaslov je red koji počinje sa „## “. Pasuse razdvojite praznim redom. Podebljano: **tekst**.",
    )
    demands = models.TextField("šta tražimo", blank=True, help_text="Svaki zahtev u svom redu.")
    updated_at = models.DateTimeField("poslednja izmena", auto_now=True)

    class Meta:
        verbose_name = "slučaj"
        verbose_name_plural = "slučajevi"
        ordering = ["-updated_at"]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        old_image = Case.objects.filter(pk=self.pk).values_list("image", flat=True).first()
        if self.image and not self.image._committed:
            self.image = anonymize_photo(self.image)
        super().save(*args, **kwargs)
        if old_image and old_image != self.image.name:
            transaction.on_commit(lambda: self.image.storage.delete(old_image))

    def sections(self):
        """The text as a list of titles with paragraphs. Text before the first title has an empty title."""
        sections = [{"title": "", "paragraphs": []}]
        for block in self.text.replace("\r\n", "\n").split("\n\n"):
            block = block.strip()
            if block.startswith("## "):
                title, _, block = block.removeprefix("## ").partition("\n")
                sections.append({"title": title.strip(), "paragraphs": []})
            if block.strip():
                sections[-1]["paragraphs"].append(block.strip())
        return [section for section in sections if section["title"] or section["paragraphs"]]


@receiver(post_delete, sender=Case)
def delete_image_file(instance, **kwargs):
    if instance.image:
        transaction.on_commit(lambda: instance.image.delete(save=False))


class CaseEvent(models.Model):
    class Precision(models.TextChoices):
        DAY = "day", "dan, mesec i godina"
        MONTH = "month", "samo mesec i godina"
        YEAR = "year", "samo godina"

    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name="events")
    date = models.DateField("datum")
    precision = models.CharField("prikaži", max_length=5, choices=Precision, default=Precision.DAY)
    text = models.TextField("šta se dogodilo", max_length=600)

    class Meta:
        verbose_name = "događaj"
        verbose_name_plural = "hronologija"
        ordering = ["date", "pk"]

    def __str__(self):
        return f"{self.date:%d.%m.%Y.}"


class CaseSource(models.Model):
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name="sources")
    publisher = models.CharField("medij ili ustanova", max_length=80)
    title = models.CharField("naslov", max_length=200)
    url = models.URLField("link", max_length=500)
    published_on = models.DateField("datum objave", null=True, blank=True)

    class Meta:
        verbose_name = "izvor"
        verbose_name_plural = "izvori"
        ordering = [models.F("published_on").desc(nulls_last=True), "pk"]

    def __str__(self):
        return f"{self.publisher}: {self.title}"
