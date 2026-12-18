"""Location rules shared with migration 0009. Keep this version stable."""
import math
import unicodedata


def area_key(area):
    value = unicodedata.normalize("NFKC", area or "").casefold()
    return " ".join(value.split())


def coordinates(pin):
    lat, lng = pin["lat"], pin["lng"]
    if any(type(n) not in (int, float) for n in (lat, lng)):
        raise ValueError("Invalid coordinates")
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise ValueError("Invalid coordinates")
    return math.radians(lat), math.radians(lng)


def same_location(area, pin, other_area, other_pin):
    left, right = area_key(area), area_key(other_area)
    if left and right and left != right:
        return False
    if pin is None or other_pin is None:
        return bool(left and right)
    try:
        a, b = coordinates(pin)
        c, d = coordinates(other_pin)
    except (KeyError, ValueError, TypeError):
        return False
    # Compare haversines directly using the original (unrounded) pins.
    h = math.sin((a-c)/2)**2 + math.cos(a)*math.cos(c)*math.sin((b-d)/2)**2
    return h <= math.sin(100 / (2 * 6371000))**2
