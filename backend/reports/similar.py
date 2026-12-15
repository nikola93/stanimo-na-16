"""Finds reports that may be about the same building. People write its name and address in many ways."""

import re

from cases.models import Case

from .inspections import inspection_place
from .models import Report

LETTERS = str.maketrans(
    dict(zip("абвгдезијклмнопрстћуфхцчш", "abvgdezijklmnoprstcufhccs", strict=True))
    | {"ђ": "dj", "ж": "z", "љ": "lj", "њ": "nj", "џ": "dz"}
    | {"č": "c", "ć": "c", "ž": "z", "š": "s", "đ": "dj"}
)
# These do not say which building it is.
COMMON_WORDS = set(
    "os osnovna ss srednja skola skole gimnazija vrtic predskolska ustanova fakultet dom zdravlja bolnica klinika "
    "ambulanta stanica autobuska zeleznicka opstina gradska sud posta most u na i kod kraj pored ulica ul broj br bb"
    .split()
)  # fmt: skip
# About 100 meters, in degrees of latitude and longitude in Serbia.
NEAR = (0.001, 0.0014)


def simplify(text):
    """For comparing names: without capital letters, diacritics, Cyrillic and punctuation."""
    # People write "đ" as "dj" or only "d".
    return " ".join(re.findall(r"\w+", text.lower().translate(LETTERS))).replace("dj", "d")


def words(text, ignored=()):
    return set(re.findall(r"\w+", text.lower().translate(LETTERS))) - COMMON_WORDS - set(ignored)


def same_words(first, second):
    """One of them may have more words, such as the place after the street."""
    return bool(first and second) and (first <= second or second <= first)


def similarities(report, other):
    reasons = []
    if report.case_id and report.case_id == other.case_id:
        reasons.append("isti slučaj")
    if same_words(words(report.building_name), words(other.building_name)):
        reasons.append("sličan naziv")
    places = words(f"{report.municipality} {other.municipality}")
    if same_words(words(report.address, places), words(other.address, places)):
        reasons.append("slična adresa")
    if report.latitude is not None and other.latitude is not None:
        distances = (abs(report.latitude - other.latitude), abs(report.longitude - other.longitude))
        if all(distance <= limit for distance, limit in zip(distances, NEAR, strict=True)):
            reasons.append("blizu na mapi")
    return reasons


def similar_reports(reports):
    """Other reports for the same inspection that look like these, as {report: reasons}."""
    if not reports:
        return {}
    place = inspection_place(reports[0].municipality)
    others = Report.objects.exclude(pk__in=[report.pk for report in reports]).exclude(status=Report.Status.REJECTED)
    found = {}
    for other in others.order_by("created_at"):
        if inspection_place(other.municipality) != place:
            continue
        reasons = [reason for report in reports for reason in similarities(report, other)]
        if reasons:
            found[other] = list(dict.fromkeys(reasons))
    return found


def similar_cases(report):
    """Cases in the same municipality whose title or place names the same building, also without any report yet.

    Such a case is often written by hand before the first report: "Stanica Prokop" for "Železnička stanica Beograd
    centar (Prokop)". The name of the place, such as Beograd, does not say which building it is.
    """
    places = words(report.municipality)
    name = words(report.building_name, places)
    return [
        case
        for case in Case.objects.filter(municipality=report.municipality).order_by("pk")
        if any(same_words(name, words(text, places)) for text in (case.title, case.place))
    ]
