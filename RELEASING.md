# Release and Operations Guide

This repository packages the latest **stable Neovim release** for the current Ubuntu LTS target. Neovim itself does
not define an LTS channel; `master`/nightly and stable releases are handled separately.

## Stable-release policy

The 15-minute stable workflow is candidate-first:

1. Resolve GitHub's latest published upstream Neovim release.
2. Resolve its tag to an exact upstream commit SHA.
3. Compare it with this repository's published GitHub Releases and required assets.
4. Build and verify x86_64 and ARM64 packages from that exact commit.
5. Create a draft release, attach packages, checksums, build metadata, and SPDX SBOMs, attest both packages, then
   publish.

Routine pushes to `main` do not run this workflow. This keeps repository maintenance from occupying the stable-release
concurrency lane; only scheduled runs, manual dispatches, and emergency release-tag pushes can compile or publish a
stable package.

Every stable release publishes automatically after all gates pass. The upstream comparison still classifies CMake,
CPack, or bundled-dependency changes and records them in the plan summary, but it does not require maintainer
approval. Routine detections do not open issues; failures create or update a `new-release` issue and a later successful
run closes it.

The published GitHub Release—not a Git tag—is the source of truth for whether a version shipped. Repository-level
immutable-release enforcement protects releases published after the setting was enabled. The legacy `v0.12.5` release
predates that enforcement and is not retroactively immutable.

## Normal operation

No maintainer action is required for a stable release. Monitor the
[`Build and release stable Neovim`](https://github.com/CodeSigils/neovim-latest-ubuntu/actions/workflows/build.yml)
workflow only when it reports a failure.

If an upstream packaging-risk change is reported in the plan summary, review the release notes and build metadata after
publication (or rerun with `publish` disabled first if you want a candidate-only check).

The release job resumes an existing draft release safely, which makes asset-upload failures retryable without moving or
reusing a published tag.

## Manual builds and recovery

Run the stable workflow from the Actions tab with:

- `version`: an upstream stable version without `v`; empty means latest.
- `publish`: leave disabled for an artifact-only candidate build; enable it to publish after verification.
- `rebuild_reason`: a human-readable reason for a packaging-only rebuild; leave empty for a normal upstream release.

Manual publication follows the same automated publication policy as scheduled publication. Pre-releases and nightly
versions are intentionally rejected by the stable release planner.

### Packaging-only rebuilds

Use `rebuild_reason` when the upstream version is unchanged but this repository's packaging must be rebuilt. Leave
`version` empty, enter the reason, and choose whether to publish. The read-only planner resolves the latest upstream
stable release and proposes the next positive Debian revision (`X.Y.Z-N`). A write-capable preflight then checks draft
and tag state before candidate builds; it refuses a revision owned by another run rather than silently selecting around
it. Do not calculate or type the suffix yourself; a manual `version` containing a suffix is rejected. Manual stable
dispatches must run from `main`.

Publishing rebuilds follow the same automated publication policy after the same gates pass. The reason appears in the
workflow summary and generated release notes. Immediately before creating the draft, the release job re-reads release
state with write access, which is required because GitHub hides drafts from read-only tokens, and refuses the run if
the revision was claimed by another run, published, or tagged meanwhile. A failed run can be retried with "Re-run
failed jobs" to resume its own draft; a draft owned by a different run is never overwritten. Delete an abandoned draft
only after deciding not to resume that run.

Tag pushes matching `v*` remain supported as an emergency compatibility path. Before using that path, run:

```bash
scripts/check-release-readiness.sh X.Y.Z
git tag vX.Y.Z
git push origin vX.Y.Z
```

Candidate-first scheduled or manual publication is preferred because it creates the tag only after both packages pass.

### Regression dispatch after release-flow changes

After changing the stable workflow, planner, revision selector, or publication verifier, dispatch the workflow from
`main` with `publish` unchecked and inspect the plan plus both candidate jobs. This exercises the production workflow
without publishing a release. For a packaging-rebuild preflight change, provide a real `rebuild_reason` and still leave
`publish` unchecked; confirm the preflight passes before candidates run and that the release job remains skipped.

Do not use a branch dispatch as a substitute: manual stable runs intentionally reject every ref except `main`.

## Release verification

A complete release contains:

- `nvim-linux-x86_64.deb`
- `nvim-linux-arm64.deb`
- `SHA256SUMS`
- `BUILD-METADATA-amd64.json`
- `BUILD-METADATA-arm64.json`
- `SBOM-amd64.spdx.json`
- `SBOM-arm64.spdx.json`

Verify a downloaded package:

```bash
sha256sum --ignore-missing -c SHA256SUMS
gh attestation verify nvim-linux-x86_64.deb \
  -R CodeSigils/neovim-latest-ubuntu
gh attestation verify nvim-linux-x86_64.deb \
  -R CodeSigils/neovim-latest-ubuntu \
  --predicate-type https://spdx.dev/Document/v2.3
dpkg-deb -f nvim-linux-x86_64.deb Version Architecture
```

Each metadata document records the upstream ref and exact commit, packaging repository commit, target Ubuntu image
digest, Debian architecture, package version, and package SHA256. Publication independently verifies all of those
bindings and refuses draft releases containing missing or unexpected assets. The SBOM attestation independently binds
each SPDX inventory to the corresponding architecture package.

After publication, the read-only `verify-published` job downloads the public assets to a clean runner and checks the
exact inventory, checksums, tag target, and both attestation types. It retries transient asset propagation, then opens
or updates the existing failure issue if the remote contract is not met. It never mutates a published release, and the
workflow reports success only after this check passes.

## Package gates

The reusable package workflow applies the same architecture matrix and verification to stable and nightly builds:

- Shared ShellCheck, Hadolint, dependency-consistency, YAML, actionlint, and regression-test gates
- Native x86_64 and ARM64 builds
- Exact Debian architecture and filename checks
- Independent package/runtime version expectations
- Install, headless runtime, shared-library, alternatives, and removal tests
- Per-architecture checksums, build metadata, and SPDX SBOMs

Stable packages use `CMAKE_BUILD_TYPE=Release`, a commit-derived `SOURCE_DATE_EPOCH`, and stripping for executables and
generated parser libraries; nightlies use `RelWithDebInfo` and retain diagnostic symbols. Stable builds also run
Lintian. Project-owned packaging findings are fixed; reviewed upstream-content exceptions are explained in
`scripts/lintian-allowlist.txt`. Entries may allow a tag globally or a tag for one exact path. Unlisted findings fail
the build, including the same tag on a different path when only a path-specific exception exists.

## Routine maintenance

| Change                        | Source of truth                                                      | Required validation                                                |
| ----------------------------- | -------------------------------------------------------------------- | ------------------------------------------------------------------ |
| Ubuntu target or image digest | Repository variables plus `Containerfile` and workflow fallbacks     | Both native package jobs, repository-settings audit, docs review   |
| Hosted runner label           | `RUNNER_X86_64` / `RUNNER_AARCH64` repository variables              | Native package matrix                                              |
| GitHub Action                 | Full SHA in the workflow; Dependabot proposes updates                | Policy, CodeQL, and native matrix when packaging logic changes     |
| Python validation tool        | Exact version in `requirements-dev.txt`                              | Policy workflow                                                    |
| Lintian baseline              | `scripts/lintian-allowlist.txt` with a reason for each reviewed exception | Both stable architectures; never add an exception solely to make CI green |
| Release asset contract        | Planner, package workflow, release workflow, and tests               | Full stable candidate build                                        |

The weekly repository-maintenance workflow reports action freshness and checks token-readable labels and Actions
variables. Branch protection, release-environment protection, and immutable-release enforcement require an
administrator-authenticated local audit with `scripts/check-repository-settings.py`; the workflow intentionally does
not carry an administration-capable token. It retries transient GitHub failures, reports freshness as `unknown` when
verification remains unavailable, and does not mutate repository variables or merge dependency updates. For an Ubuntu
image refresh, verify that the selected digest is a multi-architecture manifest containing both amd64 and arm64 before
updating the three public fallbacks and remote variables together.

## Nightly builds

The nightly workflow resolves the current Neovim `master` commit, builds that exact SHA, and uploads 30-day workflow
artifacts. Nightlies never create GitHub Releases. A single self-healing `nightly` issue is opened only while scheduled
builds are failing.

## Validate repository changes

The policy workflow is authoritative. To run its Python and workflow-security checks locally:

```bash
python3 -m venv .venv
. .venv/bin/activate
uv pip install --requirement requirements-dev.txt
ruff check scripts tests
ruff format --check scripts tests
ruff check --select C901 --config 'lint.mccabe.max-complexity=9' \
  scripts/github_api.py scripts/package_revision.py scripts/plan-release.py \
  scripts/release_metadata.py scripts/verify-published-release.py
python -m unittest discover -s tests -p 'test_*.py'
zizmor --offline --min-severity medium --min-confidence medium .
shellcheck build.sh test.sh scripts/*.sh .githooks/prepare-commit-msg
python3 scripts/check-dependencies.py
python3 scripts/check-yaml-syntax.py
python3 scripts/check-markdown-links.py
```

CI additionally runs Actionlint and Hadolint from pinned tools, and `scripts/check-yaml-syntax.py` is a required gate
rather than a convenience: Dependabot edits workflow files frequently, so a malformed workflow is the most likely
local-only failure. The weekly repository-maintenance workflow audits token-readable labels, Actions variables, and
action freshness rather than coupling every local code check to GitHub API availability. Running
`scripts/check-repository-settings.py` locally with an authenticated maintainer session additionally verifies release
environments, main protection, and immutable-release enforcement.

## Troubleshooting

### Stable workflow says the release already exists

The planner found a published release satisfying the asset contract, so it correctly skipped the expensive build. The
legacy `v0.12.5` release has an explicit historical core-asset contract; all newer releases require metadata and SBOMs
too. For a packaging-only change, dispatch the workflow with `rebuild_reason` and let the planner select the next
revision; do not enter a suffix manually or mutate a published release.

### Release job is waiting

Stable releases are configured to auto-publish (`release-auto`). If a release job is waiting, check the run's
environment/approval state in GitHub Actions and the workflow concurrency group for an older stuck run. Cancel or
approve the stale run as appropriate, then re-run the failed jobs or dispatch a fresh build.

### A draft release remains after failure

Fix the underlying failure and rerun the same workflow run. The release job uploads the verified assets with `--clobber`,
updates the notes, and publishes the existing draft. A packaging rebuild only resumes a draft marked with its own run ID;
if the draft belongs to another run, re-run that run or delete the abandoned draft after confirming it will not resume.
Do not delete or recreate a published release.

### A packaging rebuild was refused as a collision

The selected revision is already a draft from another run, a published release, or an existing git tag. Re-run the
original run to resume its draft, or choose a newer upstream stable release after confirming that the old run will not
resume. Never force-overwrite a published release or reuse its tag.

### Upstream resolution fails

The planner uses the workflow's authenticated GitHub token. Check GitHub API availability and token permissions, then
rerun the failed job. It never silently falls back to a hardcoded version.

### Local build

```bash
# Latest stable, Release build
VERSION=latest ./build.sh

# Specific stable version
./build.sh 0.12.5 ./output

# Nightly, RelWithDebInfo build
./build.sh nightly ./output
```
