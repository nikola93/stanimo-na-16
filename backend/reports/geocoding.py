"""Finds where a typed address is, so that the map in the form can open there.

This uses Nominatim, the search of OpenStreetMap. Its public server is free, but has a strict policy:
https://operations.osmfoundation.org/policies/nominatim/
At most one request per second for the whole site, only a moderate number of users, no search while
the visitor is still typing, and cached results. For more traffic, set GEOCODER_URL to another server.
"""

import json
import logging
import math
import time
from hashlib import sha256
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.cache import cache

from .municipalities import MUNICIPALITIES

logger = logging.getLogger(__name__)

CACHE_SECONDS = 7 * 24 * 60 * 60
# Nominatim ranks places by size: below this are towns, villages and neighborhoods, from it on streets and houses.
STREET_RANK = 26


def find_address(address, municipality=""):
    """Returns the center and the bounds (south-west and north-east corners) of the address, or None if not found."""
    key = "geocoder:" + sha256(f"{municipality}|{address.casefold()}".encode()).hexdigest()
    cached = cache.get(key)
    if cached is not None:
        return cached or None
    if not wait_for_turn():
        return None
    try:
        area = search(address, municipality)
    except (OSError, ValueError, KeyError) as error:
        # Without the address, which does not belong in the logs.
        logger.warning("Address search failed: %s", type(error).__name__)
        return None
    cache.set(key, area or {}, CACHE_SECONDS)
    return area


def wait_for_turn():
    """Keeps to one request per second. With several workers this needs a cache that they share."""
    for _ in range(12):
        if cache.add("geocoder-turn", True, timeout=1):
            return True
        time.sleep(0.25)
    return False


def search(address, municipality):
    params = {"q": address, "format": "jsonv2", "countrycodes": "rs", "limit": 10}
    center = MUNICIPALITIES.get(municipality)
    if center:
        latitude, longitude = center
        # "Beograd: Zemun" is searched as Beograd, near the center of Zemun.
        params["q"] = f"{address}, {municipality.split(':')[0]}"
        params["viewbox"] = f"{longitude - 0.4},{latitude + 0.3},{longitude + 0.4},{latitude - 0.3}"
        params["bounded"] = 1

    request = Request(
        f"{settings.GEOCODER_URL}?{urlencode(params)}",
        headers={"User-Agent": settings.GEOCODER_USER_AGENT},
    )
    with urlopen(request, timeout=5) as response:
        place = choose(json.load(response), center)
    if place is None:
        return None
    south, north, west, east = (float(value) for value in place["boundingbox"])
    return {
        # Not always the middle of the bounds: for a village this is where the houses are.
        "center": [float(place["lat"]), float(place["lon"])],
        "bounds": [[south, west], [north, east]],
    }


def choose(places, center):
    if not places:
        return None
    # "Petrovaradin" also finds the buildings in it, but the visitor means the place itself.
    for place in places:
        if place["place_rank"] < STREET_RANK:
            return place
    if not center:
        return places[0]

    # Many villages have a street with the same name as the town, and the town is the likelier one.
    def distance(place):
        north = (float(place["lat"]) - center[0]) * 111
        east = (float(place["lon"]) - center[1]) * 111 * math.cos(math.radians(center[0]))
        return math.hypot(north, east)

    nearest = min(map(distance, places))
    return next(place for place in places if distance(place) <= nearest + 3)
