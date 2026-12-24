"""python demo/scripts/test_build_cities.py"""

from build_cities import match_station


def station(name: str, lat: float, first: int, last: int, recent_days: int = 1500) -> dict:
    return dict(
        station_id=name, lat=lat, lon=0.0, elevation_m=10.0,
        first_year=first, last_year=last, recent_days=recent_days if last >= 2021 else 0,
    )


def grid(*stations: dict) -> dict:
    cells: dict = {}
    for s in stations:
        cells.setdefault((int(s["lat"]), 0), []).append(s)
    return cells


def chosen(*stations: dict) -> str:
    return match_station(0.0, 0.0, grid(*stations))[0]["station_id"]


dead, near, far = station("dead", 0.0, 1850, 1950), station("near", 0.1, 1990, 2026), station("far", 0.8, 1900, 2026)
assert chosen(dead, near) == "near"  # a current station beats a longer dead one
assert chosen(dead, far) == "far"  # even 90 km away
assert chosen(dead) == "dead"  # but a dead one beats nothing
assert chosen(station("remote", 5.0, 1990, 2026)) == "remote"  # every city gets a station
# a nearby station with a handful of recent days loses to a real one further off
assert chosen(station("sparse", 0.0, 1900, 1950), station("patchy", 0.6, 1990, 2026, 100), far) == "far"
# a current station further off beats one that stopped a few years ago
assert chosen(station("stopped", 0.0, 1900, 2018), far) == "far"
# but not one so far off that the climate differs
assert chosen(station("stopped", 0.0, 1900, 2018), station("distant", 1.3, 1900, 2026)) == "stopped"
print("ok")
