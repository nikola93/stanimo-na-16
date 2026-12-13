import json
from datetime import timedelta
from io import BytesIO
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import ExifTags, Image

from .inspections import CONTACTS, EMAIL_NOTES, NO_EMAIL, inspections_for
from .models import Report, ReportPhoto
from .municipalities import MUNICIPALITIES
from .petition import describe_building
from .serializers import MAX_PHOTOS


def make_photo(name="marko-markovic.jpg", image_format="JPEG", size=(40, 30), **save_options):
    buffer = BytesIO()
    Image.new("RGB", size, "red").save(buffer, format=image_format, **save_options)
    return SimpleUploadedFile(name, buffer.getvalue())


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
)
class ReportApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.url = reverse("report-create")
        self.data = {
            "building_type": "school",
            "building_name": "Osnovna škola",
            "municipality": "Novi Sad",
            "address": "Glavna 1",
            "issues": ["cracks", "leak"],
            "description": "Pukotina iznad vrata učionice.",
        }

    def test_creates_report_and_returns_only_reference(self):
        response = self.client.post(self.url, self.data)

        self.assertEqual(response.status_code, 201, response.content)
        report = Report.objects.get()
        self.assertEqual(response.json(), {"reference": report.reference})
        self.assertEqual(report.issues, ["cracks", "leak"])
        self.assertEqual(report.status, Report.Status.NEW)

    def test_required_fields(self):
        response = self.client.post(self.url, {})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            set(response.json()),
            {"building_type", "building_name", "municipality", "address", "issues", "description"},
        )

    def test_rejects_unknown_choices_and_future_date(self):
        tomorrow = timezone.localdate() + timedelta(days=1)
        response = self.client.post(
            self.url,
            self.data | {"municipality": "Atlantida", "issues": ["ghosts"], "noticed_on": tomorrow.isoformat()},
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(set(response.json()), {"municipality", "issues", "noticed_on"})

    def test_map_location_is_optional_but_must_be_complete_and_in_serbia(self):
        cases = {
            "only one coordinate": {"latitude": "45.26470"},
            "outside Serbia": {"latitude": "48.20820", "longitude": "16.37380"},
            "not a number": {"latitude": "NaN", "longitude": "abc"},
        }
        for name, location in cases.items():
            with self.subTest(name):
                response = self.client.post(self.url, self.data | location)
                self.assertEqual(response.status_code, 400)
                self.assertLessEqual(set(response.json()), {"latitude", "longitude"})
        self.assertFalse(Report.objects.exists())

        response = self.client.post(self.url, self.data | {"latitude": "45.26470", "longitude": "19.82990"})
        self.assertEqual(response.status_code, 201, response.content)
        report = Report.objects.get()
        self.assertEqual((str(report.latitude), str(report.longitude)), ("45.26470", "19.82990"))

        self.client.force_login(get_user_model().objects.create_superuser("admin"))
        page = self.client.get(reverse("admin:reports_report_change", args=[report.pk]))
        self.assertContains(page, "mlat=45.26470&amp;mlon=19.82990")

    def test_sender_cannot_set_status_or_reference(self):
        self.client.post(self.url, self.data | {"status": "rejected", "reference": "HACKED00"})

        report = Report.objects.get()
        self.assertEqual(report.status, Report.Status.NEW)
        self.assertNotEqual(report.reference, "HACKED00")

    def test_photo_metadata_and_file_name_are_removed(self):
        exif = Image.Exif()
        exif[0x010F] = "SecretCamera"
        photo = make_photo(exif=exif, comment=b"SecretComment", xmp=b"<x>SecretXmp</x>")
        original = photo.read()
        for secret in (b"SecretCamera", b"SecretComment", b"SecretXmp"):
            self.assertIn(secret, original)
        photo.seek(0)

        response = self.client.post(self.url, self.data | {"photos": [photo]})

        self.assertEqual(response.status_code, 201, response.content)
        saved = ReportPhoto.objects.get()
        self.assertNotIn("marko", saved.image.name)
        with saved.image.open("rb") as file:
            content = file.read()
        self.assertNotIn(b"Secret", content)
        with Image.open(BytesIO(content)) as image:
            self.assertFalse(image.getexif())

    def test_large_rotated_photo_is_scaled_down_and_turned_upright(self):
        exif = Image.Exif()
        exif[ExifTags.Base.Orientation] = 6
        response = self.client.post(self.url, self.data | {"photos": [make_photo(size=(8000, 6000), exif=exif)]})

        self.assertEqual(response.status_code, 201, response.content)
        image = ReportPhoto.objects.get().image
        self.assertEqual((image.width, image.height), (1920, 2560))

    def test_accepts_png_and_webp(self):
        photos = [make_photo("a.png", "PNG"), make_photo("b.webp", "WEBP")]
        response = self.client.post(self.url, self.data | {"photos": photos})

        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(ReportPhoto.objects.count(), 2)

    def test_rejects_bad_photos(self):
        cases = {
            "not an image": lambda: [SimpleUploadedFile("a.jpg", b"not an image")],
            "unsupported format": lambda: [make_photo("a.gif", "GIF")],
            "too many": lambda: [make_photo() for _ in range(MAX_PHOTOS + 1)],
            "too many pixels": lambda: [make_photo("a.png", "PNG", size=(6000, 5000))],
        }
        for name, photos in cases.items():
            with self.subTest(name):
                response = self.client.post(self.url, self.data | {"photos": photos()})
                self.assertEqual(response.status_code, 400)
                self.assertEqual(set(response.json()), {"photos"})
        self.assertFalse(Report.objects.exists())

    def test_reports_cannot_be_listed(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_submissions_are_throttled(self):
        statuses = [self.client.post(self.url, self.data).status_code for _ in range(11)]

        self.assertEqual(statuses, [201] * 10 + [429])

    def test_options(self):
        options = self.client.get(reverse("report-options")).json()

        self.assertIn("Novi Sad", options["municipalities"])
        self.assertEqual(options["municipalities"], list(options["municipality_centers"]))
        self.assertIn({"value": "school", "label": "Škola, vrtić ili fakultet"}, options["building_types"])

    def test_photos_are_visible_only_to_staff(self):
        self.client.post(self.url, self.data | {"photos": [make_photo()]})
        photo_url = reverse("admin:reports_photo", args=[ReportPhoto.objects.get().pk])

        self.assertEqual(self.client.get(photo_url).status_code, 302)

        self.client.force_login(get_user_model().objects.create_superuser("admin"))
        response = self.client.get(photo_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/jpeg")
        self.assertTrue(b"".join(response.streaming_content).startswith(b"\xff\xd8"))

        page = self.client.get(reverse("admin:reports_report_change", args=[Report.objects.get().pk]))
        self.assertContains(page, photo_url)
        self.assertContains(page, "Pukotine u zidovima")

    def test_admin_list_filters_by_issue(self):
        self.client.post(self.url, self.data)
        self.client.post(self.url, self.data | {"building_name": "Dom zdravlja", "issues": ["exits"]})
        self.client.force_login(get_user_model().objects.create_superuser("admin"))

        page = self.client.get(reverse("admin:reports_report_changelist"), {"issue": "exits"})

        self.assertContains(page, "Dom zdravlja")
        self.assertNotContains(page, "Osnovna škola")

    def test_admin_can_process_but_not_rewrite_a_report(self):
        self.client.post(self.url, self.data)
        report = Report.objects.get()
        self.client.force_login(get_user_model().objects.create_superuser("admin"))

        response = self.client.post(
            reverse("admin:reports_report_change", args=[report.pk]),
            {
                "status": "forwarded",
                "internal_note": "Poslato opštini.",
                "description": "Izmenjen opis",
                "photos-TOTAL_FORMS": 0,
                "photos-INITIAL_FORMS": 0,
            },
        )

        self.assertEqual(response.status_code, 302)
        report.refresh_from_db()
        self.assertEqual(report.status, Report.Status.FORWARDED)
        self.assertEqual(report.internal_note, "Poslato opštini.")
        self.assertEqual(report.description, self.data["description"])

    def test_petition_is_made_from_the_report(self):
        self.client.post(
            self.url,
            self.data
            | {
                "noticed_on": "2026-12-01",
                "location_in_building": "Prvi sprat",
                "previous_reports": "Pisao sam direktoru.",
                "photos": [make_photo()],
            },
        )
        report = Report.objects.get()
        url = reverse("admin:reports_report_petition", args=[report.pk])
        self.assertEqual(self.client.get(url).status_code, 302)

        self.client.force_login(get_user_model().objects.create_superuser("admin"))
        self.assertContains(self.client.get(reverse("admin:reports_report_change", args=[report.pk])), url)
        page = self.client.get(url)

        text = page.context["text"]
        self.assertTrue(text.startswith("Građevinska inspekcija, Novi Sad\n\nPredmet:"))
        for expected in (
            "Osnovna škola, Glavna 1, Novi Sad",
            report.reference,
            "1.12.2026. primećeno je sledeće",
            "- Pukotine u zidovima",
            "Mesto u objektu: Prvi sprat",
            self.data["description"],
            "Prilozi: fotografije (1)",
            "[ime i prezime ili naziv podnosioca]",
        ):
            with self.subTest(expected):
                self.assertIn(expected, text)
        # Earlier reports can reveal the sender, so only the staff see them.
        self.assertNotIn("direktoru", text)
        self.assertContains(page, "Pisao sam direktoru.")
        self.assertContains(page, CONTACTS["municipal"]["Novi Sad"]["email"])

    def test_petition_to_more_inspections_signed_by_the_user(self):
        self.client.post(self.url, self.data)
        self.client.force_login(
            get_user_model().objects.create_superuser("admin", "ana@example.com", first_name="Ana", last_name="Anić")
        )

        page = self.client.get(
            reverse("admin:reports_report_petition", args=[Report.objects.get().pk]), {"to": ["municipal", "republic"]}
        )

        text = page.context["text"]
        self.assertTrue(
            text.startswith("Građevinska inspekcija, Novi Sad\nRepublička građevinska inspekcija\n\nPredmet:")
        )
        self.assertIn("na ana@example.com.", text)
        self.assertTrue(text.endswith("Ana Anić"))
        self.assertIn("U prijavi je navedeno sledeće", text)
        self.assertNotIn("Prilozi", text)
        self.assertEqual(
            page.context["emails"],
            f"{CONTACTS['municipal']['Novi Sad']['email']},{CONTACTS['republic']['email']}",
        )

    def test_petition_without_an_email_address(self):
        self.client.post(self.url, self.data | {"municipality": "Čačak"})
        self.client.force_login(get_user_model().objects.create_superuser("admin"))

        page = self.client.get(reverse("admin:reports_report_petition", args=[Report.objects.get().pk]))

        self.assertContains(page, NO_EMAIL)
        self.assertNotContains(page, "mailto:")

    def test_deleting_a_report_deletes_its_photo_files(self):
        self.client.post(self.url, self.data | {"photos": [make_photo()]})
        image = ReportPhoto.objects.get().image
        self.assertTrue(image.storage.exists(image.name))

        with self.captureOnCommitCallbacks(execute=True):
            Report.objects.get().delete()

        self.assertFalse(image.storage.exists(image.name))


class InspectionTests(SimpleTestCase):
    def test_every_municipality_has_an_inspection(self):
        for municipality in MUNICIPALITIES:
            with self.subTest(municipality):
                local = inspections_for(municipality)[0]
                self.assertTrue(local.page.startswith("http"))
                self.assertTrue(local.note)
        self.assertEqual(inspections_for("Beograd: Zemun")[0].name, "Građevinska inspekcija, Beograd")

    def test_every_address_says_whose_it_is(self):
        for name, contact in CONTACTS["municipal"].items():
            with self.subTest(name):
                self.assertEqual("email" in contact, contact.get("kind") in EMAIL_NOTES)

    def test_building_is_described_without_repeated_places(self):
        cases = {
            ("Novi Sad", "Glavna 1"): "Škola, Glavna 1, Novi Sad",
            ("Novi Sad", "Glavna 1, novi sad"): "Škola, Glavna 1, novi sad",
            ("Beograd: Zemun", "Glavna 1"): "Škola, Glavna 1, Zemun, Beograd",
            ("Ada", "Gradačka 1"): "Škola, Gradačka 1, Ada",
        }
        for (municipality, address), expected in cases.items():
            with self.subTest(municipality=municipality, address=address):
                report = Report(building_name="Škola", municipality=municipality, address=address)
                self.assertEqual(describe_building(report), expected)


def make_place(rank, latitude, longitude):
    box = [latitude - 0.001, latitude + 0.001, longitude - 0.001, longitude + 0.001]
    return {"place_rank": rank, "lat": str(latitude), "lon": str(longitude), "boundingbox": [f"{x:.3f}" for x in box]}


@patch("reports.geocoding.time.sleep")
@patch("reports.geocoding.urlopen")
class AddressSearchTests(TestCase):
    def setUp(self):
        cache.clear()

    def search(self, urlopen, places, address="Karađorđeva 5", municipality="Valjevo"):
        urlopen.return_value.__enter__.return_value = BytesIO(json.dumps(places).encode())
        response = self.client.post(reverse("address-search"), {"address": address, "municipality": municipality})
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()["area"]

    def test_prefers_the_street_in_town_over_one_in_a_village(self, urlopen, _sleep):
        village_house, town_street = make_place(30, 44.480, 19.720), make_place(26, 44.272, 19.885)

        area = self.search(urlopen, [village_house, town_street])

        self.assertEqual(area, {"center": [44.272, 19.885], "bounds": [[44.271, 19.884], [44.273, 19.886]]})
        query = parse_qs(urlsplit(urlopen.call_args.args[0].full_url).query)
        self.assertEqual(query["q"], ["Karađorđeva 5, Valjevo"])
        self.assertEqual(query["bounded"], ["1"])

    def test_prefers_a_settlement_over_a_building_in_it(self, urlopen, _sleep):
        building, town = make_place(30, 45.252, 19.862), make_place(18, 45.246, 19.879)

        area = self.search(urlopen, [building, town], "Petrovaradin", "Novi Sad")

        self.assertEqual(area["center"], [45.246, 19.879])

    def test_same_search_is_sent_only_once(self, urlopen, _sleep):
        self.assertIsNone(self.search(urlopen, []))
        self.assertIsNone(self.search(urlopen, []))

        self.assertEqual(urlopen.call_count, 1)

    def test_waits_for_its_turn_and_gives_up(self, urlopen, sleep):
        cache.set("geocoder-turn", True, timeout=60)

        self.assertIsNone(self.search(urlopen, [make_place(26, 44.272, 19.885)]))
        self.assertTrue(sleep.called)
        self.assertFalse(urlopen.called)

    def test_failed_search_is_not_an_error_and_keeps_the_address_out_of_logs(self, urlopen, _sleep):
        urlopen.side_effect = TimeoutError("Karađorđeva 5")

        with self.assertLogs("reports.geocoding", "WARNING") as logs:
            response = self.client.post(reverse("address-search"), {"address": "Karađorđeva 5"})

        self.assertEqual(response.json(), {"area": None})
        self.assertNotIn("Karađorđeva", "".join(logs.output))

    def test_rejects_empty_address_and_unknown_municipality(self, urlopen, _sleep):
        response = self.client.post(reverse("address-search"), {"address": " ", "municipality": "Atlantida"})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(set(response.json()), {"address", "municipality"})
        self.assertFalse(urlopen.called)
