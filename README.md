# Pin Sentry

[![CI](https://github.com/D3FAULT-web/pin-sentry/actions/workflows/ci.yml/badge.svg)](https://github.com/D3FAULT-web/pin-sentry/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue)
![MIT](https://img.shields.io/badge/license-MIT-teal)

A local release gate for small UTF-8 deployment bundles. Detect suspicious literal assignments, enforce a narrow Python dependency policy and compare every file with an independently reviewed SHA-256 inventory. No package installation or outbound lookup occurs during inspection.

![Terminal replay](cli_demo.gif)

## Quickstart

Use Python 3.12 in an activated virtual environment.

```sh
python -m pip install --only-binary=:all: -r requirements.txt
python -m pytest -q
python render_visuals.py
python cli.py verify --simulate --json
```

The simulation intentionally exits 1. A changed requirement and an added settings file generate four findings. For a real check, place reviewed release text files in input and protect the resulting baseline separately.

```sh
python cli.py snapshot input baseline.json
python cli.py verify --root input --baseline baseline.json --workers 8 --json
```

Snapshot refuses dirty inputs and existing destinations. Review each new release before creating a fresh policy. Never let a candidate build approve itself.

| Exit | Decision | Meaning |
|---|---|---|
| 0 | pass | All scoped checks completed cleanly |
| 1 | block | Review findings before deployment |
| 2 | error | Verification incomplete or arguments invalid |

## Self-host

Run Docker Desktop with Linux containers on Windows or Docker Engine with Compose on Linux.

```sh
docker compose up -d
python cli.py status
docker compose down
docker compose -f docker-compose.yml -f compose.live.yml up -d
```

The first deployment simulates. The second requires readable input and baseline.json. Visit http://127.0.0.1:8000 or GET /api/report. For a native demo run `python -m uvicorn app:app`. MODE defaults to simulate. Set MODE=live, INPUT and BASELINE to absolute paths for native monitoring. INTERVAL defaults to 15 seconds after each scan. The UI polls every five seconds. Health checks measure API availability only. Check the timestamp and decision separately. Use the synchronous CLI for CI enforcement.

## Data flow

```mermaid
flowchart TD
    A[Immutable release] --> B[Inventory and size checks]
    B --> C[Bounded worker pool]
    C --> D[Rules and digests]
    E[Protected baseline] --> F[Sorted comparison]
    D --> F
    F --> G[CLI exit and JSON]
    F --> H[In-memory report]
    H --> I[FastAPI and HTMX]
```

## Policy and boundaries

- Provide a stable, private, read-only directory. Never scan a concurrently writable tree. Enumeration and reads are separate operations. Reject links, junctions, special files, NUL bytes and invalid UTF-8. Limits are 10,000 entries, 1 MiB per file and baseline, 64 MiB of source, 1,000 rule hits per file and 200 displayed findings. Totals cover all accepted findings. Empty inputs fail closed.
- Each requirements.txt accepts blank lines, full-line comments and simple name==version pins with a numeric start and a version accepted by packaging. Duplicate normalized names within one file block. Includes, markers, extras, hashes and URLs are outside this profile. This is a policy check only. It cannot verify installed artifacts, transitive resolution or CVEs.
- Heuristics match selected assignment names with literal values of at least eight characters and common private key headers. False positives and missed secrets are possible. Never store credentials in file names. CLI JSON contains paths and line numbers. Line zero refers to the whole file. Restrict logs and baseline access.
- The dashboard has no authentication. Keep it on loopback. It masks paths and uses CDN scripts for styling, charts and refresh. Use the JSON API in disconnected environments. A restart clears the latest result.
- CI tests main on push and the selected trusted ref on manual dispatch. PR events run only a trusted base smoke test to avoid executing submitted code. They provide no evidence about the proposed changes. Review changes before integration.

See [the walkthrough](article.md) and [cover notes](COVER.md). MIT licensed.
