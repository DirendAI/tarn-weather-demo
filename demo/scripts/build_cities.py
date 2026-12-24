"""Match every city to one NOAA weather station: demo/data/cities.csv.

    uv run --with geonamescache --with duckdb --with s3fs python demo/scripts/build_cities.py

Cities: GeoNames, population 500+ (CC BY 4.0, through the geonamescache
package). Stations: GHCN-Daily, with both max and min temperature. A city gets
the best station within 50 km: recent data and a long record count for it,
distance and an unusual elevation (a mountain top next to a valley town)
against it. A station with real recent data (500+ days with a
high and a low since 2021) wins, even one up to 100 km away over a dead one next
door. A city with no station in range gets the nearest one and
`station_distance_km` says how far that is.
"""

import csv
import math
import statistics
import urllib.request
from datetime import date
from pathlib import Path

BUCKET = "https://noaa-ghcn-pds.s3.amazonaws.com"
MAX_KM = 50
MIN_YEARS = 5
FALLBACK_KM = 100  # further than this the station is a different climate (Taif for Jeddah)
# "current": enough days with both a high and a low in recent years to say something
RECENT_FROM, CURRENT_DAYS = 2021, 500
STALE_YEAR = 2015  # next best: stopped, but not long ago
RECENT = 2025  # a station that reported since then counts as still active


def lines(name: str) -> list[str]:
    with urllib.request.urlopen(f"{BUCKET}/{name}") as response:
        return response.read().decode("utf-8").splitlines()


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (
        math.sin((p2 - p1) / 2) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    )
    return 12742 * math.asin(math.sqrt(a))


def stations() -> list[dict]:
    spans: dict[str, dict[str, tuple[int, int]]] = {}
    for line in lines("ghcnd-inventory.txt"):
        element = line[31:35]
        if element in ("TMAX", "TMIN"):
            spans.setdefault(line[0:11], {})[element] = (int(line[36:40]), int(line[41:45]))
    found = []
    for line in lines("ghcnd-stations.txt"):
        span = spans.get(line[0:11], {})
        if len(span) != 2:
            continue
        first = max(span["TMAX"][0], span["TMIN"][0])
        last = min(span["TMAX"][1], span["TMIN"][1])
        if last - first + 1 < MIN_YEARS:
            continue
        found.append(
            {
                "station_id": line[0:11],
                "station_name": line[41:71].strip().title(),
                "lat": float(line[12:20]),
                "lon": float(line[21:30]),
                "elevation_m": float(line[31:37]),
                "first_year": first,
                "last_year": last,
            }
        )
    return found


def recent_days() -> dict[str, int]:
    """Days per station since RECENT_FROM that have a good high and a good low.

    The inventory only gives first and last year, not how much lies between, and
    some stations (Tokyo) still report lows but hardly any highs.
    """
    import duckdb
    import s3fs

    fs = s3fs.S3FileSystem(anon=True)
    files = [
        f"s3://{path}"
        for year in range(RECENT_FROM, date.today().year + 1)
        for element in ("TMAX", "TMIN")
        for path in fs.find(f"noaa-ghcn-pds/parquet/by_year/YEAR={year}/ELEMENT={element}")
    ]
    con = duckdb.connect()
    con.register_filesystem(fs)
    query = """select ID, count(*) from (
        select ID, DATE from read_parquet($1) where Q_FLAG is null
        group by ID, DATE having count(*) = 2
    ) group by ID"""
    return dict(con.execute(query, [files]).fetchall())


def best_station(lat: float, lon: float, nearby: list[dict]) -> tuple[dict, float] | None:
    """The best station within MAX_KM, or None."""
    in_range = [(s, distance_km(lat, lon, s["lat"], s["lon"])) for s in nearby]
    in_range = [(s, km) for s, km in in_range if km <= MAX_KM]
    if not in_range:
        return None
    # -999.9 marks an unknown elevation
    known = [s["elevation_m"] for s, _ in in_range if s["elevation_m"] > -900]
    typical = statistics.median(known) if known else 0.0

    def score(item: tuple[dict, float]) -> float:
        station, km = item
        years = min(station["last_year"] - station["first_year"] + 1, 80)
        recent = 60 if station["last_year"] >= RECENT else 0
        height = station["elevation_m"] if station["elevation_m"] > -900 else typical
        # between two current stations, the fuller recent record wins
        filled = station.get("recent_days", 0) / 20
        return years + recent + filled - 2 * km - abs(height - typical) / 10

    return max(in_range, key=score)


def cells(grid: dict, lat: float, lon: float, km: float) -> list[dict]:
    """Every station in the one-degree buckets that can lie within ``km``."""
    rows = math.ceil(km / 111)
    # longitude cells narrow towards the poles, so look further east and west
    widest = min(abs(lat) + rows, 89)
    reach = min(math.ceil(km / (111 * math.cos(math.radians(widest)))), 180)
    return [
        station
        for dy in range(-rows, rows + 1)
        for dx in range(-reach, min(reach + 1, 360 - reach))
        for station in grid.get((math.floor(lat) + dy, (math.floor(lon) + dx) % 360), [])
    ]


def nearest_station(lat: float, lon: float, grid: dict) -> tuple[dict, float]:
    """The closest station anywhere; a recent record is worth 50 km."""
    km = 4 * MAX_KM
    while True:
        found = [(s, distance_km(lat, lon, s["lat"], s["lon"])) for s in cells(grid, lat, lon, km)]
        found = [(s, d) for s, d in found if d <= km]
        if found:
            return min(found, key=lambda f: f[1] - (50 if f[0]["last_year"] >= RECENT else 0))
        km *= 2


def match_station(lat: float, lon: float, grid: dict) -> tuple[dict, float]:
    """The station that stands for a city, and its distance in km."""
    near = cells(grid, lat, lon, FALLBACK_KM)
    current = [s for s in near if s["recent_days"] >= CURRENT_DAYS]
    match = best_station(lat, lon, current)
    if match is None:
        # nothing current next door: a current station further off beats a stopped one
        further = [(s, distance_km(lat, lon, s["lat"], s["lon"])) for s in current]
        further = [f for f in further if f[1] <= FALLBACK_KM]
        match = min(further, key=lambda f: f[1], default=None)
    match = match or best_station(lat, lon, [s for s in near if s["last_year"] >= STALE_YEAR])
    return match or best_station(lat, lon, near) or nearest_station(lat, lon, grid)


def main() -> None:
    import geonamescache

    cache = geonamescache.GeonamesCache(min_city_population=500)
    countries = cache.get_countries()
    grid: dict[tuple[int, int], list[dict]] = {}
    days = recent_days()
    for station in stations():
        station["recent_days"] = days.get(station["station_id"], 0)
        cell = (math.floor(station["lat"]), math.floor(station["lon"]) % 360)
        grid.setdefault(cell, []).append(station)

    rows = []
    for city in cache.get_cities().values():
        lat, lon = city["latitude"], city["longitude"]
        match = match_station(lat, lon, grid)
        station, km = match
        rows.append(
            {
                "city_id": city["geonameid"],
                "city": city["name"],
                "country": countries.get(city["countrycode"], {}).get("name", city["countrycode"]),
                "region_code": city["admin1code"],
                "population": city["population"],
                "station_id": station["station_id"],
                "station_name": station["station_name"],
                "station_distance_km": round(km, 1),
                "first_year": station["first_year"],
                "last_year": station["last_year"],
            }
        )
    # 1 = the most populous city of that name, what a bare "Vienna" means
    seen: dict[str, int] = {}
    for row in sorted(rows, key=lambda r: -r["population"]):
        seen[row["city"]] = row["name_rank"] = seen.get(row["city"], 0) + 1
    rows.sort(key=lambda r: (r["country"], r["city"], r["city_id"]))
    out = Path(__file__).resolve().parent.parent / "data" / "cities.csv"
    out.parent.mkdir(exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    far = sum(r["station_distance_km"] > MAX_KM for r in rows)
    print(f"{len(rows)} cities ({far} further than {MAX_KM} km from their station), "
          f"{len({r['station_id'] for r in rows})} stations -> {out}")


if __name__ == "__main__":
    main()
