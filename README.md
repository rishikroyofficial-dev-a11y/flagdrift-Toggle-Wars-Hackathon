# flagdrift

**Find feature flags that differ between your Flagsmith environments, before they cause an incident.**

Built for Toggle Wars (Track 3: Build on Open Source Flagsmith).

## The problem

Feature flags are meant to make releases safer, but a flag that is ON in staging and OFF in production 
(or has a different remote-config value) is a classic source of "works on staging" bugs. Flagsmith's dashboard 
can compare environments, but it is a manual step: someone has to remember to open it before every release. 
flagdrift turns that check into something that runs by itself, in the terminal and in CI.

## What flagdrift does

- Connects to your **self-hosted Flagsmith** through its Admin API.
- Compares every flag across every environment in a project.
- Prints a table of flags whose enabled state or value differs.
- Exits with code `1` when drift is found, so it can **fail a CI job**.
- Offers `--json` output, `--env` to pick environments, `--ignore` for flags that are meant to
  differ, and `--ignore-values` to compare only ON/OFF.

## Why not just use Flagsmith's Compare page?

Flagsmith's dashboard has a Compare page, and it is the right tool for looking at two environments by hand. 
flagdrift covers what a page can't: it compares all environments in one table, runs in a terminal or CI without 
anyone opening a browser, exits non-zero when environments disagree so a pipeline can fail, and can post a Markdown 
report on pull requests.  

## How Flagsmith is used

Flagsmith is the whole data source. flagdrift reads environments, features and feature states
from a self-hosted Flagsmith instance via the Admin API:

| Purpose | Endpoint |
| --- | --- |
| List environments in a project | `GET /api/v1/environments/?project=<id>` |
| Map feature IDs to names | `GET /api/v1/projects/<id>/features/` |
| Read flag state per environment | `GET /api/v1/environments/<env_api_key>/featurestates/` |

Identity and segment overrides are skipped on purpose: flagdrift compares each environment's
default state.

## Setup

1. **Run Flagsmith locally**

   ```bash
   curl -o docker-compose.yml https://raw.githubusercontent.com/Flagsmith/flagsmith/main/docker-compose.yml
   docker compose -f docker-compose.yml up
   ```

   On Windows PowerShell, `curl` is an alias for a different command, so download the file with:

   ```powershell
   Invoke-WebRequest -Uri https://raw.githubusercontent.com/Flagsmith/flagsmith/main/docker-compose.yml -OutFile docker-compose.yml
   ```

   Open http://localhost:8000, create an account, a project, and at least two environments
   (for example `staging` and `production`). Create a few flags and give some of them different
   states in each environment.

2. **Create an Organisation API key** in the dashboard's organisation settings.

3. **Install flagdrift**

   ```bash
   python -m venv .venv && source .venv/bin/activate
   pip install -e ".[dev]"
   ```

4. **Run it**

   ```bash
   export FLAGSMITH_ADMIN_TOKEN=<your organisation api key>
   export FLAGSMITH_API_URL=http://localhost:8000/api/v1   # default
   flagdrift --project <project id>
   ```

   The project ID is the number in the dashboard URL (`/project/<id>/...`).

## Usage

```bash
flagdrift --project 1                          # compare all environments
flagdrift --project 1 --env staging --env production
flagdrift --project 1 --ignore debug_panel     # skip flags that should differ
flagdrift --project 1 --ignore-values          # only compare ON/OFF
flagdrift --project 1 --json                   # for scripts
```

Exit codes: `0` no drift, `1` drift found, `2` error (bad token, unreachable server, etc.).

### Use it in CI

```yaml
- run: pip install .
- run: flagdrift --project 1 --env staging --env production
  env:
    FLAGSMITH_ADMIN_TOKEN: ${{ secrets.FLAGSMITH_ADMIN_TOKEN }}
    FLAGSMITH_API_URL: https://flags.example.com/api/v1
```

## Tests

```bash
pytest
```

The comparison logic (`flagdrift/diff.py`) is pure Python with no network access, so it is fully unit tested.

## Project layout

```
flagdrift/
  client.py   Admin API client (pagination, auth, error handling)
  diff.py     drift detection logic
  cli.py      command line interface and table output
tests/        unit tests for the diff logic
examples/     GitHub actions workflow
docs/         screenshots used in this README
```

## Sample Output
<img width="902" height="207" alt="Screenshot 2026-11-26 204149" src="https://github.com/user-attachments/assets/60f0fae6-30d8-48d3-9ade-94f62ef14c6d" />
<img width="979" height="195" alt="Screenshot 2026-11-26 204212" src="https://github.com/user-attachments/assets/660bac24-f184-4479-a237-ccb3d3e69c72" />
<img width="718" height="37" alt="Screenshot 2026-11-26 204311" src="https://github.com/user-attachments/assets/90317fa2-286b-48e1-84ee-d6654258388a" />

