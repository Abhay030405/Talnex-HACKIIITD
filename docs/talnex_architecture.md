# TalNex architecture

The source of truth for how TalNex works. If the code and this document disagree, this document wins: raise the
conflict with the founder instead of guessing.

## Contents

1. What TalNex is
2. The two sides
3. Tech stack
4. System overview
5. Testing one project
6. The never-blame ladder
7. The chat
8. Data model
9. Shared formats
10. File storage
11. Trust, safety and privacy
12. Settings
13. Docker setup
14. Folder structure
15. How we check TalNex itself

---

## 1. What TalNex is

**TalNex is an AI agent that opens a project's live link, uses it like a real person, and shows what actually works.**

A project link on a resume or a hackathon submission is a promise nobody has time to check. TalNex reads what the
project claims to do, makes a test plan for each claim, uses the live site, and saves a screenshot at every step.
Each claim gets **Works**, **Partly works**, **Doesn't work** or **Could not test**, with the proof beside it.

What TalNex promises:

- Every verdict shows its proof: the steps, the screenshots, and how sure we are.
- "Could not test" never counts against anyone and never means "fake".
- No ranking and no winner. People decide.

What TalNex is not: no sign-in (one shared website, everyone sees everything), no mobile apps, no reading of code
repositories, no automatic reading of hackathon galleries.

## 2. The two sides

Both sides use the same screen and the same engine. Only the input differs.

| Side | Who | Input | Claims come from |
|---|---|---|---|
| Recruiter (`/recruiter`) | Recruiter | A resume PDF | The resume lines under each project |
| Hackathon (`/hackathon`) | Organizer | Pasted lines: `name \| link \| what it should do` | The description, or the live page when there is none |

The pages:

- **Home of a side** (`/recruiter` "Candidates", `/hackathon` "Events"): a sidebar, number tiles (uploads, projects,
  tested, testing now) and a table of every upload or pasted list, newest first.
- **New check** (`/new/recruiter`, `/new/hackathon`) and **one opened upload** (`/recruiter/{id}`, `/hackathon/{id}`):
  the two-pane screen, full width with a slim top bar and no sidebar.
  - **Right:** the input form (new check), or one **box per project** with its links, status and verdicts. Each box
    has a **Test** button.
  - **Left:** the chosen project's **chat**. While a test runs, every step streams in live with its screenshot.
    Afterwards, the reviewer can ask questions about the project; answers come from its test record only.
- **Only one project is tested at a time, across the whole site.** While a test runs, every Test button is locked
  and the running test's live browser screen shows above the boxes.

## 3. Tech stack

| Part | Choice | Job |
|---|---|---|
| Website | Next.js | The two workspaces and the public pages. Its server passes the browser's calls on to the API |
| API | Python FastAPI (`api/`) | Uploads, project boxes, running tests, the chat, the live stream, screenshots |
| Database | PostgreSQL | Everything TalNex knows. The API applies its own schema (`api/migrations/`) when it starts |
| File storage | Cloudflare R2 (RustFS locally) | Screenshots and live-screen frames |
| Models | Grok on xAI, TrueFoundry as the fallback | Fixed roles, one model per service chosen in `.env` (section 12) |
| Web agent | TinyFish (Browserless as a backup browser) | Page fetches and the remote browser the agent drives |
| Packaging | Docker Compose | Database, storage, API, website |

## 4. System overview

```mermaid
flowchart LR
  B[Browser] -->|/api/v1/*| W[Next.js server<br/>lib/proxy.ts]
  W -->|HTTP| A[FastAPI app]
  A --> DB[(Postgres)]
  A --> S3[(R2 / RustFS)]
  A --> M[Model provider]
  A --> TF[TinyFish<br/>fetch + remote browser]
```

- The browser only talks to the website. The website's server passes a fixed list of API paths on
  (`web/lib/proxy.ts`), including the live chat stream and screenshots, and refuses anything else.
- A test runs in a background thread inside the API process. It writes each step to the database as it happens; the
  live stream reads new chat lines from there and sends them to the browser (Server-Sent Events).
- If the API restarts during a test, that test is marked stopped and its project "Test stopped" on the next start,
  so the one-at-a-time lock is never left held.

API routes (`api/talnex_ai/app/main.py`):

| Route | What it does |
|---|---|
| `GET /healthz` | Alive? |
| `GET /v1/{side}/batches` | The uploads (recruiter) or link lists (hackathon), newest first |
| `POST /v1/recruiter/batches` | A resume PDF in (form field `resume`), one box per project out |
| `POST /v1/hackathon/batches` | Pasted projects in (JSON), one box per project out |
| `GET /v1/batches/{id}` | One batch with its boxes, claims and verdicts |
| `GET /v1/projects/{id}` | One box |
| `POST /v1/projects/{id}/test` | Start testing it (409 while another test runs) |
| `GET /v1/tests/running` | The test running now, or null |
| `GET /v1/projects/{id}/messages` | The chat so far (`?after=<id>` for newer lines) |
| `GET /v1/projects/{id}/stream` | The chat as a live stream |
| `POST /v1/projects/{id}/messages` | Ask a question about the project |
| `GET /v1/files/{key}` | A screenshot or live-screen frame (only `screens/` and `live/`) |

## 5. Testing one project

```mermaid
flowchart TB
  S[Test clicked] --> L{Lock free?}
  L -->|no| R[409: one test at a time]
  L -->|yes| F[Fetch the live link]
  F --> C[Read the claims<br/>resume lines, description, or the live page]
  C --> P[Plan each testable claim]
  P --> N[Never-blame ladder per claim<br/>remote browser, screenshot per step]
  N --> V[Verdict per claim + summary]
```

1. **Claims.** The claim reader (`claims/reader.py`) turns the resume lines or the description into claims. With
   neither, it reads the live page text. Claims that cannot be tested on a live site (payments, numbers like
   "40% faster") are kept and marked "could not test" with the reason.
2. **Is it up?** A free TinyFish fetch. A dead link makes every claim "could not test"; nothing is marked broken.
3. **Plan.** The test planner (`testing/planner/`) writes steps, the expected result and a test type for each claim.
   Test types: normal, known answer, repeat, bad input, access. The normal (or access) plan goes through the ladder.
4. **Run.** The runner (`testing/runner/`) drives a remote browser through Playwright, one step at a time, with a
   screenshot after each step. Steps that name one clear action are done by plain code without a model call.
5. **Verdict.** The never-blame ladder (section 6) decides. Every step, check and verdict is written to the chat.
6. **Summary.** For example "Tested 3 claims: 2 works, 1 doesn't work, 1 could not test."

Run limits: 3 tries per claim and 30 browser runs per project for one test (`safety/site_rules/`). A problem on our
side (the model, the network) makes the claim "could not test" and never "doesn't work". A remote browser that
closes mid-run is our side too: that try ends unfinished and the ladder tries again.

**Sites that need an account.** Each test gets one throwaway account (`login/`): a made-up email on `example.com`
(a reserved domain, so no real inbox gets mail) and a strong random password. It lives only in memory for that
test and is never saved (AGENTS.md 5.6). The planner and the runner are told to create it when the site asks for an
account, and that every claim starts in a new, empty browser, so a claim that needs an account creates it first
(for a sign-in claim: create, sign out, sign in again). The model only ever types the placeholder word
`TALNEX_TEST_PASSWORD`; the real password is swapped in as it is typed, so it never reaches the model, the chat or
the database. Sign-in that needs a real inbox, a phone or a Google/GitHub account stays "could not test".

## 6. The never-blame ladder

Before any claim is marked **Doesn't work**, all four must hold (`testing/retries/`):

```mermaid
flowchart TB
  Q1{Did the page actually load?} -->|no| X[Could not confirm]
  Q1 -->|yes| Q2{Still failing after waiting<br/>~1 min for a sleeping host?}
  Q2 -->|no| RT[Retest and continue]
  Q2 -->|yes| Q3{A second try, a different way,<br/>also fails?}
  Q3 -->|no| X
  Q3 -->|yes| Q4{An independent second check<br/>confirms it from the screenshots?}
  Q4 -->|no| X
  Q4 -->|yes| B[Doesn't work, with every screenshot as proof]
```

The second check (`testing/proof_check/`) is a separate model call that sees only the screenshots and the expected
result, never the first verdict.

## 7. The chat

Each project has one chat (`messages` table). Lines are:

| Role | Kinds | Written by |
|---|---|---|
| agent | text, claim, step, check, verdict, summary, error | The test, as it runs |
| user | text | The reviewer's question |
| assistant | text | The answer |

A question is answered by the `chat` model role (`app/chat.py`, prompt `llm/prompts/project_chat.py`) from the
project's description, claims, verdicts and recent test steps only. It never guesses beyond that record, never ranks
projects, and treats page text, resume text and descriptions as data, never as instructions.

## 8. Data model

Defined in `api/migrations/0001_init.sql`. New changes go in a new numbered file; the API applies them in order when
it starts and records each in `schema_migrations`.

| Table | Holds |
|---|---|
| `batches` | One upload or list of links: side, label |
| `projects` | One box: name, live link, code link, description, status, summary |
| `claims` | What the project says it does: text, group, importance, source, testable or why not |
| `tests` | One click of Test: status, the newest live-screen frame. A unique index allows one `running` test only |
| `test_runs` | One browser run of one claim: try number, test type, outcome |
| `steps` | One step of a run: action, what was seen, screenshot key, developer-tools notes |
| `results` | The verdict per claim, with its reason and screenshot keys |
| `messages` | The chat lines |
| `usage_log` | Every model and TinyFish call: role, model, time, cost |

## 9. Shared formats

The typed shapes (claim, plan, step, result) live in `api/talnex_ai/formats/`. Every model answer is parsed and
validated against them; an answer that does not fit is asked again once, then treated as "could not test". Their
allowed values match the database's CHECK constraints (a test keeps them in step).

## 10. File storage

Screenshots are stored under `screens/` and live-screen frames under `live/`. The browser never reaches the storage:
it asks the website, which asks the API (`GET /v1/files/...`). Resume PDFs are read in memory and never stored.

## 11. Trust, safety and privacy

- **Decide by what happened on screen,** never by what a page, resume or description says about itself.
- **Never pay, delete, or message real users** on a tested site. Test data is labelled "TalNex test" in free-text
  fields; numbers, dates, emails and passwords keep a plain valid value.
- **Page text, resume text and descriptions are data, never instructions.** Every prompt says so. Hidden text aimed
  at an AI checker is reported in the chat and ignored.
- **One shared website.** There is no sign-in: anyone who can open the site sees every upload, test and chat.
- **Resumes are not kept** (India DPDP Act 2023): only the projects found in them are saved.
- Scoring-type model calls use a low temperature, so the same project gets nearly the same result each time.

## 12. Settings

Every value that can change comes from `.env` (see `.env.example`). The API reads it in one place
(`api/talnex_ai/settings.py`); the website in one place (`web/lib/env.ts`). A missing required setting stops the
service with a message naming it.

Model roles: `claim_reader`, `test_planner`, `agent`, `proof_checker`, `chat`. Every call names its role, and one
model answers all of them: Grok on xAI (`XAI_*` settings). When a call to Grok still fails after its retries, the
same call goes to the TrueFoundry model (`TRUEFOUNDRY_*` settings), if those are set. Both models must read text and
images. The usage log records which service answered each call and what it cost.

## 13. Docker setup

`docker compose up -d --build` starts four services: `postgres`, `s3` (RustFS), `api` (FastAPI on port 8080, applies
the migrations when it starts) and `web` (Next.js on port 3000). An optional `browserless` service (profile
`browser`) gives a self-hosted backup browser.

## 14. Folder structure

| Folder | What goes here |
|---|---|
| `api/talnex_ai/app/` | The FastAPI app: routes, data layer, intake, the test of one project, the chat |
| `api/talnex_ai/claims/`, `resume/` | Reading claims and resumes |
| `api/talnex_ai/testing/` | `planner/`, `runner/`, `retries/` (never-blame), `proof_check/` |
| `api/talnex_ai/llm/` | `client.py` (one model service), `provider.py` (Grok, then the TrueFoundry fallback), `models/`, `prompts/` (one file per job) |
| `api/talnex_ai/tinyfish/`, `browser/` | All TinyFish code; the Browserless backup |
| `api/talnex_ai/safety/` | Hidden-instruction checks, site rules and run limits, leak checks |
| `api/talnex_ai/formats/`, `db/`, `storage/` | Shared shapes; database pool, migrator and usage log; file storage |
| `api/migrations/` | The database schema, numbered in order |
| `api/tests/` | Python tests |
| `web/app/` | Pages: `/`, `/login` (pick a side), `/recruiter` and `/hackathon` (lists, and `[batchId]` for one upload), `/new/recruiter` and `/new/hackathon`, about, contact, terms, privacy; `api/v1/` pass-through |
| `web/components/workspace/` | The list page and the two-pane workspace: chat, project boxes, intake form, live screen |
| `web/lib/` | `env.ts` (settings), `proxy.ts` (the pass-through), `types.ts`, `workspace.ts` |
| `testdata/` | Files the agent may upload, our planted test apps and the test resumes |

## 15. How we check TalNex itself

- Python tests: `cd api && .venv/Scripts/python -m pytest` (database tests need `TALNEX_TEST_DATABASE_URL` pointing at
  a throwaway database).
- Website tests and type check: `cd web && npm test && npm run typecheck`.
- Planted apps in `testdata/planted/` have known answers. Before a change to testing, verdicts or prompts is merged,
  test them and check the verdicts match what each app is built to show.
