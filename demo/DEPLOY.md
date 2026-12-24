# Host the MCP server on Google Cloud Run

This gives the server a public URL that anyone can add to an MCP client,
without a login. Cloud Run handles HTTPS and stops the server when nobody
uses it. The image holds only the gold tables (about 120 MB) and the semantic
model: no database, no pipeline and no raw data.

## You need

- A Google Cloud project with billing turned on.
- A GitHub token: fine-grained, with *Contents: Read-only* on `DirendAI/tarn`.
  It is used only to build the image and isn't stored in it.

## Deploy

Open [Cloud Shell](https://shell.cloud.google.com), which already has Docker
and `gcloud`, and run:

```bash
gcloud config set project <your project ID>
read -rs GITHUB_TOKEN && export GITHUB_TOKEN      # paste the token, then press Enter

git clone https://github.com/DirendAI/tarn-weather-demo.git && cd tarn-weather-demo
REGION=europe-west1
IMAGE=$REGION-docker.pkg.dev/$(gcloud config get-value project)/demo/weather-mcp

gcloud services enable run.googleapis.com artifactregistry.googleapis.com
gcloud artifacts repositories create demo --repository-format=docker --location=$REGION  # "already exists" is fine
gcloud auth configure-docker $REGION-docker.pkg.dev --quiet

docker build -f demo/Dockerfile --secret id=github_token,env=GITHUB_TOKEN -t $IMAGE .
docker push $IMAGE

gcloud run deploy weather-mcp --image $IMAGE --region $REGION \
  --no-invoker-iam-check --port 8000 --cpu 1 --memory 1Gi \
  --min-instances 0 --max-instances 1 --timeout 30 \
  --set-env-vars TARN_MCP_RATE_LIMIT=600,TARN_MCP_QUERY_TIMEOUT_S=10
```

The last command prints the service URL. The MCP address is that URL plus `/mcp`.

## Check it

Add the MCP address to Claude as a custom connector, without authentication,
and ask:

> How much warmer is New York than in the 1960s?

The answer should name the station (Central Park) and give annual means of
about 12.35 °C for the 1960s and 13.49 °C for the 2010s.

## What it costs

Cloud Run bills only while a request is running, and has a monthly free tier.
`--max-instances 1` limits the worst case to one instance busy all month. Set a
[budget alert](https://console.cloud.google.com/billing/budgets) to hear early.

## Later

- **Update:** `git pull`, then run the build, push and deploy commands again.
- **Take it offline:** `gcloud run services delete weather-mcp --region europe-west1`
