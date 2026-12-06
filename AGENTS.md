# Agent Guide

This repository builds and publishes native Neovim `.deb` packages for Ubuntu LTS. Use this file as a cold-start index; the linked documents are the source of truth.

## Read first

- [README.md](README.md) — project scope, install/verification, automation overview.
- [RELEASING.md](RELEASING.md) — release flow, manual rebuilds, troubleshooting, maintainer operations.
- [SECURITY.md](SECURITY.md) — security/release contract, provenance, supported versions, reporting.
- [docs/architecture.md](docs/architecture.md) — design rationale, invariants, and automation/human responsibility boundaries.

## Key entry points

- Workflows: [`.github/workflows/build.yml`](.github/workflows/build.yml), [`.github/workflows/package.yml`](.github/workflows/package.yml), [`.github/workflows/nightly.yml`](.github/workflows/nightly.yml).
- Build/package: [`Containerfile`](Containerfile), [`build.sh`](build.sh), [`test.sh`](test.sh), [`deps/`](deps/).
- Policy/verification logic: [`scripts/`](scripts/).
- Tests: [`tests/`](tests/).

## Working rules

- Stable releases auto-publish after gates pass; packaging-risk classification is reported as a non-blocking signal.
- Preserve existing local changes; do not use destructive git commands without explicit authorization.
- For Git/VCS operations, inspect real repo state first and follow repository delivery/CI rules.
- Keep commits human-authored per repository policy; do not add agent attribution trailers.

## Validation

```sh
python3 -m unittest discover -s tests -p 'test_*.py'
ruff check scripts tests
ruff format --check scripts tests
python3 scripts/check-yaml-syntax.py
python3 scripts/check-markdown-links.py
```
