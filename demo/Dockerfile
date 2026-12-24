# syntax=docker/dockerfile:1
# The public MCP server: the semantic model over the finished gold tables, no
# database and no pipeline. See DEPLOY.md. Build it from the repo's root:
#   docker build -f demo/Dockerfile .
# Tarn comes from the private DirendAI/tarn at TARN_REF; the token is a build
# secret, so it never lands in an image layer.
FROM python:3.13 AS build
ARG TARN_REF=main
RUN --mount=type=secret,id=github_token,env=GITHUB_TOKEN \
    git clone --quiet --depth 1 --branch "$TARN_REF" \
        "https://x-access-token:${GITHUB_TOKEN}@github.com/DirendAI/tarn.git" /tmp/tarn \
    && python -m venv /opt/tarn \
    && /opt/tarn/bin/pip install --no-cache-dir '/tmp/tarn[mcp]'

FROM python:3.13-slim
COPY --from=build /opt/tarn /opt/tarn
WORKDIR /demo
COPY config.yml ./
COPY catalog ./catalog
COPY semantic ./semantic
COPY demo/gold ./lake/gold
RUN useradd --system --home-dir /demo tarn && mkdir /state && chown tarn /state
# config.yml uses ${PWD}, which no shell sets here.
ENV PWD=/demo PATH=/opt/tarn/bin:$PATH TARN_STATE_PATH=/state/state.json
USER tarn
EXPOSE 8000
CMD ["tarn", "semantic", "mcp", "config.yml", "-t", "http", "--host", "0.0.0.0", "--port", "8000", "--public"]
