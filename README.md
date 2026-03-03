# github-triage-assistant

Surfaces your GitHub issues and PRs (assigned, review requested, or created by you), flags low-hanging fruit, and suggests next steps. Runs on a scheduled GitHub Action on a free `ubuntu-24.04` runner.

**Authentication:** GitHub App only (no PAT).

## Quick start

1. **Create and install the GitHub App** (once). See [Create GitHub App](#create-github-app) below.
2. **Add repo secrets** in this repo: `GH_APP_ID`, `GH_APP_PRIVATE_KEY`, `GH_APP_INSTALLATION_ID`.
3. The workflow runs on a schedule (weekday mornings 9:00 UTC) and on manual trigger. It fetches issues/PRs for the repo owner (or the user you pass when running manually), enriches PRs with CI status, applies rules, and writes a report to the job summary and as a downloadable artifact.

## Create GitHub App

Do this once before the workflow can run:

1. **Create the app:** [GitHub → Settings → Developer settings → GitHub Apps → New GitHub App](https://github.com/settings/apps/new) (or your org's equivalent).
2. **Name & URL:** Choose a name (e.g. "Triage Assistant"). Homepage URL can point to this repo.
3. **Permissions** (Repository permissions):
   - **Issues:** Read-only  
   - **Pull requests:** Read-only  
   - **Checks:** Read-only  
4. **Where can this app be installed?** "Only on this account" (or "Any account" if you want to use it in multiple orgs).
5. **Create the app**, then:
   - Note the **App ID** (Settings → General).
   - **Generate a private key** (Settings → General → Private keys); download the `.pem` file and store it securely.
6. **Install the app** on your user or org. Select the repos it can access (e.g. "All repositories" or select specific ones). After installation, note the **Installation ID:** from the installation URL (e.g. `https://github.com/organizations/YOUR_ORG/settings/installations/12345`) the number at the end is the installation ID.
7. **Add secrets to this repo:** Settings → Secrets and variables → Actions. Add:
   - `GH_APP_ID` — the App ID  
   - `GH_APP_PRIVATE_KEY` — the **entire** contents of the `.pem` file (including `-----BEGIN/END RSA PRIVATE KEY-----`)  
   - `GH_APP_INSTALLATION_ID` — the installation ID  

## Running locally

- **Requirements:** Python 3.10+, `pip install -r requirements.txt`
- **Env:** `GH_TOKEN` (installation token from the app; use [tibdex/github-app-token](https://github.com/tibdex/github-app-token) or generate one via your app) and `GH_USER` (GitHub username to triage).
- **Optional:** Copy `config.example.yaml` to `config.yaml` and set `repos`, `exclude_repos`, `days`, etc. Do not commit `config.yaml` if it contains secrets.
- **Run:** `python run.py` — writes `triage-report.md` in the repo root.

## What the report includes

- **Ready to merge** — PRs with green CI (suggest merging if review is done).
- **Share CI / CI pending** — PRs with red or pending CI (suggest posting the run link).
- **Review requested** — PRs where your review is requested.
- **Draft PR – follow up** — Draft PRs with no activity for 14+ days.
- **Stale** — Issues with no activity for 14+ days.
- **Other** — Remaining open items.

## Workflow

- **File:** [.github/workflows/triage.yml](.github/workflows/triage.yml)
- **Triggers:** Schedule (`0 9 * * 1-5`) and `workflow_dispatch` (manual run with optional `gh_user` input).
- **Output:** Job summary on the Actions run page and artifact `triage-report`.

## Plan

The full design and implementation phases are in [docs/PLAN.md](docs/PLAN.md).

## License

MIT
