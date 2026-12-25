import tempfile
from datetime import timedelta
from io import BytesIO, StringIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import ExifTags, Image

from reports.models import Message, Petition, Report

from .correspondence import public_text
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

    def test_publishes_the_correspondence_without_private_data(self):
        def petition(days_ago):
            sent = Petition.objects.create(
                building="Stanica",
                municipality="Novi Sad",
                inspections=["municipal", "republic"],
                subject="Predstavka",
                text="Pukotina iznad ulaza. Odgovor na predstavke@bezbednagradnja.org.",
                sent_at=timezone.now() - timedelta(days=days_ago),
                sent_to=["gradjevinska@inspekcija.novisad.rs"],
            )
            Report.objects.create(
                building_type="transport",
                building_name="Stanica",
                municipality="Novi Sad",
                address="Bulevar 1",
                issues=["cracks"],
                description="Pukotina.",
                case=self.case,
                petition=sent,
            )
            return sent

        def received(petition, address, days_ago, text="Odgovor.", **fields):
            message = Message.objects.create(
                petition=petition,
                incoming=True,
                address=address,
                subject="Re: Predstavka",
                text=text,
                **{"sender_checked": True, **fields},
            )
            Message.objects.filter(pk=message.pk).update(created_at=timezone.now() - timedelta(days=days_ago))

        answered = petition(days_ago=40)
        received(answered, "pisarnica@inspekcija.novisad.rs", 39, is_receipt=True)
        received(answered, "neko@example.org", 38)
        # From the right domain, but nothing proves that it really sent it.
        received(answered, "inspektor@inspekcija.novisad.rs", 37, text="Lažni odgovor.", sender_checked=False)
        received(
            answered,
            "inspektor@inspekcija.novisad.rs",
            20,
            text="Poštovani Nikola Jovanoviću,\n"
            "inspektor Marković je izašao na teren 12.12.2026. u predmetu 351-12/2026, "
            "u OŠ „Vuk Karadžić“ u Novom Sadu.\n"
            "Pozovite 021/123-4567 ili +381 64 123 4567, JMBG 0101990800001.\n"
            "S poštovanjem,\nJelena Ristovski\nGradska uprava\n"
            "\nOn Mon, 1 Dec 2026, Stanimo na 16 <predstavke@bezbednagradnja.org> wrote:\n> Tajni citat.",
        )
        received(answered, "inspektor@inspekcija.novisad.rs", 10, text="Sakriveno.")
        overdue = petition(days_ago=31)
        received(overdue, "pisarnica@inspekcija.novisad.rs", 30, is_receipt=True)
        petition(days_ago=2)
        Petition.objects.create(building="Nacrt", municipality="Novi Sad", text="Nije poslata.")

        petitions = self.client.get(self.url).json()[0]["petitions"]
        self.assertEqual([item["status"] for item in petitions], ["answered", "overdue", "waiting"])
        first = petitions[0]
        self.assertEqual(first["to"], ["Građevinska inspekcija, Novi Sad", "Republička građevinska inspekcija"])
        today = timezone.localdate()
        self.assertEqual(first["deadline"], str(today - timedelta(days=10)))
        self.assertEqual(first["answered_on"], str(today - timedelta(days=20)))

        self.login()
        hidden = Message.objects.get(text="Sakriveno.")
        hide = reverse("admin:reports_message_publish", args=[hidden.pk])
        self.assertRedirects(
            self.client.post(hide, {"hide": "1"}), reverse("admin:reports_petition_change", args=[answered.pk])
        )
        page = self.client.get(reverse("admin:reports_petition_change", args=[answered.pk]))
        self.assertContains(page, "Sakrij tekst", count=3)
        self.assertContains(page, "Ponovo objavi tekst", count=1)

        url = reverse("case-correspondence", args=["stanica"])
        messages = self.client.get(url).json()["petitions"][0]["messages"]
        self.assertEqual([item["kind"] for item in messages], ["petition", "receipt", "answer", "answer"])
        self.assertEqual(messages[0]["address"], "inspekcija.novisad.rs")
        self.assertEqual(messages[0]["text"], "Pukotina iznad ulaza. Odgovor na [adresa uklonjena].")
        self.assertEqual(
            messages[2]["text"],
            "Poštovani [ime uklonjeno],\n"
            "inspektor [ime uklonjeno] je izašao na teren 12.12.2026. u predmetu 351-12/2026, "
            "u OŠ „Vuk Karadžić“ u Novom Sadu.\n"
            "Pozovite [telefon uklonjen] ili [telefon uklonjen], JMBG [broj uklonjen].\n"
            "S poštovanjem,\n[potpis uklonjen]",
        )
        self.assertEqual(messages[3]["text"], "")
        self.assertNotIn("neko@", str(messages))
        self.assertNotIn("Lažni", str(messages))

        Case.objects.filter(pk=self.case.pk).update(is_published=False)
        self.assertEqual(self.client.get(url).status_code, 404)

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


class PublicTextTests(SimpleTestCase):
    def test_removes_names_that_only_the_words_around_them_give_away(self):
        self.assertEqual(
            public_text(
                "Inženjer Edin Drljo rekao je da je pukao asfalt, a inženjer Danijel Dašić da je reč o sleganju. "
                "Po Drlji, treba proveriti konstrukciju. Poštovani gospodine Kovač, dipl.inž.građ. Agneš Tot "
                "dolazi sutra. Kovaču smo pisali i ranije.\n"
                "Direktor Infrastrukture železnice Srbije nije odgovorio. Nova ekonomija je pitala Institut IMS. "
                "Pokret Kreni-promeni traži nadzor u ulici Kneza Miloša i u OŠ „Edin Drljo“."
            ),
            "Inženjer [ime uklonjeno] rekao je da je pukao asfalt, a inženjer [ime uklonjeno] da je reč o sleganju. "
            "Po [ime uklonjeno], treba proveriti konstrukciju. Poštovani gospodine [ime uklonjeno], dipl.inž.građ. "
            "[ime uklonjeno] dolazi sutra. [ime uklonjeno] smo pisali i ranije.\n"
            "Direktor Infrastrukture železnice Srbije nije odgovorio. Nova ekonomija je pitala Institut IMS. "
            "Pokret Kreni-promeni traži nadzor u ulici Kneza Miloša i u OŠ „Edin Drljo“.",
        )

    def test_keeps_web_addresses_as_they_are(self):
        link = "https://primer.rs/vesti/2131540794548830390"
        self.assertEqual(
            public_text(f"Izvor: {link}\nJMBG 0101990800001, telefon 064 123 4567, www.primer.rs/0641234567."),
            f"Izvor: {link}\nJMBG [broj uklonjen], telefon [telefon uklonjen], www.primer.rs/0641234567.",
        )

    def test_removes_names_in_capitals_under_an_official_letter(self):
        self.assertEqual(
            public_text(
                "REPUBLIKA SRBIJA\nGRADSKA UPRAVA GRADA BEOGRADA\nPredmet: OŠ VUK KARADŽIĆ, ULICA NIKOLE PAŠIĆA\n"
                "Izlazak na teren je zakazan.\n\nGRAĐEVINSKI INSPEKTOR\nMARKO PETROVIĆ\nНАЧЕЛНИК\nМИЛАН ЈОВАНОВИЋ\n"
                "Inženjer EDIN DRLJO je bio prisutan, a Drljo je potpisao zapisnik."
            ),
            "REPUBLIKA SRBIJA\nGRADSKA UPRAVA GRADA BEOGRADA\nPredmet: OŠ VUK KARADŽIĆ, ULICA NIKOLE PAŠIĆA\n"
            "Izlazak na teren je zakazan.\n\nGRAĐEVINSKI INSPEKTOR\n[ime uklonjeno]\nНАЧЕЛНИК\n[ime uklonjeno]\n"
            "Inženjer [ime uklonjeno] je bio prisutan, a [ime uklonjeno] je potpisao zapisnik.",
        )

    def test_removes_links_to_social_networks(self):
        self.assertEqual(
            public_text(
                "Izvor: https://x.com/marko_primer/status/123?s=20, i (www.facebook.com/marko.primer).\n"
                "Takođe https://www.netflix.com/a i https://primer.rs/x.com-vest"
            ),
            "Izvor: [link uklonjen], i ([link uklonjen]).\n"
            "Takođe https://www.netflix.com/a i https://primer.rs/x.com-vest",
        )

    def test_removes_whole_names_from_a_table(self):
        self.assertEqual(
            public_text(
                "Марко Петић Коларов\tГрађевински инспектор\nРадоица Петровић\tИнспектор\n"
                "Petrović Marko\tNačelnik\nМарко Петић\tГрађевински инспектор"
            ),
            "[ime uklonjeno] Грађевински инспектор\n[ime uklonjeno] Инспектор\n"
            "[ime uklonjeno] Načelnik\n[ime uklonjeno] Грађевински инспектор",
        )

    def test_keeps_a_case_number_that_looks_like_a_phone_number(self):
        self.assertEqual(
            public_text("Broj: XIV-012-345/26, telefon 021/123-4567, tel. 064-123-4567"),
            "Broj: XIV-012-345/26, telefon [telefon uklonjen], tel. [telefon uklonjen]",
        )

    def test_signature_after_sa_postovanjem_is_removed(self):
        self.assertEqual(
            public_text("Predmet je zaveden.\nSa poštovanjem,\nOdsek za građevinsku inspekciju\n011/123-4567"),
            "Predmet je zaveden.\nSa poštovanjem,\n[potpis uklonjen]",
        )
