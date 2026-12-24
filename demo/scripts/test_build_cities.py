"""python demo/scripts/test_build_cities.py"""

from build_cities import match_station


def station(name: str, lat: float, first: int, last: int) -> dict:
    return dict(station_id=name, lat=lat, lon=0.0, elevation_m=10.0, first_year=first, last_year=last)


def grid(*stations: dict) -> dict:
    cells: dict = {}
    for s in stations:
        cells.setdefault((int(s["lat"]), 0), []).append(s)
    return cells


def chosen(*stations: dict) -> str:
    return match_station(0.0, 0.0, grid(*stations))[0]["station_id"]


dead, near, far = station("dead", 0.0, 1850, 1950), station("near", 0.1, 1990, 2026), station("far", 1.0, 1900, 2026)
assert chosen(dead, near) == "near"  # a current station beats a longer dead one
assert chosen(dead, far) == "far"  # even 110 km away
assert chosen(dead) == "dead"  # but a dead one beats nothing
assert chosen(station("remote", 5.0, 1990, 2026)) == "remote"  # every city gets a station
print("ok")
