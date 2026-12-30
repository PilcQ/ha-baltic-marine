# AGENTS.md

## Common rules (same in every PilcQ repo)

- Do not read the whole repository. Start with the files under "What to read first" and read more only when the task needs it.
- Search large files before reading them, and read only the relevant part.
- For bugs, find the cause first: read the failing code and every caller. For security reviews, read all related code.
- Make the smallest change that solves the task. No unrelated refactoring or new dependencies without asking.
- Run the tests before saying a change works. Say what you could not run.
- The repo is public: never commit secrets, private keys, tokens or personal data.
- Work on a branch and open a pull request. Do not push to `main`, tag or release without permission.
- Update `README.md` when behaviour, setup or files change.

## What to read first

Baltic Marine: Home Assistant integration for Baltic Sea vessel traffic, marine weather and sea data, with two dashboard cards.

1. `README.md` (only the sections the task needs)
2. `custom_components/baltic_marine/manifest.json`
3. `custom_components/baltic_marine/__init__.py`
4. `custom_components/baltic_marine/coordinator.py` (data flow)

## Where things are

- Paths below are in `custom_components/baltic_marine/` unless they start with a folder name.
- Data sources: `api/` (one module per provider)
- Coordinators: `coordinator.py`, `weather_coordinator.py`, `syke_coordinator.py`
- Entities: `sensor.py`, `binary_sensor.py`, `geo_location.py`; setup UI: `config_flow.py`
- Dashboard cards: `frontend/`
- Translations: `translations/` (change every language together); tests: `tests/`

## Test

```bash
pip install -r requirements_test.txt
ruff format --check .
pytest -q
```

## Do not break

- When tests pass on `main`, `.github/workflows/auto-release.yml` releases any manifest version that has no release yet. Change the version only when a release is wanted, with notes in `CHANGELOG.md`.
- Distribution is the Home Assistant Marketplace, not HACS. Once accepted to the Marketplace, the major version is at least 1.
- Releases are GitHub Releases with a downloadable file attached.
- `README.md` keeps its badges and, at the bottom, the support info with the Buy Me a Coffee (pilcq) link and badge.
