# How warm is your city?

Temperatures for **234,908 cities**, from [NOAA's daily weather station
records](https://registry.opendata.aws/noaa-ghcn/) (GHCN-Daily, a public
dataset of over 3 billion rows), served to AI agents over MCP. Built with Tarn
as YAML files you can read and review.

**The whole project is these three:**

| | What it is | Start with |
| --- | --- | --- |
| [`config.yml`](config.yml) | Where the data comes from and where it goes. NOAA's files are read in place from S3, not copied | `sources` and `pipelines` |
| [`catalog/`](catalog) | 6 dbt models, one YAML file each with its SQL | [`fct_station_month`](catalog/gold/fct_station_month.yml) |
| [`semantic/`](semantic) | Metrics agents can query, as an [Apache Ossie](https://github.com/apache/ossie) semantic model with tests | [`temperature.yml`](semantic/temperature.yml) |

Everything else is in [`demo/`](demo): the city list builder, the finished
tables and the server setup.

```mermaid
flowchart LR
  s3["NOAA GHCN-Daily<br>public S3 bucket"] -->|linked in place| silver["Silver<br>station-months"]
  cities["GeoNames cities<br>+ nearest station"] --> silver
  silver -->|dbt| gold["Gold<br>cities, months, years"]
  gold --> mcp["Tarn MCP server<br>read-only, no SQL"] --> agent["Claude or another MCP client"]
```

## What you can ask

- "How much warmer is New York than in the 1960s?"
- "What is July usually like in Ljubljana?"
- "What was the hottest day ever measured in Tokyo?"
- "Compare frost days in Vienna and London since 1950."

It has months, years and record days, not single-day values.

## How a city gets its temperature

Each city stands for one weather station: the best one within 50 km (recent and
long records preferred, mountain tops penalised), otherwise the nearest one.
The answer names the station and its distance.

| Cities | |
| --- | --- |
| All cities with 500+ people | 234,908 |
| Station within 25 km | 95,064 |
| Station within 50 km | 161,794 |
| Station more than 100 km away, so treat with care | 21,206 |
| Station stopped reporting before 2000 | 2,684 |

Station records are not official city records, and coverage is thin in parts of
Africa and Asia.

## Run it

Tarn is closed source for now, so this needs a Tarn license key. No AWS
account. Run every command from the folder with `config.yml`.

```bash
uv run --with geonamescache python demo/scripts/build_cities.py   # -> demo/data/cities.csv
cp /path/to/license.key .
tarn run-layers config.yml             # bronze, silver, gold: reads ~3 GB from S3, a few minutes
tarn semantic test                     # 4 passed
tarn semantic mcp --name temperature --print-config > .mcp.json   # then start `claude` here
```

[`demo/DEPLOY.md`](demo/DEPLOY.md) shows how to host the MCP server on Google
Cloud Run.

## Data and credits

- Weather: NOAA National Centers for Environmental Information, GHCN-Daily.
- Cities: [GeoNames](https://www.geonames.org/), CC BY 4.0, via the
  `geonamescache` package.
