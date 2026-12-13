import tempfile
from io import BytesIO, StringIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import ExifTags, Image

from .models import Case


def make_photo(name="marko-markovic.jpg", color="red"):
    exif = Image.Exif()
    exif[ExifTags.Base.Make] = "Telefon"
    buffer = BytesIO()
    Image.new("RGB", (40, 30), color).save(buffer, format="JPEG", exif=exif)
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/jpeg")


class CaseTests(TestCase):
    def setUp(self):
        media = tempfile.TemporaryDirectory()
        self.addCleanup(media.cleanup)
        self.media = Path(media.name)
        settings = override_settings(MEDIA_ROOT=media.name)
        settings.enable()
        self.addCleanup(settings.disable)

        self.url = reverse("case-list")
        self.case = Case.objects.create(
            title="Stanica",
            slug="stanica",
            place="Beograd",
            municipality="Beograd: Palilula",
            summary="Pukotina.",
            text="Uvod.\r\n\r\n## Šta se zna\r\nPrvi pasus.\r\n\r\nDrugi pasus.\r\n\r\n## Šta se ne zna\r\n\r\nTreći pasus.",
            demands="Objavite nalaz.\n\n  Odredite rok. \n",
            is_published=True,
        )

    def login(self):
        self.client.force_login(get_user_model().objects.create_superuser("admin", password="test"))

    def form(self, **changes):
        management = {
            f"{prefix}-{name}": 0 for prefix in ("events", "sources") for name in ("TOTAL_FORMS", "INITIAL_FORMS")
        }
        fields = (
            *("title", "slug", "place", "municipality", "summary", "text", "demands"),
            *("image_alt", "image_caption", "image_source"),
        )
        return {**management, **{name: getattr(self.case, name) for name in fields}, "is_published": "on", **changes}

    def save(self, **changes):
        url = reverse("admin:cases_case_change", args=[self.case.pk])
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(url, self.form(**changes))
        self.case.refresh_from_db()
        return response

    def test_lists_published_cases_with_their_text(self):
        Case.objects.create(title="Nacrt", slug="nacrt", place="Niš", summary="Nacrt.")
        self.case.events.create(date="2026-12-10", text="Drugo.")
        self.case.events.create(date="2025-07-01", precision="month", text="Prvo.")
        self.case.sources.create(publisher="Stariji", title="A", url="https://example.org/a", published_on="2025-07-01")
        self.case.sources.create(publisher="Bez datuma", title="B", url="https://example.org/b")
        self.case.sources.create(publisher="Noviji", title="C", url="https://example.org/c", published_on="2026-12-11")

        cases = self.client.get(self.url).json()

        self.assertEqual([case["slug"] for case in cases], ["stanica"])
        case = cases[0]
        self.assertEqual(
            case["sections"],
            [
                {"title": "", "paragraphs": ["Uvod."]},
                {"title": "Šta se zna", "paragraphs": ["Prvi pasus.", "Drugi pasus."]},
                {"title": "Šta se ne zna", "paragraphs": ["Treći pasus."]},
            ],
        )
        self.assertEqual(case["demands"], ["Objavite nalaz.", "Odredite rok."])
        self.assertEqual([event["text"] for event in case["events"]], ["Prvo.", "Drugo."])
        self.assertEqual([source["publisher"] for source in case["sources"]], ["Noviji", "Stariji", "Bez datuma"])
        self.assertIsNone(case["image"])

    def test_image_is_public_without_metadata_and_replaced_files_are_deleted(self):
        self.login()
        self.assertRedirects(self.save(image=make_photo(), image_alt="Pukotina"), reverse("admin:cases_case_changelist"))
        first = self.media / self.case.image.name
        self.assertTrue(first.exists())
        self.assertNotIn("marko", self.case.image.name)

        self.save(image=make_photo(color="blue"), image_alt="Pukotina")
        self.assertFalse(first.exists())

        self.client.logout()
        src = self.client.get(self.url).json()[0]["image"]["src"]
        response = self.client.get(src)
        self.assertEqual(response.status_code, 200)
        self.assertIn("public", response["Cache-Control"])
        with Image.open(BytesIO(b"".join(response.streaming_content))) as image:
            self.assertFalse(image.getexif())

        with self.captureOnCommitCallbacks(execute=True):
            self.case.delete()
        self.assertEqual(list((self.media / "cases").iterdir()), [])

    def test_only_staff_see_the_image_of_an_unpublished_case(self):
        self.login()
        self.save(image=make_photo(), image_alt="Pukotina", is_published="")
        src = self.case.image.url
        response = self.client.get(src)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("public", response["Cache-Control"])
        self.assertTrue(b"".join(response.streaming_content))

        self.client.logout()
        self.assertEqual(self.client.get(src).status_code, 404)
        self.assertEqual(self.client.get(self.url).json(), [])

    def test_admin_checks_the_image(self):
        self.login()
        buffer = BytesIO()
        Image.new("RGB", (40, 30)).save(buffer, format="GIF")
        response = self.save(image=SimpleUploadedFile("a.gif", buffer.getvalue()), image_alt="Pukotina")
        self.assertContains(response, "JPEG, PNG ili WebP.")
        self.assertContains(self.save(image=make_photo()), "Opišite šta se vidi na fotografiji.")
        self.assertFalse(self.case.image)

    def test_adds_the_first_cases_but_never_changes_existing_ones(self):
        Case.objects.create(title="Izmenjen naslov", slug="prokop", place="Beograd", summary="Izmenjeno.")
        for _ in range(2):
            call_command("add_first_cases", stdout=StringIO())

        self.assertEqual(Case.objects.count(), 4)
        self.assertEqual(Case.objects.get(slug="prokop").title, "Izmenjen naslov")
        case = Case.objects.get(slug="gak-visegradska")
        self.assertTrue(case.image and case.events.exists() and case.sources.exists())
        self.assertTrue(case.is_published)
        self.assertEqual(case.municipality, "Beograd: Savski venac")

    def test_admin_finds_cases_by_municipality(self):
        self.login()
        Case.objects.create(title="Škola", slug="skola", place="Niš", municipality="Niš", summary="Vlaga.")
        for written, slugs in {"nis": ["skola"], "beograd": ["stanica"], "Čačak": []}.items():
            with self.subTest(written=written):
                response = self.client.get(reverse("admin:cases_case_changelist"), {"municipality": written})
                self.assertEqual([case.slug for case in response.context["cl"].result_list], slugs)

    def test_case_needs_a_summary_only_to_be_published(self):
        self.login()
        self.assertContains(self.save(summary=""), "Napišite sažetak")
        self.assertEqual(self.case.summary, "Pukotina.")
        form = self.form(summary="")
        del form["is_published"]
        self.client.post(reverse("admin:cases_case_change", args=[self.case.pk]), form)
        self.case.refresh_from_db()
        self.assertEqual((self.case.summary, self.case.is_published), ("", False))

    def test_admin_needs_the_municipality(self):
        self.login()
        self.save(municipality="", title="Izmena")
        self.assertEqual(self.case.title, "Stanica")

    def test_admin_pages(self):
        self.login()
        for name, args in (("add", []), ("changelist", []), ("change", [self.case.pk])):
            self.assertEqual(self.client.get(reverse(f"admin:cases_case_{name}", args=args)).status_code, 200)
