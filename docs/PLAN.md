# GitHub Triage Assistant – Personal Repo Plan

## Goal

A tool in a **new personal repo** that surfaces *your* GitHub work (assigned, review requested, created by you), flags low-hanging fruit, and suggests actions: e.g. close issue/PR, share CI link, merge, or post next steps.

## Repo and runtime

- **Repo**: [github.com/jayhawk-commits/github-triage-assistant](https://github.com/jayhawk-commits/github-triage-assistant) (public; README + MIT license from creation).
- **Runtime**: **GitHub-hosted runner** (e.g. `ubuntu-24.04`). The tool runs as a GitHub Action workflow—scheduled (e.g. daily) and/or manual (`workflow_dispatch`). Free tier: public repos get unlimited minutes; private repos get 2,000 min/month. Jobs have a 6-hour max.
- **Language**: Python or Node/TypeScript—whichever you're faster in. Python + `PyGithub` or Node + `@octokit/rest` + `gh` CLI are both straightforward; the workflow will install deps and run the script in one job.
- **Authentication**: **GitHub App only** (no PAT). The workflow obtains an installation access token from the app and passes it to the script.

## Create GitHub App (prerequisite)

Do this once before the workflow can run:

1. **Create the app**: GitHub → Settings (user or org) → Developer settings → GitHub Apps → New GitHub App (or [github.com/settings/apps/new](https://github.com/settings/apps/new)).
2. **Name & URL**: Choose a name (e.g. "Triage Assistant"). Homepage URL can point to the repo.
3. **Permissions** (Repository permissions):
  - **Issues**: Read-only
  - **Pull requests**: Read-only
  - **Checks**: Read-only
4. **Where can this app be installed?** "Only on this account" (or "Any account" if you want to use it in multiple orgs).
5. **Create the app**, then:
  - Note the **App ID** (Settings → General).
  - **Generate a private key** (Settings → General → Private keys); download the `.pem` file and store it securely.
6. **Install the app**: Install the app on your user or org. Select the repos it can access (e.g. "All repositories" or select specific ones). After installation, note the **Installation ID**: from the installation URL (e.g. `https://github.com/organizations/YOUR_ORG/settings/installations/12345`) the number at the end is the installation ID.
7. **Add secrets to the repo**: In the triage-assistant repo → Settings → Secrets and variables → Actions. Add:
  - `GH_APP_ID`: the App ID
  - `GH_APP_PRIVATE_KEY`: the **entire** contents of the `.pem` file (including `-----BEGIN/END RSA PRIVATE KEY-----`)
  - `GH_APP_INSTALLATION_ID`: the installation ID (optional if using an action that can resolve it by org/repo)

## Architecture (high level)

```mermaid
flowchart LR
  subgraph fetch [Fetch]
    API[GitHub API / gh CLI]
    CI[CI status from Checks API]
  end
  subgraph analyze [Analyze]
    Rules[Rule-based low-hanging fruit]
    LLM[Optional LLM next steps]
  end
  subgraph out [Output]
    JobSummary[Job summary]
    Artifact[Report artifact]
    Digest[Optional digest]
  end
  API --> Rules
  CI --> Rules
  Rules --> LLM
  Rules --> JobSummary
  LLM --> JobSummary
  JobSummary --> Artifact
  JobSummary --> Digest
```



## Implementation phases

### Phase 1: Fetch "your" items

- Use GitHub API with a token (see **Secrets** below) to get:
  - Issues/PRs **assigned to you**
  - PRs where **you are requested reviewer**
  - Issues/PRs **created by you** (optional filter, e.g. last 30 days)
- Normalize to a small in-memory model: repo, number, title, state, URL, author, assignees, reviewers, labels, maybe last few comments.
- **Config**: Allow filtering by org/repo (include/exclude) and time window so the list stays manageable.

### Phase 2: Attach CI status

- For each **PR**, call Checks API or `gh pr checks` to get status of the default branch or PR head (e.g. "success", "failure", "pending").
- Store a simple CI summary per PR (e.g. `green` / `red` / `pending`) and optionally the run URL so the tool can suggest "share this CI link in the PR".

### Phase 3: Rule-based "low-hanging fruit"

- Apply heuristics (no AI required) and tag each item with suggested actions, for example:
  - **PR – Ready to merge**: CI green + mergeable + no unresolved review comments (if detectable via API).
  - **PR – Share CI**: CI red or pending; suggest posting the run URL in a comment.
  - **Issue – Can close**: Linked PR (via "Closes #N") merged to default branch; suggest closing with a short comment.
  - **Issue – Stale**: No activity for N days and "no assignee" or "assigned to you" with no recent comment.
  - **Draft PR – Follow up**: Draft PR with no activity for N days; suggest marking ready or closing.
- Output a short, readable report (e.g. in terminal or a markdown file) grouping items by suggested action.

### Phase 4: Optional LLM "next steps"

- For each item (or a subset, e.g. top 10 by "needs attention"), build a short context: title, body, last 2–3 comments, CI status.
- Call one LLM request per item (or a batch) with a fixed prompt: "Given this issue/PR and CI status, suggest 1–3 concrete actions: e.g. close, merge, post CI link, suggest next steps in a comment, or say what's blocking."
- Append these suggestions to the report. Gate with an input or secret (e.g. `LLM_API_KEY` set) so it only runs when configured.

### Phase 5: Delivery (on GitHub-hosted runner)

- **Job summary**: Write the report markdown to `$GITHUB_STEP_SUMMARY` so it appears on the Actions run page. Use a step that runs after the script and echoes/appends the report file into the summary.
- **Artifact**: Upload the generated `triage-report.md` as a workflow artifact so you can download it from the run.
- **Optional digest**: From the same workflow, if Slack/Teams webhook or email (e.g. SendGrid) secrets are set, post or send the report. Defer until the basic report is stable.

## Repo structure (suggested)

```
github-triage-assistant/
  .github/
    workflows/
      triage.yml                # Runs on ubuntu-24.04: schedule + workflow_dispatch
  docs/
    PLAN.md                     # This plan (committed to the repo for reference)
  README.md
  config.yaml or .env.example   # org/repo filters, GH_USER hint, optional LLM key
  requirements.txt or package.json
  src/
    fetch.py or fetch.ts        # GitHub API + CI status
    rules.py or rules.ts        # Low-hanging-fruit rules
    report.py or report.ts      # Build report markdown
    llm.py or llm.ts            # Optional LLM suggestions
  run.py or src/cli.ts          # Entrypoint; writes triage-report.md
  tests/                        # Unit tests (pytest)
  .gitignore                    # Ignore config with secrets, venv/node_modules
```

- **Note**: If the repo was created with "Add README" and "MIT license," it already has `README.md` and `LICENSE`. When implementing: replace the default README with real usage/setup docs; leave the existing MIT `LICENSE` as-is. **Include this plan** in the repo as `docs/PLAN.md` so it stays with the code.

## Unit tests

- Add **unit tests** for deterministic logic: **rules** (suggested_action tagging) and **report** (markdown output) given fixed item lists. Use pytest; no GitHub API calls.
- Optionally test **fetch** with mocked PyGithub (e.g. `unittest.mock` or `pytest-mock`) to avoid hitting the API.
- Run tests in CI: add a pytest step to the triage workflow (e.g. after install deps, before run triage) or a separate workflow on push/PR.

## Workflow (GitHub Action)

- **File**: [.github/workflows/triage.yml](.github/workflows/triage.yml)
- **Runner**: `runs-on: ubuntu-24.04` (free GitHub-hosted).
- **Triggers**: `schedule` (e.g. `cron: '0 9 * * 1-5'` for weekday mornings) and `workflow_dispatch` (manual run, optional inputs: e.g. `with_ai`).
- **Steps**:
  1. Checkout repo.
  2. Set up Python or Node (e.g. `actions/setup-python` or `actions/setup-node`).
  3. Install dependencies (`pip install -r requirements.txt` or `npm ci`).
  4. **Get token**: Add a step to obtain an installation access token using the GitHub App (e.g. [tibdex/github-app-token](https://github.com/tibdex/github-app-token)): provide `app_id` from `GH_APP_ID`, `private_key` from `GH_APP_PRIVATE_KEY`, and `installation_id` from `GH_APP_INSTALLATION_ID`. Expose the token as `GH_TOKEN`.
  5. Run the script with `GH_TOKEN` and `GH_USER` (whose issues/PRs to fetch). Script writes `triage-report.md`.
  6. Post report to job summary: e.g. append file contents to `$GITHUB_STEP_SUMMARY` (or use `actions/github-script` to set the summary).
  7. Upload `triage-report.md` as an artifact (e.g. `triage-report`).
- **Secrets used**: `GH_APP_ID`, `GH_APP_PRIVATE_KEY`, `GH_APP_INSTALLATION_ID` (see **Create GitHub App**); optionally `LLM_API_KEY`, Slack/Teams webhook, etc.

## Secrets and config

- **GitHub**: Use **only** the GitHub App. The workflow gets an installation access token (see **Create GitHub App** and workflow step 4) and passes it to the script as `GH_TOKEN`. The app must be installed on the user/org and granted access to the repos you want to triage. The script filters by assignee/reviewer = `GH_USER`.
- **User to triage**: Pass the GitHub username whose items to fetch (e.g. `GH_USER`) as a repo variable or workflow input; default to `github.repository_owner` if you only care about the repo owner.
- **LLM** (if used): Store API key in repo secret (e.g. `LLM_API_KEY`); script only calls LLM when this is set.

## Out of scope for v1

- No UI dashboard (job summary + artifact is enough).
- No persistence layer; each run is stateless.
- No commenting/merging from the tool (read-only + suggestions only).

## Success criteria

- Workflow runs on `ubuntu-24.04` (scheduled or manual) and produces a report.
- Job summary and downloadable artifact show your relevant issues/PRs with CI status and rule-based suggestions.
- Optional: AI-suggested next steps when `LLM_API_KEY` is set.
- Report is easy to skim so you can pick low-hanging fruit in a few minutes.

---

You can implement Phase 1–3 first (fetch + CI + rules + report), then add the workflow (Phase 5: job summary + artifact), then Phase 4 (LLM) and optional digest when you have time.
