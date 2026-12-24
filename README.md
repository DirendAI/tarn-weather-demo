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

## Try it

The server is public and read-only. Add this URL to Claude as a custom
connector, or to any other MCP client:

```
https://weather-mcp-412531595979.europe-west1.run.app/mcp
```

With Claude Code:
`claude mcp add --transport http weather https://weather-mcp-412531595979.europe-west1.run.app/mcp`

**Built with Claude from this data:** [US city heat](https://claude.ai/artifact/5kBkdvFpCigvtX693VXb2C),
a dashboard of how 26 large US cities have warmed. It holds saved figures, so it
does not query the server live.

## What you can ask

- "How much warmer is New York than in the 1960s?"
- "What is July usually like in Ljubljana?"
- "What was the hottest day ever measured in Tokyo?"
- "Compare frost days in Vienna and London since 1950."

It has months, years and record days, not single-day values.

## How a city gets its temperature

Each city stands for one weather station. One that still reports (500+ days with
a high and a low since 2021) wins: the best within 50 km (long records
preferred, mountain tops penalised), otherwise the closest within 100 km. Only
then comes a station that has stopped. The answer names the station and its
distance.

| Cities | |
| --- | --- |
| All cities with 500+ people | 234,908 |
| Station within 25 km | 78,636 |
| Station within 50 km | 145,119 |
| Station more than 100 km away, so treat with care | 21,364 |

Some big cities have no recent data in NOAA's set at all, among them Cairo (ends
1957), Taipei (1989), Baghdad (2004) and Ho Chi Minh City (2012). Months can
also be recent while whole years are not, because yearly values need 330 days
and many stations in Asia and Africa report fewer.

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
