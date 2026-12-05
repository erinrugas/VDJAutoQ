# Maintaining VDJAutoQ

## Bootstrap a fresh GitHub repository

Create an empty repository (no generated README, license or gitignore). This archive contains a single project directory, not a Git history. If replacing an existing repository, preserve it first; do not force-push over an existing history. The default updater points to `erinrugas/VDJAutoQ`; change `REPOSITORY` in `src/vdjautoq/update.py` if publishing elsewhere.

From the extracted VDJAutoQ directory:

```bash
git init -b main
git add .
git commit -m "feat: bootstrap VDJAutoQ with release automation"
git remote add origin https://github.com/erinrugas/VDJAutoQ.git
git push -u origin main
```

The first push includes `pyproject.toml` and triggers the offline tests and Automated Release workflow. The release workflow derives `v0.9.0-alpha.2` from version `0.9.0a2`, tests, builds and publishes the wheel and source distribution. No manual tag or release is needed. Check Actions and Releases; if a run fails, resolve the cause and rerun it. Do not move or reuse a published tag. If a prior release of the same version exists, the workflow skips publication; bump the version instead.

After the initial `unit` check completes, enable branch protection:

```bash
gh auth login
bash setup-github.sh
```

Alternatively import `.github/protect-main.json` via Settings → Rules → Rulesets → New ruleset → Import a ruleset. Verify enforcement is Active, main is targeted, required status check `unit` is selected, and the bypass list is empty. This requires repository administrator permissions and an eligible GitHub plan (public repositories on Free; private repositories generally require Pro/Team/Enterprise). A git push cannot set server-side rules. If a check is not recognized, select the exact displayed check from the completed workflow. An administrator can still edit or remove a ruleset. The ruleset requires zero approvals for solo development; increase this when collaborating.

## Normal development

```bash
git switch main
git pull --ff-only
git switch -c fix/example
# edit code, add tests
git add .
git commit -m "fix: describe the change"
git push -u origin fix/example
gh pr create --base main --fill
# after checks pass:
gh pr merge --squash --delete-branch
```

Only a new package version triggers a new published release. Change the version in `pyproject.toml` and add a `CHANGELOG.md` entry in the PR when ready. Keep versions increasing; docs-only changes need no version bump. A change to pyproject with the same version may run the build but will skip an existing release. A failed initial publication can be retried through Actions → Automated Release → Run workflow on main. No automatic semantic version bump is implemented; Conventional Commits are recommended, not enforced.

| Stage | pyproject version | Release tag |
| --- | --- | --- |
| Alpha | 0.9.0a2 | v0.9.0-alpha.2 |
| Beta | 0.9.0b1 | v0.9.0-beta.1 |
| RC | 0.9.0rc1 | v0.9.0-rc.1 |
| Regular | 0.9.0 | v0.9.0 |
| Patch | 0.9.1 | v0.9.1 |

Alpha, beta and RC releases are automatically marked pre-release. The release job publishes directly after its own tests; it does not rely on a second tag-triggered workflow (GitHub's token generally suppresses those triggers). The workflow uses its built-in token, not a personal token. GitHub repository/organization policies must permit Actions and release creation.

## Install and update

Run `bash install.sh --accept-noncommercial-models` once to install the wrapper and reuse or install the engines. Use `autoq --doctor`, `autoq --version`, `autoq --check-update`, `autoq --update`, or `autoq --update --pre`. GitHub CLI authentication and repository access are required. Stable users get stable releases by default; pre-release users also see newer pre-releases. The updater only installs a newer matching wheel in the active virtual environment; it does not install new engines. Forks must configure their trusted release repository explicitly.

## Testing and limitations

CI exercises offline wrapper tests and wheel installation on Python 3.12. It does not run heavy pretrained models or VirtualDJ. Test actual cue accuracy and audio exports locally before calling any release stable. No personal music, analysis caches, credentials or model weights belong in the repository. See THIRD_PARTY.md for license limitations.
