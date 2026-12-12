# Architecture — Neovim Latest Ubuntu `.deb`

**Document type:** Architecture (invariants and code map)
**Status:** Implemented

## Purpose

This file is a short architectural checklist for the repository. It records durable design decisions without repeating
procedural details from the workflows, scripts, or `docs/reproducibility.md`.

Use it to answer two questions quickly:

1. What are the main moving parts?
2. What must remain true as the project evolves?

## Minimal code map

- `Containerfile` — pinned Ubuntu build/test environment.
- `build.sh` — builds Neovim from upstream source into a `.deb` using upstream CMake/CPack.
- `test.sh` — verifies install, runtime, alternatives registration, and clean removal.
- `.github/workflows/build.yml` — stable detection, release planning, candidate orchestration, and publication.
- `.github/workflows/package.yml` — reusable lint, native architecture matrix, package verification, and artifacts.
- `.github/workflows/nightly.yml` — daily artifact-only builds from Neovim master using the reusable package workflow.
- `.github/actions/quality-gates/action.yml` — shared lint and policy checks used by stable and nightly builds.
- `.github/workflows/policy.yml` — lightweight repository-wide maintenance and documentation gate.
- `.github/workflows/codeql.yml`, `.github/workflows/check-author.yml` — security scanning and repository guardrails.
- `.github/dependabot.yml` — automated dependency updates for GitHub Actions.
- `.github/workflows/dependency-freshness.yml` — weekly action-freshness and token-readable release-configuration audit.
- `.github/workflows/stale-branches.yml` — weekly report-only inactive-branch monitor.
- `.github/workflows/dependabot-triage.yml` — weekly report-only Dependabot readiness classifier.
- `scripts/check-repository-settings.py` — token-readable label/variable checks in CI plus an administrator-local
  audit of release environments, branch protection, and immutable-release enforcement.
- `scripts/plan-release.py` — authenticated upstream resolution, published-release state planning, and manual
  packaging-rebuild selection.
- `scripts/package_revision.py` — next Debian revision selection and fail-closed draft/tag claim verification.
- `scripts/write-build-metadata.py` — deterministic per-architecture provenance metadata.
- `scripts/verify-release-candidate.py` — independent package/metadata binding and combined-checksum gate.
- `scripts/verify-published-release.py` — fixture-driven, read-only verification of public release assets, checksums,
  and tag target after publication.
- `scripts/install-package-docs.cmake` — Debian copyright and changelog files added during CPack staging.
- `scripts/check-lintian.sh`, `scripts/lintian-allowlist.txt` — package-policy regression baseline.
- `requirements-dev.txt`, `pyproject.toml` — pinned repository-validation tools and Python quality/type-checking policy;
  CI installs them with uv. The initial `ty` check is advisory while existing dynamic API-boundary diagnostics are
  eliminated.
- `docs/automation-identities.md` — current bot identities, permissions, trigger boundaries, and manual controls.
- `docs/` — implemented architecture, replayability guidance, automation boundaries, and curated reference material.
- `deps/` — source-of-truth dependency manifests for build and CI/container tooling.

## Architectural invariants

1. **Upstream alignment**
   - Stable releases are resolved from published upstream releases and built from the exact commit behind the tag.
   - Packaging uses upstream CMake/CPack flow, not a custom `debian/` packaging tree.
   - This repository does not replace or fork Neovim packaging logic; it wraps and automates the upstream flow.

2. **Ubuntu distro boundary**
   - Ubuntu builds do not mix Debian sid or other Debian suites into apt sources.
   - Build and runtime dependencies come from Ubuntu's own repositories inside the container.

3. **Canonical build environment**
   - The pinned Ubuntu container image is the canonical build and test environment.
   - Host-side builds are convenience only; CI/container results are authoritative.

4. **Explicit artifact paths**
   - CPack output must go to an explicit directory (`/output` in container, `output/` on host).
   - Each architecture fails fast if its expected `.deb` artifact is missing.
   - Releases created by the current pipeline require both packages, combined checksums, per-architecture build
     metadata, and SPDX SBOMs.

5. **Deterministic scripting**
   - `build.sh` and `test.sh` must remain ShellCheck-clean and avoid host-dependent behavior.
   - `Containerfile` must remain Hadolint-clean or document any justified exceptions.

6. **Verification gate**
   - No package is considered valid unless it passes the full `test.sh` checklist on its target architecture.
   - Minimum verification includes install, version check, headless smoke, health check, shared-library check,
     alternatives registration, and clean removal.

7. **Cross-architecture consistency**
   - Stable and nightly callers use one reusable package workflow; x86_64 and ARM64 use the same containerized logic.
   - Both channels resolve an exact upstream commit before invoking upstream build code.
   - Differences between architectures should be limited to target-ISA-specific build outputs.

8. **Package-policy regression control**
   - Project-owned CPack metadata, documentation, and stripping findings are fixed in the packaging layer.
   - Only reviewed upstream-content Lintian findings remain in the small allowlist; unlisted findings block.

9. **Security posture**
   - CI includes ShellCheck, Hadolint, CodeQL, and Dependabot.
   - CodeQL analyzes workflow changes on every pull request, including Dependabot updates; scheduled analysis remains
     the backstop for the default branch.
   - Security-related checks must not be bypassed by doc-only optimization rules.

10. **Scope boundary**
    - This repository is a convenience packaging pipeline for Ubuntu-targeted Neovim `.deb` releases.
    - It is not a Debian archive package, not a PPA replacement, and not a universal Linux packaging solution.

11. **Candidate-first publication**
    - A Git tag is not evidence that a package shipped; published GitHub Releases with their required assets are the
      release state authority.
    - Both architecture candidates must pass before a draft release or release tag is created.
    - Candidate metadata is independently matched to package hashes and build inputs before publication.
    - SPDX SBOMs are published and separately attested against their architecture-specific packages.
    - A draft with an unexpected or incomplete asset set is never published.
    - Stable releases publish automatically after all gates pass. The upstream comparison still classifies CMake, CPack,
      or bundled-dependency changes and records them in the plan summary, but does not gate publication.
    - Packaging-only rebuilds are a manual `main`-branch operation: the maintainer supplies a reason, and the planner
      proposes the next positive Debian revision. Typed `X.Y.Z-N` suffixes are rejected in manual mode.
    - A write-capable preflight checks draft and tag state before candidates build because GitHub hides drafts from the
      read-only planner. The release job checks again immediately before creating a draft; a rebuild resumes only its
      own run-marked draft and fails closed on every other claim.
    - Packaging-only publications follow the same automated publication policy after the same gates pass.
    - Routine `main` pushes do not start stable package builds; scheduled, manual, and emergency tag-triggered runs
      share one stable-release concurrency lane.
    - Routine release/nightly success creates no issue; release/nightly failures create a self-healing maintainer issue.
    - The post-publication verifier runs with read-only contents/attestation permissions; success reporting waits for it.
    - Dependency updates remain maintainer-reviewed and manually merged; GitHub native auto-merge is currently disabled.
      Branch cleanup is automatic after merge through GitHub's delete-after-merge setting.
    - Dependabot triage observes checks and paths but never mutates PRs or branches.
    - `main` requires the author-attribution, policy, and workflow-CodeQL checks; protections apply to administrators,
      reject force pushes, and reject deletion.

### Packaging-rebuild transition table

The workflow has one decision layer (the planner and `package_revision.py`) and one orchestration layer (the GitHub
workflow). The preflight reads state but does not create a draft; candidate-first publication remains intact.

| Trigger and observed state | Preflight result | Candidate/release behavior |
| --- | --- | --- |
| Scheduled, tag, or ordinary manual run | Preflight skipped | Candidate and release jobs follow the planner result. |
| Manual `main` rebuild; next revision has no release or tag | `create` | Build candidates; create a draft only after both architectures pass. |
| Manual `main` rebuild; head draft carries the current run marker | `resume` | Build candidates; resume only that draft after both architectures pass. |
| Draft owned by another run, published release, existing tag, or stale revision | Failure | Block candidate and release jobs; report a release failure. |
| Planner or preflight failure | Failure | Block candidate and release jobs; report a release failure. |

The package and release jobs use explicit `always()` conditions because a skipped preflight is normal for non-rebuild
runs; they still require the preflight to have succeeded or been skipped.

## Automation and maintainer boundaries

The repository automates repeatable build and evidence checks while reserving policy decisions and remediation for the
maintainer.

The regression suite runs with `python3 -m unittest discover -s tests -p 'test_*.py'` in the shared quality gate.

| Automated                                                                                                        | Manual maintainer action                                                                    |
| ---------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| 15-minute stable-release detection, exact source resolution, risk classification, and candidate builds on x86_64 and ARM64 | Review plan/risk notes when a release is flagged by packaging-critical changes      |
| Lint, Python quality, ShellCheck, Actionlint, Zizmor, Hadolint, YAML, dependency, regression, and package checks | Review and merge Dependabot pull requests; native auto-merge is disabled                    |
| Checksums, build metadata, SPDX SBOMs, attestations, and post-publication verification                           | Decide whether workflow, packaging, script, container, permission, or test changes are safe |
| Per-arch control/file invariant checks and previous-release package-diff warning reports                          | Review package-diff/risk-signal reports when upstream packaging changes are detected        |
| Non-blocking packaging-risk tracking issue when plan detects packaging-critical or unclassifiable upstream changes | Triage the packaging-risk tracking issue and adjust packaging/tests as needed                |
| Automatic stable-release publication after all gates pass                                                        | Investigate failed or ambiguous releases and apply remediation                              |
| Next-revision selection and pre-draft claim verification for packaging rebuilds                                  | Provide a human-readable rebuild reason for packaging-only rebuilds                         |
| Nightly artifact builds and failure/success issue maintenance                                                    | Review stale branches, superseded PRs, and repository-maintenance reports                   |
| CodeQL and author-attribution checks on pushes, pull requests, and scheduled runs                                | Respond to vulnerabilities and change release, target, architecture, or branch policies     |
| Dependabot proposals, action-freshness checks, settings audits, and stale-branch reports                         | Use and validate the emergency tag-based release path when required                         |
| Deletion of merged branches and protection against main deletion or force-pushes                                 | No manual action                                                                            |

The Dependabot classifier reports both dimensions when they apply: a sensitive-path update can also be marked
`waiting-for-checks` or `checks-failed`. The action-freshness monitor retries transient GitHub failures and records an
`unknown` result after exhaustion; it remains report-only and does not block releases.

## Design rationale

### Upstream CPack instead of a Debian packaging tree

Neovim ships and maintains CMake/CPack packaging configuration with its source. Reusing it keeps this project aligned
with upstream and avoids maintaining a parallel `debian/` tree or a CPack/debhelper hybrid. A full Debian packaging
layout should be reconsidered only if the project expands into an apt repository or distribution archive.

### Verification inside the target container

The generated package can require newer runtime libraries than the GitHub-hosted runner provides. Installing and
testing inside the same pinned Ubuntu container used for compilation verifies the package against its actual target
environment and prevents host-runner library skew. The host remains useful for orchestration, linting, and artifact
storage; it is not the canonical runtime-test environment.

### Lintian regression policy

This remains an upstream CPack convenience package rather than a Debian archive submission. The project corrects
metadata and documentation it owns, while legacy-encoding, parser-linkage, and manual-page-layout findings inherited
from upstream are reviewed by tag or, where appropriate, by tag and exact path. An unlisted finding fails the matrix and
requires either a fix or an explicit baseline decision.

### Candidate-first automation

Cross-repository release events are not delivered directly to this repository, so a 15-minute authenticated poll is the
smallest reliable detector. Detection, exact source resolution, package construction, verification, and publication
remain in one workflow graph. This avoids relying on a tag event created by an automation token and keeps the tested
artifacts attached to the release job that publishes them.

Publication uses the `release-auto` environment for automated stable releases. The workflow still keeps the
`release-reviewed` environment wiring available, but the planner currently marks publishable releases as
non-review (`requires_review=false`) so stable releases do not wait for approval.

## When to update this file

Update this file only when an architectural invariant changes, for example:

- The project stops using upstream CPack.
- The canonical build environment changes from the pinned Ubuntu container model.
- The verification gate changes materially.
- The project expands scope beyond Ubuntu-targeted convenience packaging.

For implementation details, see:

- [`docs/reproducibility.md`](reproducibility.md)
- [`docs/resources.md`](resources.md)
- [`RELEASING.md`](../RELEASING.md)
