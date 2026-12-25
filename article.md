# Pin Sentry checks what changed between approval and deployment

[INSERT_COVER_IMAGE]

A release engineer approves a directory containing one dependency file. By deployment time, a lower bound has replaced the exact version and a new settings file has appeared. The build still starts. What evidence would justify letting it deploy?

Pin Sentry answers a narrow question. Given an approved inventory and a candidate text bundle, can the release process account for every file and satisfy two local content policies? The answer is a process exit code, accompanied by enough evidence to investigate without printing matched values.

## Reproduce the decision

The source and deployment files belong at https://github.com/D3FAULT-web/pin-sentry.

Use Python 3.12 in an isolated environment. From the project root, run the following commands.

```sh
python -m pip install --only-binary=:all: -r requirements.txt
python cli.py verify --simulate
python cli.py verify --simulate --json
```

[INSERT_CLI_DEMO.gif]

Both checks intentionally return 1. The simulator creates a temporary directory, approves an exact pin, relaxes it and adds a synthetic assignment. It then calls the same verifier used for a real release. The four findings represent two different kinds of evidence. The changed and added rules describe the inventory. The pin and secret rules explain why the contents deserve attention.

That distinction matters when a reviewer sees a legitimate dependency update. An exact upgrade can still change the approved bytes. A reviewer can accept that change after testing it. A floating requirement needs a policy decision as well.

## Establish an independent reference

Start with a reviewed export of the intended configuration, stored in a directory called input. Keep the virtual environment and repository metadata outside it.

```sh
python cli.py snapshot input baseline.json
python cli.py verify --root input --baseline baseline.json --workers 8 --json
```

Snapshot creation checks the content rules before opening a new destination exclusively. Store the resulting file in a separate approval system. A digest confirms equality with a reference. Anyone who controls both sides of that comparison can redefine what counts as approved.

To try the removal rule, use a disposable copy with two files. Remove one and verify again. The missing path still appears because comparison walks the union of approved and observed names. Removing the entire inventory produces an incomplete check. Reject both exit 1 and exit 2 in a deployment job. Treat only zero as permission to continue.

## Where concurrency helps

The inventory pass checks file types and sizes before scheduling work. A shared iterator feeds a bounded set of asyncio tasks. Each task hands a synchronous read, digest and line scan to a thread. The iterator advances on the event loop, so a slow file need not serialize unrelated reads. Sorting the result keys after completion makes the decision reproducible across worker counts.

More threads can increase storage contention. The regular expressions still consume CPU, and each worker needs space for decoded text. Start with one worker and compare against eight on the same immutable export before raising the limit. The tool accepts up to 32 workers. It retains only the first 200 findings in the final report while counting all rules within the input limits.

A read-only container mount protects against accidental writes from the scanner. A host process could still change the underlying directory between enumeration and opening a file. Publish a frozen snapshot and keep writers away for the entire scan. A polling monitor can miss a transient change between intervals. Run the CLI on the exact bundle being promoted.

## What a pin proves

Pin Sentry accepts a deliberately small subset of requirements syntax and flags repeated names after case and punctuation normalization. An exact package version still leaves a separate question about which distribution was installed. The [pip secure installation guide](https://pip.pypa.io/en/stable/topics/secure-installs/) explains hash checking and binary-only installation. Use those controls in the installer. A hash-bearing pip lockfile is outside this scanner’s simple pin profile.

The secret rule is also limited. It catches selected literal assignments and key headers. It cannot establish whether a string is usable. Investigate the relevant line privately and follow your credential response process if exposure is confirmed.

## Run the monitor

```sh
docker compose up -d
python cli.py status
```

Open http://127.0.0.1:8000. Confirm that the mode reads simulate, then filter the review queue by rule. The chart keeps the full distribution visible while the queue narrows. File numbers are temporary and avoid sending paths to a browser that loads third-party scripts. Use local CLI output for remediation.

Once the approved input directory and baseline exist, switch to the read-only mounts.

```sh
docker compose down
docker compose -f docker-compose.yml -f compose.live.yml up -d
```

Check that the mode now reads live. The service replaces its in-memory report after each scan. An unreadable reference replaces the previous decision with an error. If refresh stops, the last check time is the critical field. A reachable API alone says nothing about the release decision.

## Test the verifier itself

Run `python -m pytest -q` and `python render_visuals.py`. The tests compare single-worker and concurrent results, reject unsupported inputs and exercise both the JSON endpoint and the rendered panel. The GIF replays the actual synthetic CLI output.

The workflow uses a read-only token and pinned actions following [GitHub’s secure use guidance](https://docs.github.com/en/actions/reference/security/secure-use). A pull request triggers a trusted-base smoke test only. Push verification checks the integrated code, builds the container and asserts the expected blocking result. An intentionally blocked fixture is valuable precisely because a scanner that always returns success would fail this test.
