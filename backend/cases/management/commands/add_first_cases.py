import json
from pathlib import Path

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction

from cases.models import Case, CaseEvent, CaseSource

FOLDER = Path(__file__).resolve().parents[2] / "first_cases"


class Command(BaseCommand):
    help = "Adds and publishes the cases that a new site starts with. Cases that already exist are not changed."

    def handle(self, *args, **options):
        for fields in json.loads((FOLDER / "cases.json").read_text(encoding="utf-8")):
            if Case.objects.filter(slug=fields["slug"]).exists():
                self.stdout.write(f"{fields['slug']}: already there")
                continue
            events, sources = fields.pop("events"), fields.pop("sources")
            fields["text"] = "\n".join(fields["text"])
            fields["demands"] = "\n".join(fields["demands"])
            image = fields.pop("image", None)
            if image:
                fields["image"] = ContentFile((FOLDER / image).read_bytes(), name=image)
            with transaction.atomic():
                case = Case.objects.create(**fields, is_published=True)
                CaseEvent.objects.bulk_create(CaseEvent(case=case, **event) for event in events)
                CaseSource.objects.bulk_create(CaseSource(case=case, **source) for source in sources)
            self.stdout.write(f"{case.slug}: added")
