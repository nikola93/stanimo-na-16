import json
import logging
import re
from datetime import date, timedelta
from decimal import Decimal
from email.message import EmailMessage
from io import BytesIO
from smtplib import SMTPDataError
from unittest.mock import patch
from urllib.error import URLError
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import SimpleTestCase, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django.utils.html import strip_tags
from PIL import ExifTags, Image

from cases.models import Case

from .inspections import CONTACTS, EMAIL_NOTES, NO_EMAIL, inspections_for
from .mail import make_answer
from .notices import NoticeHandler
from .models import Message, Notice, Petition, Report, ReportPhoto
from .municipalities import MUNICIPALITIES
from .petition import describe_building
from .serializers import MAX_PHOTOS
from .similar import similarities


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
        self.assertContains(page, "query=45.26470,19.82990")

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

    def test_keeps_only_the_day_on_which_the_photo_was_taken(self):
        exif = Image.Exif()
        exif.get_ifd(ExifTags.IFD.Exif)[ExifTags.Base.DateTimeOriginal] = "2026:11:12 14:35:01"
        cases = {"date": (exif, date(2026, 11, 12)), "no date": (None, None)}
        for name, (photo_exif, day) in cases.items():
            with self.subTest(name):
                ReportPhoto.objects.all().delete()
                photo = make_photo(exif=photo_exif) if photo_exif is not None else make_photo()
                response = self.client.post(self.url, self.data | {"photos": [photo]})

                self.assertEqual(response.status_code, 201, response.content)
                saved = ReportPhoto.objects.get()
                self.assertEqual(saved.taken_on, day)
                with saved.image.open("rb") as file, Image.open(file) as image:
                    self.assertFalse(image.getexif())

    def test_ignores_impossible_photo_dates(self):
        for value in ("1980:01:01 00:00:00", "2999:01:01 00:00:00", "0000:00:00 00:00:00", "garbage"):
            with self.subTest(value):
                ReportPhoto.objects.all().delete()
                exif = Image.Exif()
                exif.get_ifd(ExifTags.IFD.Exif)[ExifTags.Base.DateTimeOriginal] = value
                self.client.post(self.url, self.data | {"photos": [make_photo(exif=exif)]})
                self.assertIsNone(ReportPhoto.objects.get().taken_on)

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

    def test_reports_are_grouped_by_case(self):
        case = Case.objects.create(title="Stanica Prokop", slug="prokop", place="Beograd", summary="Pukotina.")
        # The sender cannot choose the case.
        self.client.post(self.url, self.data | {"case": case.pk})
        self.client.post(self.url, self.data | {"building_name": "Dom zdravlja"})
        report = Report.objects.get(building_name="Osnovna škola")
        self.assertIsNone(report.case)

        self.client.force_login(get_user_model().objects.create_superuser("admin"))
        page = self.client.get(reverse("admin:reports_report_change", args=[report.pk]))
        self.assertContains(page, "add_id_case")
        self.assertContains(page, '<div class="readonly">-</div>', html=True)
        self.assertNotContains(page, "None")
        self.assertNotContains(page, "delete_id_case")
        self.client.post(
            reverse("admin:reports_report_change", args=[report.pk]),
            {"status": "new", "case": case.pk, "photos-TOTAL_FORMS": 0, "photos-INITIAL_FORMS": 0},
        )
        report.refresh_from_db()
        self.assertEqual(report.case, case)

        url = reverse("admin:reports_report_changelist")
        page = self.client.get(url)
        case_url = reverse("admin:cases_case_change", args=[case.pk])
        self.assertContains(page, f'<a href="{case_url}">Stanica Prokop</a>', html=True)
        self.assertContains(page, "Bez slučaja (1)")
        page = self.client.get(url, {"case__id__exact": case.pk})
        self.assertContains(page, "Osnovna škola")
        self.assertNotContains(page, "Dom zdravlja")

        case.delete()
        report.refresh_from_db()
        self.assertIsNone(report.case)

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

    def make_petition(self, user_fields=None, **data):
        """Sends a report, signs in to the admin and opens a new petition from that report."""
        self.client.post(self.url, self.data | data)
        self.user = get_user_model().objects.create_superuser("admin", **(user_fields or {}))
        self.client.force_login(self.user)
        report = Report.objects.get()
        response = self.client.post(reverse("admin:reports_report_petition", args=[report.pk]))
        petition = Petition.objects.get()
        self.petition_url = reverse("admin:reports_petition_change", args=[petition.pk])
        self.assertRedirects(response, self.petition_url)
        return petition

    def petition_form(self, petition, **changes):
        return {
            "reports": [report.pk for report in petition.reports.all()],
            "case": petition.reports.first().case_id,
            "inspections": petition.inspections,
            "subject": petition.subject,
            "text": "Molimo za hitan nadzor.",
            "photos": [photo.pk for photo in petition.photos.all()],
            "checked": "Ana je uporedila fotografije sa slikama ulice.",
            "reply_to": "ana@example.com",
        } | changes

    def test_petition_is_made_from_the_report(self):
        petition = self.make_petition(
            noticed_on="2026-12-01",
            location_in_building="Prvi sprat",
            previous_reports="Pisao sam direktoru.",
            photos=[make_photo()],
        )
        report = petition.reports.get()

        for expected in (
            "Osnovna škola, Glavna 1, Novi Sad",
            report.reference,
            "1.12.2026. primećeno je sledeće",
            "- Pukotine u zidovima",
            "Mesto u objektu: Prvi sprat",
            self.data["description"],
            "[ime i prezime ili naziv podnosioca]",
            "primio sajt bezbednagradnja.org.",
        ):
            with self.subTest(expected):
                self.assertIn(expected, petition.text)
        # The project had another name before the site; the inspections only know the site.
        self.assertNotIn("Stanimo", petition.text)
        self.assertEqual(petition.inspections, ["municipal"])
        self.assertEqual(petition.photos.count(), 1)

        page = self.client.get(self.petition_url)
        # Earlier reports can reveal the sender, so only the staff see them.
        self.assertNotIn("direktoru", petition.text)
        self.assertContains(page, "Pisao sam direktoru.")
        self.assertContains(page, CONTACTS["municipal"]["Novi Sad"]["email"])

        # The same draft opens again, instead of a second one.
        self.assertContains(
            self.client.get(reverse("admin:reports_report_change", args=[report.pk])), self.petition_url
        )
        self.client.post(reverse("admin:reports_report_petition", args=[report.pk]))
        self.assertEqual(Petition.objects.count(), 1)

    def send_reports(self, *changes):
        """Sends a report for each dictionary of changes, the oldest first."""
        for change in changes:
            self.client.post(self.url, self.data | change)
        return list(Report.objects.order_by("created_at"))

    def test_one_petition_from_marked_reports(self):
        reports = self.send_reports(
            {"noticed_on": "2026-12-01", "photos": [make_photo()]},
            {"building_name": "OŠ Đura Jakšić", "description": "Otpada malter.", "photos": [make_photo()]},
            {"municipality": "Beograd: Zemun"},
        )
        self.client.force_login(get_user_model().objects.create_superuser("admin"))
        url = reverse("admin:reports_report_changelist")
        action = {"action": "make_one_petition", "_selected_action": [report.pk for report in reports]}

        # These are not for the same inspection.
        self.assertContains(self.client.post(url, action, follow=True), "nisu iz istog mesta")
        self.assertFalse(Petition.objects.exists())

        action["_selected_action"].pop()
        page = self.client.post(url, action, follow=True)
        self.client.post(url, action)
        petition = Petition.objects.get()
        self.assertEqual(set(petition.reports.all()), set(reports[:2]))
        self.assertEqual(petition.photos.count(), 2)
        for expected in (
            "(ukupno 2)",
            f"1. PRIJAVA-{reports[0].pk}, primljena",
            "Primećeno 1.12.2026.",
            f"2. PRIJAVA-{reports[1].pk}, primljena",
            "Objekat je u njoj naveden kao: OŠ Đura Jakšić, Glavna 1, Novi Sad",
            self.data["description"],
            "Otpada malter.",
        ):
            with self.subTest(expected):
                self.assertIn(expected, petition.text)
        for report in reports[:2]:
            self.assertContains(page, report.reference)
            report.refresh_from_db()
            self.assertEqual(report.petition, petition)

        # A report that has a petition does not get another one.
        [*_, later] = self.send_reports({"building_name": "Škola"})
        more = {"action": "make_one_petition", "_selected_action": [reports[1].pk, later.pk]}
        refused = self.client.post(url, more, follow=True)
        self.assertContains(refused, f"{reports[1].reference} (Predstavka {petition.pk})")
        self.assertEqual(Petition.objects.count(), 1)

        with override_settings(RESEND_API_KEY="test"):
            form = self.petition_form(petition, _send="")
            page = self.client.post(reverse("admin:reports_petition_change", args=[petition.pk]), form, follow=True)
        # Also not after the petition is sent.
        response = self.client.post(reverse("admin:reports_report_petition", args=[reports[0].pk]))
        self.assertRedirects(response, reverse("admin:reports_petition_change", args=[petition.pk]))
        self.assertEqual(Petition.objects.count(), 1)
        self.assertEqual(len(mail.outbox[0].attachments), 2)
        self.assertEqual(Report.objects.filter(status=Report.Status.FORWARDED).count(), 2)
        # The petition lists its reports, and stays when they are deleted.
        for report in reports[:2]:
            self.assertContains(page, reverse("admin:reports_report_change", args=[report.pk]))
        Report.objects.all().delete()
        petition.refresh_from_db()
        self.assertEqual(petition.text, mail.outbox[0].body)
        self.assertContains(self.client.get(reverse("admin:reports_petition_change", args=[petition.pk])), "Obrisane")
        self.assertContains(self.client.get(reverse("admin:reports_petition_changelist")), "Osnovna škola")

    def test_similar_report_can_be_added_to_a_petition(self):
        petition = self.make_petition(photos=[make_photo(), make_photo()])
        left_out, kept = petition.photos.order_by("pk")
        [first, second, other] = self.send_reports(
            {"building_name": "Skola", "photos": [make_photo()]}, {"building_name": "Dom zdravlja", "address": "Ada 5"}
        )
        page = self.client.get(self.petition_url)
        self.assertContains(page, second.reference)
        self.assertContains(page, "slična adresa")
        self.assertNotContains(page, other.reference)

        form = self.petition_form(petition, photos=[kept.pk], reports=[first.pk, second.pk])
        # Saving alone would leave a text that does not match the reports.
        self.assertContains(self.client.post(self.petition_url, form | {"_save": ""}), "Prvo napravite tekst ponovo")
        self.assertEqual(petition.reports.count(), 1)

        self.client.post(self.petition_url, form | {"_reports": ""})
        petition.refresh_from_db()
        self.assertEqual(petition.reports.count(), 2)
        self.assertIn(second.reference, petition.text)
        self.assertIn("na ana@example.com.", petition.text)
        self.assertEqual(set(petition.photos.all()), {kept, *second.photos.all()})

        photos = [photo.pk for photo in petition.photos.all()]
        self.client.post(self.petition_url, form | {"_reports": "", "reports": [second.pk], "photos": photos})
        petition.refresh_from_db()
        self.assertEqual(petition.reports.get(), second)
        self.assertEqual(set(petition.photos.all()), set(second.photos.all()))
        self.assertNotIn(first.reference, petition.text)

        # The first one is free again. When it gets its own petition, it cannot be added here.
        self.client.post(reverse("admin:reports_report_petition", args=[first.pk]))
        first.refresh_from_db()
        self.assertNotIn(first.petition, (None, petition))
        self.assertContains(self.client.get(self.petition_url), "Možda je isti objekat već u drugoj predstavci")
        self.client.post(self.petition_url, form | {"_reports": "", "reports": [first.pk, second.pk], "photos": []})
        self.assertEqual(petition.reports.get(), second)

    @override_settings(RESEND_API_KEY="test")
    def test_a_station_or_a_bridge_goes_to_both_inspections(self):
        petition = self.make_petition(building_type="transport", building_name="Železnička stanica")
        self.assertEqual(petition.inspections, ["municipal", "republic"])

    def test_too_large_photos_are_not_sent(self):
        petition = self.make_petition(photos=[make_photo()])

        with patch("reports.admin.MAX_PHOTOS_MB", 0):
            page = self.client.post(self.petition_url, self.petition_form(petition, _send=""))

        self.assertContains(page, "Izostavite neke")
        self.assertEqual(mail.outbox, [])

    def test_marked_place_is_linked_to_a_map(self):
        petition = self.make_petition(latitude="45.26470", longitude="19.82990")
        report = petition.reports.get()
        url = "https://www.google.com/maps/search/?api=1&query=45.26470,19.82990"

        self.assertIn(f"Mesto na mapi: 45.26470, 19.82990\n{url}\n", petition.text)
        page = self.client.get(reverse("admin:reports_report_change", args=[report.pk]))
        self.assertContains(page, url.replace("&", "&amp;"))

    def test_petition_is_only_for_the_admin(self):
        self.client.post(self.url, self.data)
        response = self.client.post(reverse("admin:reports_report_petition", args=[Report.objects.get().pk]))

        self.assertEqual(response.status_code, 302)
        self.assertFalse(Petition.objects.exists())

    @override_settings(PETITION_SENDER="Petitions <petitions@example.com>")
    def test_petition_is_signed_by_the_user(self):
        petition = self.make_petition({"email": "ana@example.com", "first_name": "Ana", "last_name": "Anić"})

        self.assertTrue(petition.text.endswith("Ana Anić"))
        self.assertIn("U prijavi je navedeno sledeće", petition.text)
        # Replies go to the sender of the petitions, not to the private address of the user.
        self.assertEqual(petition.reply_to, "petitions@example.com")
        self.assertIn("na petitions@example.com.", petition.text)

    @override_settings(RESEND_API_KEY="test")
    def test_sends_petition_once_and_keeps_it(self):
        petition = self.make_petition(photos=[make_photo(), make_photo()])
        photo = petition.photos.first()
        form = self.petition_form(petition, inspections=["municipal", "republic"], photos=[photo.pk], _send="")

        page = self.client.post(self.petition_url, form, follow=True)

        self.assertContains(page, "Predstavka je poslata")
        [email] = mail.outbox
        addresses = [CONTACTS["municipal"]["Novi Sad"]["email"], CONTACTS["republic"]["email"]]
        self.assertEqual(email.to, addresses)
        self.assertEqual(email.reply_to, ["ana@example.com"])
        self.assertEqual(
            email.body,
            "Građevinska inspekcija, Novi Sad\nRepublička građevinska inspekcija\n\n"
            f"Molimo za hitan nadzor.\n\nPrilozi: fotografije (1)\n- {photo.download_name}",
        )
        self.assertEqual([attachment.filename for attachment in email.attachments], [photo.download_name])
        self.assertIn("Resend-Idempotency-Key", email.extra_headers)

        petition.refresh_from_db()
        self.assertIsNotNone(petition.sent_at)
        self.assertEqual((petition.sent_to, petition.sent_by, petition.text), (addresses, self.user, email.body))
        self.assertEqual(petition.reports.get().status, Report.Status.FORWARDED)

        # A sent petition can only be read.
        self.assertNotContains(page, 'name="_send"')
        self.assertEqual(self.client.post(self.petition_url, form).status_code, 403)
        self.assertEqual(len(mail.outbox), 1)

    @override_settings(RESEND_API_KEY="test")
    def test_a_sent_petition_is_in_the_list_of_messages_before_any_answer(self):
        petition = self.make_petition()
        changelist = reverse("admin:reports_message_changelist")
        self.assertEqual(self.client.get(changelist).context["cl"].result_count, 0)

        self.client.post(self.petition_url, self.petition_form(petition, _send=""))

        petition.refresh_from_db()
        letter = petition.letter
        self.assertEqual((letter.sent_at, letter.text, letter.is_request), (petition.sent_at, petition.text, False))
        # It is not one of the emails about the petition, so the page of the case does not show the letter twice.
        self.assertFalse(petition.messages.exists())
        deadline = timezone.localdate(petition.sent_at) + timedelta(days=30)
        page = self.client.get(changelist)
        self.assertEqual([row.pk for row in page.context["cl"].result_list], [letter.pk])
        self.assertContains(page, f"Čeka odgovor do {deadline.day}.{deadline.month}.{deadline.year}.")
        self.assertContains(page, '<td class="field-place">Novi Sad</td>')
        self.assertContains(self.client.get(changelist, {"municipality": "novi sad"}), "Čeka odgovor do")
        self.assertNotContains(self.client.get(changelist, {"state": "unlinked"}), "Čeka odgovor do")
        self.assertRedirects(
            self.client.get(reverse("admin:reports_message_change", args=[letter.pk])), self.petition_url
        )

        # The conversation cannot be deleted down to nothing: the petition was sent.
        data = {"action": "delete_selected", "_selected_action": [letter.pk], "post": "yes"}
        self.client.post(changelist, data)
        self.assertTrue(Message.objects.filter(pk=letter.pk).exists())

        Petition.objects.filter(pk=petition.pk).update(sent_at=timezone.now() - timedelta(days=31))
        self.assertContains(self.client.get(changelist), ", bez odgovora")

        Message.objects.create(
            petition=petition,
            incoming=True,
            address=petition.sent_to[0],
            subject="Re",
            text="Izlazimo na teren.",
            sender_checked=True,
        )
        page = self.client.get(changelist)
        [row] = page.context["cl"].result_list
        self.assertEqual((row.incoming, row.message_count), (True, 2))
        self.assertContains(page, "Odgovoreno")

    @override_settings(RESEND_API_KEY="test")
    def test_trial_goes_only_to_the_address_for_replies(self):
        petition = self.make_petition()

        self.client.post(self.petition_url, self.petition_form(petition, _trial=""))

        [email] = mail.outbox
        self.assertEqual(email.to, ["ana@example.com"])
        self.assertTrue(email.subject.startswith("PROBA: "))
        petition.refresh_from_db()
        self.assertIsNone(petition.sent_at)
        self.assertEqual(petition.text, "Molimo za hitan nadzor.")
        self.assertEqual(petition.reports.get().status, Report.Status.NEW)

    @override_settings(RESEND_API_KEY="test")
    def test_letter_lists_photos_with_the_day_they_were_taken(self):
        petition = self.make_petition(photos=[make_photo(), make_photo()])
        first, second = petition.photos.order_by("pk")
        ReportPhoto.objects.filter(pk=first.pk).update(taken_on=date(2026, 11, 12))

        self.client.post(self.petition_url, self.petition_form(petition, _send=""))

        [email] = mail.outbox
        self.assertTrue(
            email.body.endswith(
                "Prilozi: fotografije (2)\n"
                f"- {first.download_name}, snimljena 12.11.2026. (prema podacima iz fotografije)\n"
                f"- {second.download_name}"
            ),
            email.body,
        )
        petition.refresh_from_db()
        self.assertEqual(petition.checked, "Ana je uporedila fotografije sa slikama ulice.")

    @override_settings(RESEND_API_KEY="test")
    def test_unfinished_petition_is_not_sent(self):
        petition = self.make_petition()
        for changes in ({"text": "Za [mesto]"}, {"reply_to": ""}, {"inspections": []}, {"checked": " "}):
            with self.subTest(changes):
                page = self.client.post(self.petition_url, self.petition_form(petition, _send="", **changes))
                self.assertContains(page, "errorlist")
                # It can still be saved for later.
                response = self.client.post(self.petition_url, self.petition_form(petition, _save="", **changes))
                self.assertEqual(response.status_code, 302)
        self.assertEqual(mail.outbox, [])

    @override_settings(RESEND_API_KEY="test")
    def test_petition_without_an_email_address_is_not_sent(self):
        petition = self.make_petition(municipality="Čačak")

        self.assertContains(self.client.get(self.petition_url), NO_EMAIL)
        page = self.client.post(self.petition_url, self.petition_form(petition, _send=""))

        self.assertContains(page, "imejl adresa nije poznata")
        self.assertEqual(mail.outbox, [])

    @override_settings(RESEND_API_KEY="test")
    def test_failed_sending_leaves_a_draft(self):
        petition = self.make_petition()

        with (
            patch("reports.petition.EmailMessage.send", side_effect=SMTPDataError(550, b"Domain is not verified")),
            self.assertLogs("reports.admin", "ERROR"),
        ):
            page = self.client.post(self.petition_url, self.petition_form(petition, _send=""), follow=True)

        self.assertContains(page, "Slanje nije uspelo")
        self.assertContains(page, "Domain is not verified")
        petition.refresh_from_db()
        self.assertIsNone(petition.sent_at)
        self.assertEqual(petition.text, "Molimo za hitan nadzor.")
        self.assertEqual(petition.reports.get().status, Report.Status.NEW)

    @override_settings(RESEND_API_KEY="")
    def test_nothing_is_sent_without_a_key(self):
        petition = self.make_petition()
        self.assertContains(self.client.get(self.petition_url), "Slanje još nije podešeno")

        self.client.post(self.petition_url, self.petition_form(petition, _send=""))

        self.assertEqual(mail.outbox, [])
        petition.refresh_from_db()
        self.assertIsNone(petition.sent_at)

    def test_reports_can_be_filtered_by_petition(self):
        petition = self.make_petition()
        url = reverse("admin:reports_report_changelist")

        for value, expected in (("draft", 1), ("sent", 0), ("none", 0)):
            with self.subTest(value):
                self.assertEqual(self.client.get(url, {"petition": value}).context["cl"].result_count, expected)
        self.assertContains(self.client.get(url), self.petition_url)

        petition_list = reverse("admin:reports_petition_changelist")
        self.assertContains(self.client.get(petition_list, {"sent": "no"}), petition.reports.get().reference)
        self.assertNotContains(self.client.get(petition_list, {"sent": "yes"}), petition.reports.get().reference)
        self.client.post(petition_list, {"action": "delete_selected", "_selected_action": [petition.pk], "post": "yes"})
        self.assertFalse(Petition.objects.exists())

    def test_deleting_a_report_deletes_its_photo_files(self):
        self.client.post(self.url, self.data | {"photos": [make_photo()]})
        image = ReportPhoto.objects.get().image
        self.assertTrue(image.storage.exists(image.name))

        with self.captureOnCommitCallbacks(execute=True):
            Report.objects.get().delete()

        self.assertFalse(image.storage.exists(image.name))


@override_settings(
    ASSISTANT_KEY="secret-key",
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    },
)
class AssistantApiTests(TestCase):
    def setUp(self):
        self.headers = {"Authorization": "Bearer secret-key"}
        self.url = reverse("assistant")

    def make_report(self, **changes):
        fields = {
            "building_type": "school",
            "building_name": "Osnovna škola Primer",
            "municipality": "Novi Sad",
            "address": "Glavna 1",
            "issues": ["cracks"],
            "description": "Pukotina iznad vrata.",
        }
        return Report.objects.create(**fields | changes)

    def create(self, *reports, **data):
        data["reports"] = [report.reference for report in reports]
        return self.client.post(
            reverse("assistant-petitions"), data, headers=self.headers, content_type="application/json"
        )

    def change(self, pk, **data):
        url = reverse("assistant-petition", args=[pk])
        return self.client.patch(url, data, headers=self.headers, content_type="application/json")

    def test_needs_the_key(self):
        report = self.make_report()
        urls = [self.url, reverse("assistant-petitions"), reverse("assistant-petition", args=[1])]
        for key in ("secret-key", ""):
            for header in ("", "Bearer ", "Bearer wrong", "Bearer š"):
                with self.subTest(key=key, header=header), override_settings(ASSISTANT_KEY=key):
                    headers = {"Authorization": header}
                    self.assertEqual(self.client.get(urls[0], headers=headers).status_code, 403)
                    data = {"reports": [report.reference]}
                    self.assertEqual(self.client.post(urls[1], data, headers=headers).status_code, 403)
                    self.assertEqual(self.client.patch(urls[2], headers=headers).status_code, 403)
        self.assertFalse(Petition.objects.exists())

    def test_cannot_send_or_delete(self):
        report = self.make_report()
        pk = self.create(report).json()["id"]
        for url in (self.url, reverse("assistant-petitions"), reverse("assistant-petition", args=[pk])):
            self.assertEqual(self.client.delete(url, headers=self.headers).status_code, 405)

        self.change(
            pk, sent_at="2026-12-13T10:00:00Z", sent_to=["a@example.com"], reply_to="a@example.com", text="Tekst"
        )

        petition = Petition.objects.get()
        self.assertEqual((petition.text, petition.sent_at, petition.sent_to), ("Tekst", None, []))
        self.assertNotEqual(petition.reply_to, "a@example.com")
        self.assertEqual(mail.outbox, [])
        report.refresh_from_db()
        self.assertEqual(report.status, Report.Status.NEW)

    def test_overview_leaves_out_what_is_private_or_finished(self):
        case = Case.objects.create(title="Škola", slug="skola", place="Novi Sad", summary="Pukotina.")
        report = self.make_report(previous_reports="Pisao sam direktoru.", internal_note="Beleška", case=case)
        similar = self.make_report(address="Druga 2")
        self.make_report(status=Report.Status.REJECTED)

        response = self.client.get(self.url, headers=self.headers)

        self.assertNotContains(response, "Pisao sam direktoru.")
        self.assertNotContains(response, "Beleška")
        [first, second] = response.json()["reports"]
        self.assertEqual((first["reference"], second["reference"]), (report.reference, similar.reference))
        self.assertIn(similar.reference, first["similar"])
        self.assertEqual((first["case"], second["case"]), (case.pk, None))
        self.assertEqual([listed["title"] for listed in response.json()["cases"]], ["Škola"])

    def test_makes_one_draft_for_a_report(self):
        reports = [self.make_report(), self.make_report(description="Otpada malter.")]
        elsewhere = self.make_report(municipality="Beograd: Zemun")
        self.assertEqual(self.create(reports[0], elsewhere).status_code, 400)
        self.assertEqual(self.create().status_code, 400)

        response = self.create(*reports)

        self.assertEqual(response.status_code, 201, response.content)
        self.assertIn("Otpada malter.", response.json()["text"])
        self.assertIn("municipal", response.json()["possible_inspections"])
        self.assertEqual(self.create(reports[0]).status_code, 400)
        self.assertEqual(set(Petition.objects.get().reports.all()), set(reports))

    def test_chooses_an_existing_case(self):
        chosen, other = (
            Case.objects.create(title=title, slug=title.lower(), place="Novi Sad") for title in ("Prva", "Druga")
        )
        response = self.create(self.make_report(), case=chosen.pk)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(Report.objects.get().case, chosen)
        self.assertEqual(Case.objects.count(), 2)

        # A person has already chosen the case of this report.
        taken = self.make_report(case=other)
        self.assertEqual(self.create(taken, case=chosen.pk).status_code, 400)
        self.assertEqual(self.create(taken, case=999).status_code, 400)
        self.assertEqual(self.create(taken, case=None).status_code, 201)
        taken.refresh_from_db()
        self.assertEqual(taken.case, other)

    def test_changes_only_its_drafts_until_a_person_saves_them(self):
        report = self.make_report()
        petition = Petition.objects.get(pk=self.create(report).json()["id"])
        self.assertEqual(self.change(petition.pk, inspections=["unknown"]).status_code, 400)
        response = self.change(petition.pk, subject="Nov\nnaslov", text="Nov tekst", inspections=["republic"])
        self.assertEqual(response.status_code, 200, response.content)
        petition.refresh_from_db()
        self.assertEqual(
            (petition.subject, petition.text, petition.inspections), ("Nov naslov", "Nov tekst", ["republic"])
        )

        self.client.force_login(get_user_model().objects.create_superuser("admin"))
        page_url = reverse("admin:reports_petition_change", args=[petition.pk])
        self.assertContains(self.client.get(page_url), "Automatski nacrt")
        form = {"reports": [report.pk], "inspections": ["municipal"], "subject": "Moj naslov", "text": "Moj tekst"}
        self.assertNotContains(self.client.post(page_url, form | {"_save": ""}, follow=True), "Automatski nacrt")

        self.assertEqual(self.change(petition.pk, text="Opet drugi").status_code, 409)
        petition.refresh_from_db()
        self.assertEqual(petition.text, "Moj tekst")
        [data] = self.client.get(self.url, headers=self.headers).json()["petitions"]
        self.assertFalse(data["can_be_changed"])
        self.assertNotIn("text", data)

    def test_sent_petition_is_shown_with_its_text(self):
        report = self.make_report(status=Report.Status.FORWARDED)
        petition = Petition.objects.create(
            municipality="Novi Sad", text="Poslat tekst", sent_at=timezone.now(), sent_to=["a@example.com"]
        )
        petition.reports.add(report)

        data = self.client.get(self.url, headers=self.headers).json()

        self.assertEqual(data["reports"], [])
        [sent] = data["petitions"]
        self.assertEqual(
            (sent["text"], sent["reports"], sent["sent_to"]), ("Poslat tekst", [report.reference], ["a@example.com"])
        )
        self.assertEqual(self.change(petition.pk, text="Drugi tekst").status_code, 409)


@override_settings(
    MAIL_KEY="mail-key",
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    },
)
class MailTests(TestCase):
    def setUp(self):
        self.report = Report.objects.create(
            building_type="school",
            building_name="Osnovna škola Primer",
            municipality="Novi Sad",
            address="Glavna 1",
            issues=["cracks"],
            description="Pukotina.",
        )
        self.petition = self.make_petition(self.report)
        self.client.force_login(get_user_model().objects.create_superuser("admin"))

    def make_petition(self, *reports):
        petition = Petition.objects.create(
            municipality="Novi Sad", building="Škola", sent_at=timezone.now(), sent_to=["inspekcija@novisad.example"]
        )
        petition.reports.set(reports)
        return petition

    def receive(
        self, key="mail-key", sender="Inspekcija <inspekcija@novisad.example>", attach=(), html="", signed=(), **headers
    ):
        email = EmailMessage()
        # Only the domains and whether a signature is good are faked, see fake_verify(). A signature is its domain,
        # or its tags, such as {"d": "novisad.example", "h": "subject"}.
        for signature in signed:
            tags = {"h": "from:subject"} | (signature if isinstance(signature, dict) else {"d": signature})
            fields = "".join(f"{name}={value}; " for name, value in tags.items())
            email["DKIM-Signature"] = f"v=1; a=rsa-sha256; s=s1; {fields}bh=YWJj; b=YWJj"
        email["From"] = sender
        email["Subject"] = headers.pop("subject", "Re: Predstavka")
        email["Message-ID"] = headers.pop("message_id", "<1@novisad.example>")
        if in_reply_to := headers.pop("in_reply_to", ""):
            email["In-Reply-To"] = in_reply_to
        email.set_content(headers.pop("text", "Izlazimo na teren."))
        if html:
            email.set_content(html, subtype="html")
        for name, data in attach:
            email.add_attachment(data, maintype="text", subtype="html", filename=name)
        return self.client.generic(
            "POST",
            reverse("mail"),
            headers.pop("before", b"") + email.as_bytes(),
            content_type="message/rfc822",
            headers={"Authorization": f"Bearer {key}"},
        )

    def test_needs_the_key(self):
        for key, setting in (("", "mail-key"), ("wrong", "mail-key"), ("", "")):
            with self.subTest(key=key), override_settings(MAIL_KEY=setting):
                self.assertEqual(self.receive(key=key).status_code, 403)
        self.assertFalse(Message.objects.exists())

    @override_settings(RESEND_API_KEY="test")
    def test_a_request_without_a_petition_has_a_deadline_and_finds_its_replies(self):
        request = Message.objects.create(
            incoming=False, address="pisarnica@beograd.example", subject="Zahtev za informacije", text="Molimo."
        )
        self.assertIsNone(request.request_state)
        url = reverse("admin:reports_message_change", args=[request.pk])
        self.client.post(url, {"address": request.address, "subject": request.subject, "text": "Molimo.", "_send": ""})
        request.refresh_from_db()
        [sent] = mail.outbox
        self.assertTrue(request.message_id)
        self.assertEqual(sent.extra_headers["Message-ID"], request.message_id)
        deadline = timezone.localdate(request.sent_at) + timedelta(days=15)
        self.assertEqual(request.request_state, f"Čeka odgovor do {deadline.day}.{deadline.month}.{deadline.year}.")
        self.assertContains(self.client.get(reverse("admin:reports_message_changelist")), "Čeka odgovor do")

        # A receipt from another address, found by the subject, does not count as the answer.
        self.receive(
            sender="Servis <servis@beograd.example>", subject="Odg: RE: Zahtev  za informacije", message_id="<2@x>"
        )
        receipt = Message.objects.get(message_id="<2@x>")
        self.assertEqual((receipt.request, receipt.petition), (request, None))
        receipt.is_receipt = True
        receipt.save()
        Message.objects.filter(pk=request.pk).update(sent_at=timezone.now() - timedelta(days=16))
        request.refresh_from_db()
        self.assertTrue(request.request_state.startswith("Rok istekao"))

        # The answer names our message, although its subject is different.
        self.receive(
            sender="Pisarnica <pisarnica@beograd.example>",
            subject="Dopis",
            in_reply_to=request.message_id,
            message_id="<3@x>",
        )
        answer = Message.objects.get(message_id="<3@x>")
        self.assertEqual(answer.request, request)
        self.assertTrue(request.request_state.startswith("Odgovoreno"))

        # Our answer to it stays in the same conversation, and there is one row in the list.
        draft = make_answer(answer, "Hvala.")
        self.assertEqual(draft.request, request)
        page = self.client.get(reverse("admin:reports_message_change", args=[draft.pk]))
        self.assertContains(page, "Molimo.")
        self.assertContains(page, "Odgovoreno")
        changelist = self.client.get(reverse("admin:reports_message_changelist"))
        self.assertContains(changelist, '"field-petition_link">Bez predstavke', count=1)

        # Other emails without a petition and with another subject stay alone.
        self.receive(sender="Neko <neko@drugi.example>", subject="Pitanje", message_id="<4@x>")
        self.assertIsNone(Message.objects.get(message_id="<4@x>").request)

    def test_a_reply_finds_its_request_by_a_longer_subject_and_by_the_office(self):
        # The same request to two offices, sent before our messages kept their Message-ID.
        subject = "Zahtev za slobodan pristup informacijama"
        to_belgrade, to_novi_sad = (
            Message.objects.create(incoming=False, address=address, subject=subject, sent_at=timezone.now())
            for address in ("pisarnica@beograd.example", "info@novisad.example")
        )
        self.receive(sender="Uprava <info@novisad.example>", subject=f"X{subject} 12/2026", message_id="<n@x>")
        self.assertEqual(Message.objects.get(message_id="<n@x>").request, to_novi_sad)
        self.receive(sender="Servis <servis@beograd.example>", subject=f"Re: {subject}", message_id="<b@x>")
        # Neither went to that address, so a person decides.
        self.assertIsNone(Message.objects.get(message_id="<b@x>").request)
        self.receive(sender="Pisarnica <pisarnica@beograd.example>", subject=f"RE: {subject}", message_id="<p@x>")
        self.assertEqual(Message.objects.get(message_id="<p@x>").request, to_belgrade)
        # A short subject of ours is not found inside another one.
        Message.objects.create(incoming=False, address="a@c.example", subject="Zahtev", sent_at=timezone.now())
        self.receive(sender="A <a@c.example>", subject="Zahtev za sastanak", message_id="<s@x>")
        self.assertIsNone(Message.objects.get(message_id="<s@x>").request)

    def test_folds_the_earlier_emails_that_a_reply_repeats(self):
        for text, parts in (
            ("Izlazimo.\n\nOd: Mi\nNaslov: X\nMolimo.", ("Izlazimo.", "Od: Mi\nNaslov: X\nMolimo.")),
            ("Izlazimo.\r\n\r\n> Molimo.\r\n>\r\n> Hvala.\r\n", ("Izlazimo.", "> Molimo.\n>\n> Hvala.")),
            ("On Fri, Mi wrote:\n> Molimo.", ("On Fri, Mi wrote:\n> Molimo.", "")),
            ("Hvala.\n\nпет, Ми је написао/ла:\nМолимо.", ("Hvala.", "пет, Ми је написао/ла:\nМолимо.")),
            ("> Kada?\nU petak.", ("> Kada?\nU petak.", "")),
            ("Izlazimo.", ("Izlazimo.", "")),
        ):
            with self.subTest(text=text):
                self.assertEqual(Message(incoming=True, text=text).parts, parts)
        self.receive(text="Izlazimo na teren.\n\n-----Original Message-----\nMolimo.")
        page = self.client.get(reverse("admin:reports_message_change", args=[Message.objects.get().pk]))
        self.assertContains(page, '<div class="letter">Izlazimo na teren.</div>', html=True)
        self.assertContains(page, "<summary>Prikaži citirane ranije poruke</summary>", html=True)

    def test_long_list_has_pages(self):
        Message.objects.bulk_create(
            Message(incoming=False, address="a@b.example", subject=f"Zahtev {number}", sent_at=timezone.now())
            for number in range(12)
        )
        url = reverse("admin:reports_message_changelist")
        first = self.client.get(url)
        self.assertEqual(len(first.context["cl"].result_list), 10)
        self.assertContains(first, "Strana 1 od 2.")
        # The counter of chosen rows counts only this page, so the total is next to it.
        self.assertContains(first, '<span class="action-total">(ukupno 12)</span>', html=True)
        self.assertContains(first, '<a role="button" href="?p=2" rel="next">Sledeća ›</a>', html=True)
        self.assertContains(first, '<span class="disabled" aria-hidden="true">‹ Prethodna</span>', html=True)
        second = self.client.get(url, {"p": 2})
        self.assertEqual(len(second.context["cl"].result_list), 2)
        self.assertContains(second, '<a role="button" href="?p=1" rel="prev">‹ Prethodna</a>', html=True)
        self.assertContains(second, "Ukupno: 12")
        self.assertEqual(len(self.client.get(url, {"all": ""}).context["cl"].result_list), 12)

    def test_a_request_has_its_place_in_the_list(self):
        request = Message.objects.create(incoming=False, address="ovlascenolice@beograd.gov.rs", subject="Zahtev")
        url = reverse("admin:reports_message_change", args=[request.pk])
        self.assertContains(self.client.get(url), '<option value="Beograd" selected>')
        data = {"address": request.address, "municipality": "Beograd", "subject": "Zahtev", "text": "Molimo."}
        self.client.post(url, data | {"_save": ""})
        request.refresh_from_db()
        self.assertEqual(request.municipality, "Beograd")

        changelist = reverse("admin:reports_message_changelist")
        self.assertContains(self.client.get(changelist), '<td class="field-place">Beograd</td>')
        self.assertContains(self.client.get(changelist, {"municipality": "beograd"}), "Zahtev")
        self.assertNotContains(self.client.get(changelist, {"municipality": "nis"}), "Zahtev")
        # A petition still has no place to choose.
        answer = make_answer(Message.objects.create(incoming=True, petition=self.petition, address="a@b.example"))
        page = self.client.get(reverse("admin:reports_message_change", args=[answer.pk]))
        self.assertNotContains(page, 'id="id_municipality"')

    @override_settings(RESEND_API_KEY="test")
    def test_writes_a_new_message_without_a_petition(self):
        changelist = reverse("admin:reports_message_changelist")
        self.assertContains(self.client.get(changelist), "Nova poruka")
        self.assertEqual(self.client.get(reverse("admin:reports_message_new_request")).status_code, 405)
        response = self.client.post(reverse("admin:reports_message_new_request"))
        message = Message.objects.get()
        url = reverse("admin:reports_message_change", args=[message.pk])
        self.assertRedirects(response, url)
        self.assertContains(self.client.get(url), 'name="address"')

        data = {"address": "ovlascenolice@beograd.gov.rs", "municipality": "Beograd", "subject": "Zahtev"}
        data["text"] = "Molimo."
        self.client.post(url, data | {"_send": ""})
        message.refresh_from_db()
        [sent] = mail.outbox
        self.assertEqual((sent.to, message.municipality), (["ovlascenolice@beograd.gov.rs"], "Beograd"))
        self.assertTrue(message.request_state.startswith("Čeka odgovor do"))

        # Choosing the petition of a reply keeps its request.
        self.receive(sender="Pisarnica <p@beograd.gov.rs>", subject="Re: Zahtev", message_id="<5@x>")
        reply = Message.objects.get(message_id="<5@x>")
        self.assertEqual(reply.request, message)
        reply_url = reverse("admin:reports_message_change", args=[reply.pk])
        self.client.post(reply_url, {"petition": "", "request": message.pk, "is_receipt": "on", "_save": ""})
        reply.refresh_from_db()
        self.assertEqual((reply.request, reply.is_receipt), (message, True))

    @patch("reports.mail.dkim.DKIM.verify", autospec=True)
    def test_only_a_signed_email_is_shown_on_the_site_by_itself(self, verify):
        def fake_verify(checker, idx=0, dnsfunc=None):
            checker.verify_headerprep(idx)
            # A signature of the other domain is broken, as if somebody changed the email.
            return checker.domain != b"pokvareno.example"

        verify.side_effect = fake_verify
        sender = "Inspekcija <inspekcija@novisad.example>"
        cases = [
            ({"signed": ["novisad.example"]}, True),
            # A parent domain or a subdomain of the sender also counts.
            ({"signed": ["mail.novisad.example"]}, True),
            ({"signed": ["example"], "sender": "Pisarnica <pisarnica@grad.novisad.example>"}, True),
            # Every signature is checked, also when the first one is from a server on the way.
            ({"signed": ["lista.example", "novisad.example"]}, True),
            ({}, False),
            ({"signed": ["drugi.example"]}, False),
            ({"signed": ["pokvareno.example"], "sender": "Neko <neko@pokvareno.example>"}, False),
            # With two From lines, the signature can be for the other one.
            ({"signed": ["novisad.example"], "before": f"From: {sender}\n".encode(), "sender": "n@x.example"}, False),
            ({"signed": ["prenovisad.example"]}, False),
            # The signature must cover the From line, and the whole text: after l= characters anything can be added.
            ({"signed": [{"d": "novisad.example", "h": "subject:date"}]}, False),
            ({"signed": [{"d": "novisad.example", "l": "10"}]}, False),
        ]
        for number, (email, checked) in enumerate(cases):
            with self.subTest(email=email):
                self.receive(message_id=f"<{number}@example>", **{"sender": sender, **email})
                self.assertEqual(Message.objects.get(message_id=f"<{number}@example>").sender_checked, checked)

        # Without a check the email waits for a person, who can confirm it.
        unchecked = Message.objects.get(message_id="<4@example>")
        page = self.client.get(reverse("admin:reports_petition_change", args=[self.petition.pk]))
        self.assertContains(page, "Pošiljalac nije proveren, pa se ovaj imejl ne vidi na sajtu", count=6)
        changelist = self.client.get(reverse("admin:reports_message_changelist"))
        self.assertContains(changelist, "Pošiljalac nije proveren.</strong>")
        url = reverse("admin:reports_message_change", args=[unchecked.pk])
        data = {"petition": self.petition.pk, "request": "", "sender_checked": "on", "_save": ""}
        self.client.post(url, data)
        unchecked.refresh_from_db()
        self.assertTrue(unchecked.sender_checked)

    @patch("reports.mail.find_key", side_effect=OSError("DNS"))
    def test_email_stays_unchecked_when_the_key_cannot_be_found(self, _find_key):
        signature = (
            "v=1; a=rsa-sha256; c=relaxed/relaxed; d=novisad.example; s=s1; h=from:subject; "
            "bh=47DEQpj8HBSa+/TImW+5JCeuQeRkm5NMpJWZG3hSuFU=; b=YWJj"
        )
        self.receive(before=f"DKIM-Signature: {signature}\n".encode())
        self.assertFalse(Message.objects.get().sender_checked)

    def test_saves_the_email_once(self):
        self.assertEqual(self.receive().status_code, 200)
        self.assertEqual(self.receive().status_code, 200)

        message = Message.objects.get()
        self.assertEqual((message.address, message.name), ("inspekcija@novisad.example", "Inspekcija"))
        self.assertEqual((message.text, message.petition), ("Izlazimo na teren.", self.petition))
        self.assertTrue(message.is_from_recipient)

    def test_finds_the_petition(self):
        other = self.make_petition()
        unknown = "Pisarnica <pisarnica@drugi.example>"
        cases = [
            ({"subject": f"Re: Škola (predstavka {other.pk})"}, other),
            ({"sender": unknown, "text": f"Po prijavi {self.report.reference}."}, self.petition),
            ({"sender": unknown, "text": f"Пријава - {self.report.pk}, од 1.12."}, self.petition),
            ({"sender": unknown, "text": f"Prijava broj {self.report.pk}, PRIJAVA-{self.report.pk}99"}, None),
            # Two petitions went to this address, so a person decides.
            ({}, None),
            ({"sender": unknown}, None),
            ({"sender": unknown, "subject": "(predstavka 999999999)"}, None),
        ]
        for number, (email, petition) in enumerate(cases):
            with self.subTest(email=email):
                self.receive(message_id=f"<{number}@example>", **email)
                message = Message.objects.get(message_id=f"<{number}@example>")
                self.assertEqual(message.petition, petition)
        self.assertFalse(Message.objects.get(message_id="<1@example>").is_from_recipient)

    def test_shows_html_as_text(self):
        self.receive(
            html="<head><title>A</title><style>p{}</style><body><p>Prvi &amp;\n drugi</p><p>Treći<script>x</script>"
        )

        self.assertEqual(Message.objects.get().text, "Prvi & drugi\nTreći")

    def test_survives_broken_emails(self):
        for raw in (
            b"x",
            b"From: \xff\xfe <\nSubject: =?bad?q?\x00?=\n\n\x00\xff",
            b"Content-Type: text/plain; charset=none\n\na",
        ):
            with self.subTest(raw=raw):
                response = self.client.generic(
                    "POST",
                    reverse("mail"),
                    raw,
                    content_type="message/rfc822",
                    headers={"Authorization": "Bearer mail-key"},
                )
                self.assertEqual(response.status_code, 200)

    def test_attachment_is_only_downloaded(self):
        self.receive(attach=[("../../zapisnik.html", b"<script>alert(1)</script>")])
        attachment = Message.objects.get().attachments.get()
        self.assertEqual(attachment.name, "zapisnik.html")
        self.assertNotIn(".", attachment.file.name)
        url = reverse("admin:reports_message_attachment", args=[attachment.pk])

        response = self.client.get(url)
        self.client.logout()

        self.assertEqual(response["Content-Type"], "application/octet-stream")
        self.assertTrue(response["Content-Disposition"].startswith("attachment"))
        self.assertEqual(self.client.get(url).status_code, 302)

    @override_settings(RESEND_API_KEY="test")
    def test_is_shown_with_the_petition_and_answered(self):
        self.receive(
            text="<b>Dopunite</b>", sender="Neko <neko@drugi.example>", subject=f"(predstavka {self.petition.pk})"
        )
        received = Message.objects.get()
        page = self.client.get(reverse("admin:reports_petition_change", args=[self.petition.pk]))
        self.assertContains(page, "&lt;b&gt;Dopunite&lt;/b&gt;")
        self.assertContains(page, "Nije sa adrese kojoj je predstavka poslata")
        self.assertContains(self.client.get(reverse("admin:reports_message_changelist")), "Druga adresa.</strong> Neko")

        for _ in range(2):
            response = self.client.post(reverse("admin:reports_message_answer", args=[received.pk]))
        answer = Message.objects.get(incoming=False)
        url = reverse("admin:reports_message_change", args=[answer.pk])
        self.assertRedirects(response, f"{url}#answer")
        self.assertContains(
            self.client.post(url, {"subject": "Re: A", "text": "[datum]", "_send": ""}), "Dopunite delove"
        )
        self.assertEqual(mail.outbox, [])
        data = {"subject": "Re: A", "text": "Dopuna.", "address": "a@example.com", "_send": ""}
        self.assertRedirects(self.client.post(url, data), url)
        self.assertEqual(self.client.post(url, data).status_code, 403)

        [sent] = mail.outbox
        self.assertEqual(sent.to, ["neko@drugi.example"])
        # The email that it answers is under the text, but only in what is sent.
        received_at = timezone.localtime(received.created_at)
        date = f"{received_at.day}.{received_at.month}.{received_at.year}. u {received_at:%H:%M}"
        quotation = f"Dana {date}, Neko <neko@drugi.example> je napisao/la:\n> <b>Dopunite</b>"
        self.assertEqual(sent.body, f"Dopuna.\n\n{quotation}")
        answer.refresh_from_db()
        self.assertEqual(answer.text, "Dopuna.")
        self.assertEqual(sent.extra_headers["In-Reply-To"], "<1@novisad.example>")
        self.assertContains(self.client.get(url), "Dopuna.")

    @override_settings(ASSISTANT_KEY="secret-key")
    def test_assistant_fills_only_an_empty_answer(self):
        self.receive()
        received = Message.objects.get()
        self.client.post(reverse("admin:reports_message_answer", args=[received.pk]))
        answer = Message.objects.get(incoming=False)
        Message.objects.filter(pk=received.pk).update(answer_requested_at=timezone.now())

        def draft():
            return self.client.post(
                reverse("assistant-answers"),
                {"message": received.pk, "text": "Hvala."},
                headers={"Authorization": "Bearer secret-key"},
                content_type="application/json",
            ).status_code

        self.assertEqual(draft(), 201)
        answer.refresh_from_db()
        self.assertEqual((answer.text, answer.state), ("Hvala.", "Automatski nacrt"))
        received.refresh_from_db()
        self.assertIsNone(received.answer_requested_at)

        Message.objects.filter(pk=answer.pk).update(text="Moj tekst.", automatic=False)
        self.assertEqual(draft(), 409)
        answer.refresh_from_db()
        self.assertEqual(answer.text, "Moj tekst.")

    @override_settings(ASSISTANT_FIRE_URL="https://example.com/fire", ASSISTANT_FIRE_TOKEN="fire-token")
    @patch("reports.mail.urlopen")
    def test_button_starts_the_assistant_once(self, urlopen):
        self.receive(text="Tajni tekst.")
        received = Message.objects.get()
        # An empty draft that somebody left does not count as an answer.
        self.client.post(reverse("admin:reports_message_answer", args=[received.pk]))
        page = reverse("admin:reports_message_change", args=[received.pk])
        url = reverse("admin:reports_message_request_answer", args=[received.pk])
        self.assertContains(self.client.get(page), "Kreiraj odgovor")

        # It opens the draft, where the text appears when it is ready.
        draft = received.drafts.get()
        draft_page = reverse("admin:reports_message_change", args=[draft.pk])
        for _ in range(2):
            self.assertRedirects(self.client.post(url), f"{draft_page}#answer")

        [call] = urlopen.call_args_list
        request = call.args[0]
        self.assertEqual(request.get_header("Authorization"), "Bearer fire-token")
        self.assertEqual(json.loads(request.data), {"text": f"Draft an answer to email {received.pk}."})
        for address in (page, draft_page):
            self.assertContains(self.client.get(address), "Claude piše odgovor", count=1)
        self.assertContains(self.client.get(draft_page), 'id="empty-answer" role="status" hidden data-awaited')
        with override_settings(ASSISTANT_KEY="secret-key"):
            overview = self.client.get(reverse("assistant"), headers={"Authorization": "Bearer secret-key"})
        requested = [listed["id"] for listed in overview.json()["messages"] if listed["answer_requested"]]
        self.assertEqual(requested, [received.pk])

        Message.objects.update(answer_requested_at=timezone.now() - timedelta(hours=1))
        for address in (page, draft_page):
            response = self.client.get(address)
            self.assertContains(response, "Claude nije napravio nacrt na vreme", count=1)
            self.assertContains(response, "Kreiraj odgovor", count=1)
        # Also with an empty draft, a person can still write the answer.
        self.assertContains(self.client.get(page), ">Odgovori</button>")

    @override_settings(
        ASSISTANT_KEY="secret-key", ASSISTANT_FIRE_URL="https://example.com/fire", ASSISTANT_FIRE_TOKEN="fire-token"
    )
    @patch("reports.mail.urlopen")
    def test_assistant_answers_a_reply_to_a_request_but_not_a_stranger(self, urlopen):
        headers = {"Authorization": "Bearer secret-key"}
        request = Message.objects.create(incoming=False, subject="Zahtev", sent_at=timezone.now())
        reply, stranger = (
            Message.objects.create(incoming=True, address="a@b.example", subject="Re", text="Dopis.", request=about)
            for about in (request, None)
        )
        for message, allowed in ((stranger, False), (reply, True)):
            with self.subTest(allowed=allowed):
                self.client.post(reverse("admin:reports_message_answer", args=[message.pk]))
                draft = message.drafts.get()
                pages = [reverse("admin:reports_message_change", args=[pk]) for pk in (message.pk, draft.pk)]
                for page in pages:
                    self.assertEqual("Kreiraj odgovor" in self.client.get(page).content.decode(), allowed)
                self.assertEqual("tek kada za primljenu" in self.client.get(pages[1]).content.decode(), not allowed)
                self.client.post(reverse("admin:reports_message_request_answer", args=[message.pk]))
                self.assertEqual(urlopen.call_count, int(allowed))
                data = {"message": message.pk, "text": "Hvala."}
                created = self.client.post(
                    reverse("assistant-answers"), data, headers=headers, content_type="application/json"
                )
                self.assertEqual(created.status_code, 201 if allowed else 404)
        overview = self.client.get(reverse("assistant"), headers=headers).json()
        listed = {item["id"]: item for item in overview["messages"]}
        self.assertTrue(listed[request.pk]["is_request"])
        self.assertEqual(listed[reply.pk]["request"], request.pk)

    @override_settings(ASSISTANT_FIRE_URL="https://example.com/fire", ASSISTANT_FIRE_TOKEN="fire-token")
    @patch("reports.mail.urlopen")
    def test_button_on_an_emptied_draft(self, urlopen):
        self.receive()
        received = Message.objects.get()
        answer = make_answer(received, "Stari tekst.", automatic=True)
        url = reverse("admin:reports_message_request_answer", args=[received.pk])
        page = reverse("admin:reports_message_change", args=[answer.pk])
        self.assertContains(self.client.get(page), 'id="request_form"')

        # Without the mark that the text was deleted, the draft stays.
        self.client.post(url)
        urlopen.assert_not_called()
        self.client.post(url, {"empty_draft": "1"})

        urlopen.assert_called_once()
        answer.refresh_from_db()
        self.assertEqual((answer.text, answer.automatic), ("", False))

    @override_settings(
        ASSISTANT_KEY="secret-key", ASSISTANT_FIRE_URL="https://example.com/fire", ASSISTANT_FIRE_TOKEN="fire-token"
    )
    @patch("reports.mail.urlopen")
    def test_one_more_answer_after_the_first_is_sent(self, urlopen):
        self.receive()
        received = Message.objects.get()
        sent = make_answer(received, "Poslato.")
        Message.objects.filter(pk=sent.pk).update(sent_at=timezone.now())
        data = {"message": received.pk, "text": "Još nešto."}
        options = {"headers": {"Authorization": "Bearer secret-key"}, "content_type": "application/json"}

        # The daily job does not write a second one by itself.
        self.assertEqual(self.client.post(reverse("assistant-answers"), data, **options).status_code, 409)

        # The buttons are also on the pages where our email is the open one.
        url = reverse("admin:reports_message_request_answer", args=[received.pk])
        page = reverse("admin:reports_message_change", args=[sent.pk])
        for address in (page, reverse("admin:reports_petition_change", args=[self.petition.pk])):
            response = self.client.get(address)
            self.assertEqual(response.context["conversation"]["answer_to"], received)
            self.assertContains(response, "Odgovor na poruku:")
            self.assertContains(response, f'action="{url}"', count=2)
        # Under the received email they are only there.
        response = self.client.get(reverse("admin:reports_message_change", args=[received.pk]))
        self.assertContains(response, f'action="{url}"', count=1)

        # An empty draft that somebody left does not hide them, and has the button too.
        self.client.post(reverse("admin:reports_message_answer", args=[received.pk]))
        draft = Message.objects.get(incoming=False, sent_at=None)
        self.assertContains(self.client.get(page), f'action="{url}"', count=2)
        self.assertNotContains(self.client.get(page), "Otvori nacrt")
        draft_page = reverse("admin:reports_message_change", args=[draft.pk])
        self.assertContains(self.client.get(draft_page), 'id="request_form"')
        self.assertNotContains(self.client.get(draft_page), "Odgovor na poruku:")

        self.assertRedirects(self.client.post(url, {"empty_draft": "1"}), f"{draft_page}#answer")
        urlopen.assert_called_once()
        self.assertContains(self.client.get(draft_page), "Claude piše odgovor")
        self.assertContains(self.client.get(page), "Otvori nacrt")
        # Also if the person has deleted the draft in the meantime.
        draft.delete()
        self.assertEqual(self.client.post(reverse("assistant-answers"), data, **options).status_code, 201)
        self.assertEqual(self.client.post(reverse("assistant-answers"), data, **options).status_code, 409)

        sent.refresh_from_db()
        self.assertEqual(sent.text, "Poslato.")
        response = self.client.get(page)
        self.assertContains(response, "Otvori nacrt")
        self.assertNotContains(response, f'action="{url}"')

    def test_quotes_all_of_the_answered_email(self):
        received = Message.objects.create(
            incoming=True, address="a@b.example", subject="Re", text="U prilogu.\n\nOd: Mi\n> Molimo."
        )
        draft = make_answer(received, "Hvala.")
        heading, *lines = draft.quotation.split("\n")
        self.assertTrue(heading.endswith(", a@b.example je napisao/la:"))
        self.assertEqual(lines, ["> U prilogu.", ">", "> Od: Mi", "> > Molimo."])
        self.assertContains(
            self.client.get(reverse("admin:reports_message_change", args=[draft.pk])), 'class="quotation"'
        )
        # A reply to it that repeats both is folded from our quotation on.
        reply = Message(incoming=True, text=f"Važi.\n\n{draft.quotation}")
        self.assertEqual(reply.parts, ("Važi.", draft.quotation))

        # Nothing to repeat: an email with only attachments, or one that answers nobody.
        received.text = ""
        self.assertEqual(Message(answers=received).quotation, "")
        self.assertEqual(Message().quotation, "")

    def test_only_the_emails_about_a_petition_are_said_to_be_public(self):
        sent = {"incoming": False, "address": "a@b.example", "subject": "Naslov", "sent_at": timezone.now()}
        for petition in (None, self.petition):
            message = Message.objects.create(petition=petition, **sent)
            page = self.client.get(reverse("admin:reports_message_change", args=[message.pk]))
            self.assertEqual(
                reverse("admin:reports_message_publish", args=[message.pk]) in page.content.decode(), bool(petition)
            )

    @override_settings(ASSISTANT_FIRE_URL="https://example.com/fire", ASSISTANT_FIRE_TOKEN="fire-token")
    @patch("reports.mail.urlopen", side_effect=URLError("no network"))
    def test_button_works_again_when_the_assistant_does_not_start(self, _urlopen):
        self.receive()
        received = Message.objects.get()

        with self.assertLogs("reports.admin", "ERROR"):
            response = self.client.post(
                reverse("admin:reports_message_request_answer", args=[received.pk]), follow=True
            )

        self.assertContains(response, "Claude trenutno ne može da se pokrene")
        self.assertContains(response, "Kreiraj odgovor")

    @patch("reports.mail.urlopen")
    def test_no_button_without_the_settings(self, urlopen):
        self.receive()
        received = Message.objects.get()
        page = reverse("admin:reports_message_change", args=[received.pk])
        self.assertNotContains(self.client.get(page), "Kreiraj odgovor")

        self.client.post(reverse("admin:reports_message_request_answer", args=[received.pk]))

        urlopen.assert_not_called()

    def test_conversation_is_shown_from_the_oldest_to_the_newest(self):
        self.receive(text="Prva poruka.")
        self.receive(text="Druga poruka.", message_id="<2@novisad.example>")
        first, second = Message.objects.order_by("pk")
        self.client.post(reverse("admin:reports_message_answer", args=[second.pk]))
        draft = Message.objects.get(incoming=False)

        for url, opened in (
            (reverse("admin:reports_petition_change", args=[self.petition.pk]), second),
            (reverse("admin:reports_message_change", args=[first.pk]), first),
            (reverse("admin:reports_message_change", args=[draft.pk]), second),
        ):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.context["conversation"]["emails"], [first, second])
                self.assertEqual(response.context["conversation"]["opened"], opened)
                self.assertContains(response, "Mi: predstavka")
                self.assertContains(response, "<details open", count=1)

    def test_person_chooses_the_petition(self):
        self.receive(sender="neko@drugi.example")
        message = Message.objects.get()
        self.assertIsNone(message.petition)
        url = reverse("admin:reports_message_change", args=[message.pk])
        self.assertContains(self.client.get(url), f"(predstavka {self.petition.pk})")

        self.client.post(url, {"petition": self.petition.pk, "text": "Drugi tekst"})

        message.refresh_from_db()
        self.assertEqual((message.petition, message.text), (self.petition, "Izlazimo na teren."))

    @override_settings(ASSISTANT_KEY="secret-key")
    def test_assistant_reads_and_drafts_an_answer(self):
        self.receive()
        received = Message.objects.get()
        headers = {"Authorization": "Bearer secret-key"}
        options = {"headers": headers, "content_type": "application/json"}
        [listed] = self.client.get(reverse("assistant"), headers=headers).json()["messages"]
        self.assertEqual((listed["text"], listed["petition"]), ("Izlazimo na teren.", self.petition.pk))

        data = {"message": received.pk, "text": "Hvala.", "address": "a@example.com"}
        created = self.client.post(reverse("assistant-answers"), data, **options)
        self.assertEqual(created.status_code, 201)
        self.assertEqual(self.client.post(reverse("assistant-answers"), data, **options).status_code, 409)
        answer = Message.objects.get(incoming=False)
        self.assertEqual((answer.address, answer.state), ("inspekcija@novisad.example", "Automatski nacrt"))
        url = reverse("assistant-answer", args=[answer.pk])
        self.assertEqual(self.client.patch(url, {"text": "Hvala vam."}, **options).status_code, 200)
        self.assertEqual(
            self.client.patch(reverse("assistant-answer", args=[received.pk]), {}, **options).status_code, 404
        )

        page = reverse("admin:reports_message_change", args=[answer.pk])
        self.client.post(page, {"subject": "Re", "text": "Pregledano.", "_save": ""})
        self.assertEqual(self.client.patch(url, {"text": "Opet."}, **options).status_code, 409)
        self.assertEqual(mail.outbox, [])


class CasePetitionsTests(TestCase):
    def test_list_of_cases_links_to_their_petitions(self):
        self.client.force_login(get_user_model().objects.create_superuser("admin"))
        case, empty = (Case.objects.create(title=title, slug=title) for title in ("prokop", "prazan"))
        reports = [
            Report.objects.create(
                building_type="school",
                building_name="Škola",
                municipality="Bor",
                address="Glavna 1",
                issues=["cracks"],
                case=of_case,
            )
            for of_case in (case, case, None)
        ]
        petitions = []
        for petition_reports in (reports[:1], reports[1:2], reports[2:]):
            petition = Petition.objects.create(municipality="Bor", building="Škola", text="Tekst")
            petition.reports.set(petition_reports)
            petitions.append(petition)

        url = reverse("admin:reports_petition_changelist")
        response = self.client.get(reverse("admin:cases_case_changelist"))
        self.assertContains(response, f'<a href="{url}?case={case.pk}">2</a>', html=True)
        self.assertNotContains(response, f"?case={empty.pk}")

        for value, expected in {case.pk: petitions[:2], empty.pk: [], "none": petitions[2:], "x": []}.items():
            with self.subTest(value=value):
                response = self.client.get(url, {"case": value})
                self.assertCountEqual(response.context["cl"].result_list, expected)


class PetitionCaseTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("admin"))

    def make_report(self, **changes):
        fields = {
            "building_type": "school",
            "building_name": "OŠ „Đura Jakšić“",
            "municipality": "Beograd: Zemun",
            "address": "Glavna 1",
            "issues": ["cracks"],
        }
        return Report.objects.create(**fields | changes)

    def petition_for(self, report):
        self.client.post(reverse("admin:reports_report_petition", args=[report.pk]))
        report.refresh_from_db()
        return report.petition

    def save_report(self, report, case):
        return self.client.post(
            reverse("admin:reports_report_change", args=[report.pk]),
            {"status": "new", "case": case.pk if case else "", "photos-TOTAL_FORMS": 0, "photos-INITIAL_FORMS": 0},
            follow=True,
        )

    def test_petition_makes_a_case_that_is_not_published(self):
        Case.objects.create(title="Druga", slug="os-dura-jaksic")
        report = self.make_report()
        petition = self.petition_for(report)

        case = report.case
        self.assertEqual((case.title, case.slug), ("OŠ „Đura Jakšić“", "os-dura-jaksic-2"))
        self.assertEqual((case.place, case.municipality), ("OŠ „Đura Jakšić“, Beograd", "Beograd: Zemun"))
        self.assertFalse(case.is_published)
        self.assertEqual(self.client.get(reverse("case-list")).json(), [])
        page = self.client.get(reverse("admin:reports_petition_change", args=[petition.pk]))
        self.assertContains(page, reverse("admin:cases_case_change", args=[case.pk]))

    def test_new_petition_uses_the_case_of_the_building(self):
        report, later, other = (
            self.make_report(),
            self.make_report(building_name="OŠ Đura Jakšić"),
            self.make_report(building_name="Dom zdravlja"),
        )
        for each in (report, later, other):
            self.petition_for(each)
        self.assertEqual(later.case, report.case)
        self.assertNotEqual(other.case, report.case)

        chosen = Case.objects.create(title="Izabran", slug="izabran")
        chosen_report, added = self.make_report(address="Ada 5", case=chosen), self.make_report(address="Ada 5")
        changelist = reverse("admin:reports_report_changelist")
        data = {"action": "make_one_petition", "_selected_action": [chosen_report.pk, added.pk]}
        self.client.post(changelist, data)
        added.refresh_from_db()
        self.assertEqual(added.case, chosen)

    def test_new_petition_finds_a_case_that_has_no_reports_yet(self):
        prokop = Case.objects.create(
            title="Stanica Prokop",
            slug="prokop",
            place="Železnička stanica Beograd Centar",
            municipality="Beograd: Savski venac",
        )
        Case.objects.create(title="Stanica Prokop", slug="prokop-bor", municipality="Bor")
        Case.objects.create(title="Porodilište", slug="gak", place="Klinika, Beograd", municipality="Beograd: Savski venac")
        name = "Železnička stanica Beograd centar (Prokop) i zgrade na ploči iznad perona"
        report = self.make_report(building_name=name, municipality="Beograd: Savski venac")
        self.petition_for(report)
        self.assertEqual(report.case, prokop)

        # Another building in the same municipality, or one that only shares the name of the city, gets a new case.
        other = self.make_report(
            building_name="Autobuska stanica Beograd", municipality="Beograd: Savski venac", address="Druga 2"
        )
        self.petition_for(other)
        self.assertNotIn(other.case, Case.objects.filter(slug__in=["prokop", "prokop-bor", "gak"]))

    def test_case_is_chosen_in_the_draft(self):
        report, second = self.make_report(), self.make_report()
        petition = self.petition_for(report)
        petition.reports.add(second)
        made = report.case
        published = Case.objects.create(title="Prokop", slug="prokop", municipality="Bor", is_published=True)
        url = reverse("admin:reports_petition_change", args=[petition.pk])
        self.assertContains(self.client.get(url), f'<option value="{made.pk}" selected>', count=1)
        self.assertContains(self.client.get(url), ">Prokop, Bor</option>")

        form = {"reports": [report.pk, second.pk], "subject": "Naslov", "text": "Tekst", "_save": ""}
        page = self.client.post(url, form | {"case": published.pk}, follow=True)
        self.assertContains(page, "više nema nijednu prijavu")
        self.assertEqual(published.reports.count(), 2)

        # A published case stays, also without reports.
        page = self.client.post(url, form | {"case": ""}, follow=True)
        self.assertNotContains(page, "više nema nijednu prijavu")
        report.refresh_from_db()
        self.assertNotIn(report.case, (None, made, published))
        self.assertEqual(report.case.reports.count(), 2)

    def test_petition_cannot_lose_its_case(self):
        report, second = self.make_report(), self.make_report()
        petition = self.petition_for(report)
        petition.reports.add(second)
        case = report.case

        self.assertContains(self.save_report(report, None), "mora da ima slučaj")
        delete = reverse("admin:cases_case_delete", args=[case.pk])
        self.assertContains(self.client.get(delete), f"Predstavka {petition.pk}")
        self.client.post(delete, {"post": "yes"})
        data = {"action": "delete_selected", "_selected_action": [case.pk], "post": "yes"}
        self.client.post(reverse("admin:cases_case_changelist"), data)
        report.refresh_from_db()
        self.assertEqual(report.case, case)

        other = Case.objects.create(title="Drugi", slug="drugi")
        self.assertContains(self.save_report(report, other), f"iz iste predstavke: {second.reference}.")
        second.refresh_from_db()
        self.assertEqual(second.case, other)
        self.client.post(delete, {"post": "yes"})
        self.assertFalse(Case.objects.filter(pk=case.pk).exists())


class GroupsTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("admin"))
        self.url = reverse("admin:reports_report_changelist")
        self.reports = [
            Report.objects.create(
                building_type="school", building_name=name, municipality="Bor", address="Glavna 1", issues=["cracks"]
            )
            for name in "ABCD"
        ]
        a, b, c, _ = self.reports
        self.sent, self.draft = (
            Petition.objects.create(municipality="Bor", building=name, text="Tekst") for name in ("Škola", "Vrtić")
        )
        self.sent.reports.set([a, c])
        self.draft.reports.set([b])

    def listed(self, **params):
        cl = self.client.get(self.url, params).context["cl"]
        names = "".join(getattr(row, "building_name", None) or row.building for row in cl.result_list)
        return names, {index: strip_tags(heading) for index, heading in cl.group_headings.items()}

    def test_reports_are_under_their_petition(self):
        headings = [f"Predstavka {self.draft.pk}: Vrtić Nacrt", f"Predstavka {self.sent.pk}: Škola Nacrt"]
        self.assertEqual(self.listed(), ("DBCA", {0: "Bez predstavke", 1: headings[0], 2: headings[1]}))
        self.assertEqual(self.listed(q="Glavna", petition="draft"), ("BCA", {0: headings[0], 1: headings[1]}))
        response = self.client.get(self.url)
        self.assertContains(response, 'class="group-heading"', count=3)
        self.assertContains(response, f">Predstavka {self.sent.pk}</a>")

    def test_sorting_by_another_column_has_no_groups(self):
        columns = self.client.get(self.url).context["cl"].list_display
        name, petition = columns.index("building_name"), columns.index("petition_link")
        self.assertEqual(self.listed(o=name), ("ABCD", {}))
        self.assertEqual(self.listed(o=f"{name}.-{petition}"), ("ABCD", {}))
        names, headings = self.listed(o=f"{petition}.{name}")
        self.assertEqual((names, list(headings)), ("DBAC", [0, 1, 2]))
        names, headings = self.listed(o=f"-{petition}.{name}")
        self.assertEqual((names, list(headings)), ("ACBD", [0, 2, 3]))

    def test_reports_can_be_grouped_by_case(self):
        case = Case.objects.create(title="Prokop", slug="prokop", is_published=True)
        Report.objects.filter(building_name__in="AB").update(case=case)
        column = self.client.get(self.url).context["cl"].list_display.index("case_title")
        self.assertEqual(self.listed(o=column), ("DCBA", {0: "Bez slučaja", 2: "Slučaj: Prokop Objavljen"}))
        self.assertEqual(self.listed(o=f"-{column}"), ("BADC", {0: "Slučaj: Prokop Objavljen", 2: "Bez slučaja"}))

    def test_petitions_are_under_the_case_of_their_reports(self):
        self.url = reverse("admin:reports_petition_changelist")
        older, newer = (
            Case.objects.create(title=title, slug=title, is_published=title == "Prokop")
            for title in ("Prokop", "Toplana")
        )
        a, b, c, d = self.reports
        Petition.objects.create(municipality="Bor", building="Dom", text="Tekst").reports.set([c, d])
        for report, case in ((a, older), (b, newer)):
            Report.objects.filter(pk=report.pk).update(case=case)

        headings = ["Bez slučaja", "Slučaj: Toplana Nije objavljen", "Slučaj: Prokop Objavljen"]
        self.assertEqual(self.listed(), ("DomVrtićŠkola", dict(enumerate(headings))))
        column = self.client.get(self.url).context["cl"].list_display.index("building")
        self.assertEqual(self.listed(o=column)[1], {})


class NewMessageTests(TestCase):
    """Messages about a sent petition that answer no email."""

    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("admin"))
        self.petition = Petition.objects.create(
            municipality="Novi Sad",
            building="Škola",
            subject="Predstavka: Škola",
            text="Tekst",
            sent_at=timezone.now(),
            sent_to=["prva@example.com", "druga@example.com"],
        )
        self.page_url = reverse("admin:reports_petition_change", args=[self.petition.pk])
        self.url = reverse("admin:reports_message_new", args=[self.petition.pk])

    def test_goes_to_the_chosen_recipient(self):
        self.assertContains(self.client.get(self.page_url), self.url)
        page = self.client.post(self.url, follow=True)
        self.client.post(self.url)
        message = Message.objects.get()
        self.assertEqual((message.petition, message.answers), (self.petition, None))
        self.assertContains(page, "druga@example.com</option>")
        self.assertContains(self.client.get(self.page_url), "Nacrt poruke")

        form = {"subject": message.subject, "text": "Molimo za odgovor.", "_send": ""}
        url = reverse("admin:reports_message_change", args=[message.pk])
        with override_settings(RESEND_API_KEY="test"):
            self.client.post(url, form | {"address": "stranac@example.com"})
            self.assertEqual(mail.outbox, [])
            page = self.client.post(url, form | {"address": "druga@example.com"}, follow=True)
        self.assertContains(page, "Poruka je poslata.")
        [email] = mail.outbox
        self.assertEqual((email.to, email.body), (["druga@example.com"], "Molimo za odgovor."))
        # The answer finds the petition by its number.
        self.assertEqual(email.subject, f"Re: Predstavka: Škola (predstavka {self.petition.pk})")
        self.assertContains(self.client.get(self.page_url), "Molimo za odgovor.")

    def test_only_about_a_sent_petition(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)
        Petition.objects.update(sent_at=None)
        self.assertEqual(self.client.post(self.url).status_code, 404)
        self.assertFalse(Message.objects.exists())


class OnePetitionMigrationTests(TransactionTestCase):
    def migrate(self, name):
        executor = MigrationExecutor(connection)
        executor.migrate([("reports", name)])
        return executor.loader.project_state([("reports", name)]).apps

    def test_keeps_the_last_sent_petition(self):
        last = MigrationExecutor(connection).loader.graph.leaf_nodes("reports")[0][1]
        self.addCleanup(self.migrate, last)
        apps = self.migrate("0010_petitions_have_cases")
        both, drafts, free = (
            apps.get_model("reports", "Report").objects.create(building_name=name, issues=[], municipality="Bor")
            for name in ("both", "drafts", "free")
        )
        petitions = [
            apps.get_model("reports", "Petition").objects.create(text="Tekst", sent_at=sent_at)
            for sent_at in (timezone.now() - timedelta(days=1), timezone.now(), None, None)
        ]
        for petition in petitions:
            petition.reports.add(both)
        for petition in petitions[2:]:
            petition.reports.add(drafts)

        reports = self.migrate("0011_one_petition_for_a_report").get_model("reports", "Report").objects
        self.assertEqual(reports.get(pk=both.pk).petition_id, petitions[1].pk)
        self.assertEqual(reports.get(pk=drafts.pk).petition_id, petitions[3].pk)
        self.assertIsNone(reports.get(pk=free.pk).petition_id)


class UnopenedTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("admin"))

    def menu(self):
        """The numbers next to the pages in the menu: reports and messages."""
        context = self.client.get(reverse("admin:index"))
        return [int(number) for number in re.findall(r"Još nije otvoreno: (\d+)", context.content.decode())]

    def test_reports(self):
        fields = {"building_type": "school", "municipality": "Bor", "address": "Glavna 1", "issues": ["cracks"]}
        first, second = (Report.objects.create(building_name=name, **fields) for name in "AB")
        changelist = reverse("admin:reports_report_changelist")
        self.assertContains(self.client.get(changelist), 'class="unopened"', count=2)
        self.assertEqual(self.menu(), [2])

        page = self.client.get(reverse("admin:reports_report_change", args=[first.pk]))
        # Already without the one that is open.
        self.assertContains(page, "Još nije otvoreno: 1")
        unopened = self.client.get(changelist, {"unopened": "yes"}).context["cl"].result_list
        self.assertEqual(list(unopened), [second])
        self.client.get(reverse("admin:reports_report_change", args=[second.pk]))
        self.assertEqual(self.menu(), [])

    def test_messages_count_by_conversation(self):
        petition = Petition.objects.create(municipality="Bor", building="Škola", text="Tekst", sent_at=timezone.now())
        for _ in range(2):
            message = Message.objects.create(incoming=True, address="a@example.com", text="Da.", petition=petition)
        other = Message.objects.create(incoming=True, address="b@example.com", text="Ne.")
        make_answer(other)
        changelist = reverse("admin:reports_message_changelist")
        self.assertEqual(self.menu(), [2])
        self.assertContains(self.client.get(changelist), 'class="unopened"', count=2)

        self.client.get(reverse("admin:reports_message_change", args=[message.pk]))
        self.assertEqual(self.client.get(changelist, {"unopened": "yes"}).context["cl"].result_count, 1)
        self.client.get(reverse("admin:reports_message_change", args=[other.pk]))
        self.assertEqual(self.menu(), [])

        Message.objects.create(incoming=True, address="a@example.com", text="Opet.", petition=petition)
        self.assertEqual(self.menu(), [1])
        self.client.get(reverse("admin:reports_petition_change", args=[petition.pk]))
        self.assertEqual(self.menu(), [])


class ConversationListTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("admin"))
        self.url = reverse("admin:reports_message_changelist")
        self.petition = Petition.objects.create(municipality="Novi Sad", building="Škola", text="Tekst")
        self.first = self.message(text="Prva.", petition=self.petition)
        self.answer = self.message(incoming=False, text="Druga.", answers=self.first, petition=self.petition)
        Message.objects.filter(pk=self.answer.pk).update(sent_at=timezone.now())
        self.last = self.message(text="Treća.", petition=self.petition)
        self.unlinked = [self.message(text="Reklama."), self.message(text="Potvrda.")]

    def message(self, incoming=True, **fields):
        return Message.objects.create(incoming=incoming, address="a@example.com", **fields)

    def rows(self, **params):
        response = self.client.get(self.url, params)
        self.assertEqual(response.status_code, 200)
        return list(response.context["cl"].result_list)

    def test_has_one_row_for_each_conversation(self):
        self.assertEqual(self.rows(), [*reversed(self.unlinked), self.last])
        row = self.rows()[-1]
        self.assertEqual((row.message_count, row.draft_id), (3, None))
        url = reverse("admin:reports_petition_change", args=[self.petition.pk])
        response = self.client.get(self.url)
        self.assertContains(response, f'<a href="{url}">Predstavka {self.petition.pk}</a>', html=True)
        self.assertContains(response, "Nije izabrana", count=2)

    def test_another_petition_is_another_conversation(self):
        # The numbers of a petition and of an email can be the same.
        other = Petition.objects.create(pk=self.unlinked[0].pk, municipality="Bor", building="Bolnica", text="Tekst")
        self.message(text="Za bolnicu.", petition=other)
        self.assertEqual(len(self.rows()), 4)
        self.assertEqual(len(self.rows(municipality="bor")), 1)

    def test_shows_the_draft(self):
        draft = make_answer(self.first, "Nacrt.", automatic=True)
        [row] = self.rows(state="draft")
        self.assertEqual((row, row.message_count, row.draft_id), (self.last, 3, draft.pk))
        self.assertContains(self.client.get(self.url), "Automatski nacrt")
        self.assertEqual(self.rows(state="received"), self.unlinked[::-1])
        self.assertEqual(self.rows(state="unlinked"), self.unlinked[::-1])
        self.assertEqual(self.rows(state="sent"), [])

    def test_search_finds_any_message(self):
        self.assertEqual(self.rows(q="Prva"), [self.last])
        self.assertEqual(self.rows(q="Reklama"), [self.unlinked[0]])
        self.assertEqual(self.rows(q="nema"), [])

    def test_deletes_whole_conversations_that_were_shown(self):
        data = {"action": "delete_selected", "_selected_action": [self.last.pk]}
        response = self.client.post(self.url, data)
        for text in ("Prva", "Druga"):
            self.assertEqual(Message.objects.filter(text=f"{text}.").count(), 1)
        shown = [message.pk for message in response.context["queryset"]]
        self.assertCountEqual(shown, [self.first.pk, self.answer.pk, self.last.pk])

        # An email that has come in the meantime stays.
        self.client.post(self.url, {**data, "_selected_action": [self.first.pk, self.last.pk], "post": "yes"})
        self.assertCountEqual(Message.objects.all(), [self.answer, *self.unlinked])


class MunicipalitySearchTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("admin"))
        self.reports = {}
        for name in ("Bor", "Sombor", "Novi Sad", "Novi Bečej", "Aranđelovac", "Beograd: Zemun", "Beograd: Čukarica"):
            self.reports[name] = Report.objects.create(
                building_type="school", building_name="Škola", municipality=name, address="Glavna 1", issues=["cracks"]
            )

    def found(self, model="report", **params):
        response = self.client.get(reverse(f"admin:reports_{model}_changelist"), params)
        self.assertEqual(response.status_code, 200)
        return response.context["cl"].result_list

    def test_finds_reports(self):
        for written, expected in {
            "bor": {"Bor"},
            "novi": {"Novi Sad", "Novi Bečej"},
            "Novi Sad": {"Novi Sad"},
            " novi becej ": {"Novi Bečej"},
            "arandjelovac": {"Aranđelovac"},
            "arandelovac": {"Aranđelovac"},
            "Аранђеловац": {"Aranđelovac"},
            "beograd": {"Beograd: Zemun", "Beograd: Čukarica"},
            "cukarica": {"Beograd: Čukarica"},
            "niš": set(),
            "": set(self.reports),
        }.items():
            with self.subTest(written=written):
                found = {report.municipality for report in self.found(municipality=written)}
                self.assertEqual(found, expected)

    def test_offers_all_municipalities_and_shows_an_empty_table(self):
        for model in ("report", "petition", "message"):
            with self.subTest(model=model):
                url = reverse(f"admin:reports_{model}_changelist")
                response = self.client.get(url, {"municipality": "Čačak"})
                for name in MUNICIPALITIES:
                    self.assertContains(response, f'data-value="{name}"')
                self.assertContains(response, 'id="result_list"')
                self.assertContains(response, "Nema ničega za ovu pretragu.")

    def test_works_with_the_text_and_filters(self):
        Report.objects.filter(municipality="Novi Sad").update(building_name="Bolnica", status="reviewing")

        self.assertEqual(len(self.found(municipality="novi", q="bolnica")), 1)
        self.assertEqual(len(self.found(municipality="novi", status__exact="new")), 1)
        response = self.client.get(
            reverse("admin:reports_report_changelist"), {"municipality": "novi", "status__exact": "new"}
        )
        self.assertContains(response, '<input type="hidden" name="status__exact" value="new">', html=True)
        self.assertNotContains(response, '<input type="hidden" name="municipality" value="novi">', html=True)

    def test_finds_petitions_and_messages(self):
        for name in ("Bor", "Novi Sad"):
            petition = Petition.objects.create(municipality=name, building="Škola", text="Tekst")
            Message.objects.create(petition=petition, incoming=True, address="a@example.com", text=name)
        Message.objects.create(incoming=True, address="a@example.com", text="Bez predstavke")

        self.assertEqual([petition.municipality for petition in self.found("petition", municipality="bor")], ["Bor"])
        self.assertEqual([message.text for message in self.found("message", municipality="novi")], ["Novi Sad"])
        self.assertEqual(len(self.found("message")), 3)


class SimilarReportTests(SimpleTestCase):
    def test_finds_the_same_building(self):
        school = {"building_name": "OŠ „Đura Jakšić“", "municipality": "Beograd: Barajevo", "address": "Maršala Tita 5"}
        near = {"latitude": Decimal("44.58"), "longitude": Decimal("20.41")}
        cases = [
            ({"building_name": "Djura Jaksic"}, ["sličan naziv"]),
            ({"building_name": "ОШ Ђура Јакшић"}, ["sličan naziv"]),
            ({"building_name": "Osnovna škola"}, []),
            ({"address": "Marsala Tita 5, Barajevo"}, ["slična adresa"]),
            ({"address": "Barajevo"}, []),
            (near, ["blizu na mapi"]),
            ({"latitude": Decimal("44.59"), "longitude": Decimal("20.41")}, []),
        ]
        for fields, expected in cases:
            with self.subTest(fields):
                other = Report(
                    **{"building_name": "Vrtić", "municipality": "Beograd: Barajevo", "address": "-"} | fields
                )
                self.assertEqual(similarities(Report(**school, **near), other), expected)


class InspectionTests(SimpleTestCase):
    def test_every_municipality_has_an_inspection(self):
        for municipality in MUNICIPALITIES:
            with self.subTest(municipality):
                local = inspections_for(municipality)[0]
                self.assertTrue(local.page.startswith("http"))
                self.assertTrue(local.note)
        belgrade = inspections_for("Beograd: Zemun")[0]
        self.assertEqual(belgrade.name, "Građevinska inspekcija, Beograd")
        self.assertIn("servisnog centra", belgrade.note)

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


class MarkReadTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("admin"))

    def test_everything_or_the_chosen_rows_can_be_marked_as_read(self):
        reports = [
            Report.objects.create(
                building_type="school",
                building_name=f"Škola {number}",
                municipality="Novi Sad",
                address="Glavna 1",
                issues=["cracks"],
                description="Pukotina.",
            )
            for number in range(3)
        ]
        url = reverse("admin:reports_report_changelist")
        self.assertContains(self.client.get(url), "Označi sve kao pročitano")
        self.client.post(url, {"action": "mark_read", "_selected_action": [reports[0].pk]})
        self.assertEqual(Report.objects.filter(opened_at=None).count(), 2)
        # With the filter for what is new, the list starts over, without filters.
        data = {"action": "mark_read", "_selected_action": [reports[1].pk]}
        self.assertRedirects(self.client.post(f"{url}?unopened=yes&municipality=novi-sad", data), url)
        self.assertEqual(Report.objects.filter(opened_at=None).count(), 1)

        mark_all = reverse("admin:reports_report_mark_read")
        self.assertEqual(self.client.get(mark_all).status_code, 405)
        self.assertRedirects(self.client.post(mark_all), url)
        self.assertFalse(Report.objects.filter(opened_at=None).exists())
        self.assertNotContains(self.client.get(url), "Označi sve kao pročitano")

        # In the messages a row is a conversation: all its received emails count as read.
        received = Message.objects.create(incoming=True, address="a@b.example", subject="Pitanje", text="?")
        Message.objects.create(incoming=True, address="a@b.example", subject="Re: Pitanje", text="!", request=None)
        messages_url = reverse("admin:reports_message_changelist")
        self.assertContains(self.client.get(messages_url), "Označi sve kao pročitano")
        self.client.post(messages_url, {"action": "mark_read", "_selected_action": [received.pk]})
        self.assertEqual(Message.objects.filter(opened_at=None).count(), 1)
        self.client.post(reverse("admin:reports_message_mark_read"))
        self.assertFalse(Message.objects.filter(opened_at=None).exists())

        Notice.objects.create(source="test", text="Greška")
        self.client.post(reverse("admin:reports_notice_mark_read"))
        self.assertFalse(Notice.objects.filter(opened_at=None).exists())


class NoticeTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("admin"))
        self.url = reverse("admin:reports_notice_changelist")
        self.logger = logging.getLogger("reports.test")
        self.handler = NoticeHandler(level=logging.ERROR)
        self.logger.addHandler(self.handler)
        self.addCleanup(self.logger.removeHandler, self.handler)
        # Only through this handler, also where the settings add one, and without the log in the output of the tests.
        self.logger.propagate = False
        self.addCleanup(setattr, self.logger, "propagate", True)

    def test_errors_from_the_log_are_shown_under_settings(self):
        try:
            raise OSError("Resend ne odgovara")
        except OSError:
            for _ in range(2):
                self.logger.exception("Petition %s was not sent", 3)
        self.logger.warning("Samo upozorenje")
        self.handler.handle(logging.makeLogRecord({"name": "django.security.DisallowedHost", "msg": "Bad host"}))

        notice = Notice.objects.get()
        self.assertEqual((notice.source, notice.count), ("reports.test", 2))
        self.assertEqual(notice.text, "Petition 3 was not sent\nOSError: Resend ne odgovara")

        menu = self.client.get(reverse("admin:index"))
        self.assertContains(menu, "Podešavanja")
        self.assertContains(menu, 'title="Još nije otvoreno: 1"', count=2)
        self.assertContains(menu, reverse("admin:auth_user_changelist"))
        self.assertContains(menu, reverse("admin:password_change"))

        page = self.client.get(self.url)
        self.assertContains(page, "Petition 3 was not sent")
        self.assertContains(page, 'class="unopened"')
        self.assertNotContains(self.client.get(reverse("admin:index")), "Još nije otvoreno")
        # The same error after it was seen is new again.
        self.logger.error("Petition %s was not sent", 3)
        self.assertEqual(Notice.objects.count(), 2)
        self.assertEqual(self.client.get(reverse("admin:reports_notice_add")).status_code, 403)

    def test_backup_result_is_recorded(self):
        with patch.dict("os.environ", {"SERVICE_RESULT": "success"}):
            call_command("backup_result")
        with patch.dict("os.environ", {"SERVICE_RESULT": "exit-code", "EXIT_STATUS": "1"}):
            call_command("backup_result")

        done, failed = Notice.objects.order_by("pk")
        self.assertEqual(done.level, "info")
        # Only what needs a person is new in the menu.
        self.assertIsNotNone(done.opened_at)
        self.assertEqual(failed.level, "error")
        self.assertIn("nije uspela (exit-code, izlazni kod 1)", failed.text)
        self.assertIsNone(failed.opened_at)
