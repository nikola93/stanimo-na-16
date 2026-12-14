"""Building inspections that a report can be forwarded to."""

import json
from dataclasses import dataclass
from pathlib import Path

# Shared with the public site, see frontend/src/content/inspections.ts.
CONTACTS = json.loads(Path(__file__).with_name("inspections.json").read_text(encoding="utf-8"))

# Whose address it is. Most municipalities do not publish one for the inspection itself.
EMAIL_NOTES = {
    "inspection": "Adresa inspekcije.",
    "inspector": "Službena adresa građevinskog inspektora.",
    "head": "Službena adresa rukovodioca odeljenja u kom je inspekcija.",
    "department": "Adresa odeljenja u kom je inspekcija.",
    "service": "Adresa servisnog centra, koji prosleđuje predstavku građevinskoj inspekciji.",
    "general": "Opšta adresa, jer posebnu za inspekciju nismo našli.",
    "mayor": "Adresa predsednika opštine, jer drugu nismo našli.",
}
NO_EMAIL = "Imejl adresu nismo našli. Predstavku pošaljite poštom, preporučeno, ili je predajte na pisarnici."
UNCHECKED = "Zvanični sajt nismo uspeli da proverimo, pa adresu potražite na njemu."


@dataclass
class Inspection:
    key: str
    name: str
    page: str
    note: str
    email: str = ""
    phone: str = ""

    def __str__(self):
        return self.name


def inspection_places():
    """The places that have their own building inspection: every municipality, but Belgrade only once."""
    return sorted(CONTACTS["municipal"])


def place_of_address(address):
    """The place whose inspection uses the domain of this address, if only one does."""
    domain = address.rpartition("@")[2].lower()
    places = [
        place
        for place, contact in CONTACTS["municipal"].items()
        if contact.get("email", "").rpartition("@")[2].lower() == domain
    ]
    return places[0] if domain and len(places) == 1 else ""


def inspection_place(municipality):
    """The building inspection in Belgrade belongs to the city, not to its municipalities."""
    return "Beograd" if municipality.startswith("Beograd: ") else municipality


def inspections_for(municipality):
    """The inspections that can be competent for a building there, the most likely one first."""
    place = inspection_place(municipality)
    local = CONTACTS["municipal"][place]
    if local.get("email"):
        note = EMAIL_NOTES[local["kind"]]
    else:
        note = UNCHECKED if local.get("unchecked") else NO_EMAIL

    return [
        Inspection(
            key="municipal",
            name=f"Građevinska inspekcija, {place}",
            page=local["page"],
            note=note,
            email=local.get("email", ""),
            phone=local.get("phone") or local.get("generalPhone", ""),
        ),
        Inspection(key="republic", name="Republička građevinska inspekcija", **CONTACTS["republic"]),
        Inspection(key="province", name="Pokrajinska građevinska inspekcija", **CONTACTS["province"]),
    ]
