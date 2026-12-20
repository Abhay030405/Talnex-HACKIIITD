# Study Doc 3 — TalNex end to end: the complete guide

> One document to study the whole project: what it is, how every part is built, how the parts talk, every feature and how it is implemented, and where the code differs from the design document.
>
> **Sources:** `docs/talnex_architecture.md` (the design), plus a full read of the code in `backend/`, `ai/`, `web/`, `mcp/`, `mobile/`, `sandbox/`, `testdata/` and `eval/`. Paths are clickable. When this guide says "the code does X" it was checked in the code; when it says "the design says X" it comes from the architecture document.
>
> Earlier study docs: `docs/study_01_tinyfish_and_login.md` (TinyFish + login), `docs/study_02_ai_architecture.md` (short AI overview). This one covers everything.

---

## Contents

1. [The problem and the product](#1-the-problem-and-the-product)
2. [The three modes and the two tracks](#2-the-three-modes-and-the-two-tracks)
3. [Tech stack](#3-tech-stack)
4. [System architecture: the big picture](#4-system-architecture-the-big-picture)
5. [Folder map](#5-folder-map)
6. [The job queue (the heart of orchestration)](#6-the-job-queue-the-heart-of-orchestration)
7. [All pipelines, stage by stage](#7-all-pipelines-stage-by-stage)
8. [Database schema (all 36 migrations)](#8-database-schema-all-36-migrations)
9. [Go backend in depth](#9-go-backend-in-depth)
10. [Python AI service: the core](#10-python-ai-service-the-core)
11. [The LLM layer and every prompt](#11-the-llm-layer-and-every-prompt)
12. [TinyFish, Browserless and LinkedIn](#12-tinyfish-browserless-and-linkedin)
13. [Where claims come from](#13-where-claims-come-from)
14. [The testing engine (live track)](#14-the-testing-engine-live-track)
15. [The never-blame ladder and how a verdict is decided](#15-the-never-blame-ladder-and-how-a-verdict-is-decided)
16. [The login ladder](#16-the-login-ladder)
17. [Safety on live sites](#17-safety-on-live-sites)
18. [The repo sandbox track (VMs)](#18-the-repo-sandbox-track-vms)
19. [Rule checks and red flags](#19-rule-checks-and-red-flags)
20. [Authorship proof (who wrote each feature)](#20-authorship-proof-who-wrote-each-feature)
21. [Scoring](#21-scoring)
22. [Feature comparison and AI opinion (event level)](#22-feature-comparison-and-ai-opinion-event-level)
23. [Coding profile checks](#23-coding-profile-checks)
24. [Reports, Ask TalNex, custom tests, walkthrough and tour](#24-reports-ask-talnex-custom-tests-walkthrough-and-tour)
25. [Live progress events, end to end](#25-live-progress-events-end-to-end)
26. [The website (Next.js)](#26-the-website-nextjs)
27. [The MCP server](#27-the-mcp-server)
28. [The SMS Relay mobile app](#28-the-sms-relay-mobile-app)
29. [Docker, settings and running it](#29-docker-settings-and-running-it)
30. [How we check TalNex itself (planted apps and the eval gate)](#30-how-we-check-talnex-itself-planted-apps-and-the-eval-gate)
31. [Privacy and security](#31-privacy-and-security)
32. [One check followed from start to finish](#32-one-check-followed-from-start-to-finish)
33. [Where the code differs from the design document](#33-where-the-code-differs-from-the-design-document)
34. [Known gaps and small bugs](#34-known-gaps-and-small-bugs)
35. [Team, history and process](#35-team-history-and-process)
36. [Glossary](#36-glossary)
37. [Questions you should be able to answer](#37-questions-you-should-be-able-to-answer)

---

## 1. The problem and the product

**The problem.** A project link on a resume or a hackathon submission is a promise that nobody has time to check. Demo videos can be faked. Live sites can be broken or show only a landing page. Checking one project by hand takes 10–15 minutes, so with hundreds of submissions nobody checks.

| Current method | Why it fails |
|---|---|
| Resume filter software | Reads text, never opens the project |
| Link checker | A blank landing page also passes |
| GitHub code analyzers | Can't tell if the app actually runs |
| Normal scraper or fixed script | Can't sign up or use features; breaks when the site changes |
| Watching the demo video | Shows only what the team wants you to see |
| Human checking | Too slow for hundreds of projects |

**TalNex** is an AI agent that opens a project's live link, **uses it like a real person**, and gives **proof** of what actually works. The organizer or recruiter fills a form. TalNex:

1. reads what the project **claims** (resume bullets, README, organizer criteria, or the code itself),
2. writes a **test plan** per claim,
3. uses the live site in a real browser (and/or runs the repo in a throwaway VM),
4. saves a **screenshot at every step** (or the HTTP request/response for backend tests),
5. has an **independent second model** check the screenshots,
6. produces a **proof card**: what works, what doesn't, how sure we are, and why.

**The four promises (hard rules everywhere in the code):**
- Every number shows its proof: screenshots, steps, coverage, confidence.
- "Could not test" never counts against anyone and never means "fake".
- Red flags sit **beside** the score and are **never subtracted** from it.
- No overall ranking and no winner picking. Humans decide.

**Not in this version:** mobile apps, automatic reading of Devpost galleries, checking that a coding handle belongs to the candidate.

---

## 2. The three modes and the two tracks

One engine is built once. Only the input, the pipeline order and the report change.

| | Open-theme hackathon | Fixed-problem hackathon | Recruiter |
|---|---|---|---|
| Who fills the form | Organizer | Organizer | Recruiter |
| Event input | Dates, sponsor tools, brief, role level | Same + weighted scoring criteria | A role (job description, skills, criteria, which checks) or a quick check |
| Per project | Live link, repo, video, team GitHub handles, abstract | Same | Resume PDF (+ coding handles) |
| Claims come from | **The code** (design says the video; video reader is not built) | Organizer criteria | Resume bullets + README |
| Output | Proof card, TalNex score, group scores, flags, AI opinion, "who built each feature best" | Same + a labelled weighted total | Proof report: score out of 10 per feature, originality, coding signals, interview kit |

**Two ways to use hackathon mode:** batch ("check all new projects" before judging) and on demand ("Check again" on one project during judging).

**Two tracks per project:**

| Project has | Track(s) |
|---|---|
| Live link only | **Live track** — a browser uses the site |
| Repo only | **Sandbox track** — the repo is built and run in a throwaway VM and tested over HTTP |
| Both | Both. Live covers the frontend and AI features as a user sees them; sandbox covers backend routes and edge cases. If they disagree on a claim → "could not confirm", never broken |
| Neither | "Required item missing" flag |

**Shared vs mode-specific (from `docs/implementation_plan.md`):** a "subject" is either a `project` (hackathon) or a `candidate_project` (recruiter). Claims, test runs, results and flags point at a subject with the same shape, so no shared code asks "is this recruiter?". Mode differences live only in the pipeline order, the claim sources and the report.

---

## 3. Tech stack

| Part | Choice | Job |
|---|---|---|
| Website | **Next.js 16** (App Router, React 19), Auth.js v5 (password + Google + dev login) | Forms, dashboards, proof cards, comparisons, reports, live view, docs site |
| Backend | **Go 1.27** (`pgx/v5`, `golang-jwt`, `golang-migrate`, `minio-go`, `bcrypt`) | Public API, owner checks, job queue wrapper, GitHub API, Codeforces API, R2 links, migrations, cleanup |
| AI services | **Python 3.10+** (`psycopg` pool, `pydantic` v2, `httpx`, `playwright`, `pdfplumber`, `minio`; `faster-whisper` loaded lazily) | Everything that uses a model or a browser |
| Database | **PostgreSQL 16** | All facts and results, **and the job queue** |
| File storage | **Cloudflare R2** in production, **RustFS** locally (S3-compatible) | Screenshots, resume PDFs, sandbox logs, replays, voice questions |
| Models | **OpenRouter** or **Azure AI Foundry**, picked by `LLM_PROVIDER` | Fixed roles; exact models are settings |
| Web agent | **TinyFish** Fetch, Search, Browser (Agent and Vault are *not* used) | Page-alive checks, search, real browser sessions over CDP |
| Backup browser | **Browserless** (CDP + BQL) | Used only when TinyFish is down or out of budget; also LeetCode neighbour scan and LinkedIn |
| Email for sign-ups | **AgentMail** (one shared inbox) | Read OTP codes / magic links |
| Phone for sign-ups | Team SIM + the **SMS Relay** Android app (Expo) | Forwards OTP texts to the API |
| Repo sandbox | **sandboxd** (Go) with a Docker driver | Builds and runs a repo in a throwaway container "VM" |
| Agent access | **MCP server** (TypeScript) | Lets Claude Code / Claude Desktop / Gemini CLI drive TalNex |
| Packaging | **Docker + Docker Compose** | Every service in its own container |

---

## 4. System architecture: the big picture

```
                 Organizer / Recruiter (browser)          MCP client (Claude Code etc.)
                              |                                      |
                              v                                      v
                    +-------------------+                   +-----------------+
                    |  web (Next.js)    |                   |  mcp (Node)     |
                    |  server-side only |                   |  signs a JWT    |
                    +---------+---------+                   +--------+--------+
                              | HTTPS + short-lived HS256 JWT        |
                              v                                      v
                    +--------------------------------------------------+
                    |               api (Go)                           |
                    | auth, owner checks, routes, SSE live stream,     |
                    | presigned view links, SMS gateway                |
                    +-----------+-------------------------+------------+
                                |                         |
                       SQL + LISTEN/NOTIFY            presign / put
                                v                         v
            +-------------------------------+     +------------------+
            |  PostgreSQL                   |     | R2 / RustFS (S3) |
            |  data + jobs table + queue    |<----+ screenshots, logs|
            |  functions + pipeline_stages  |     | resumes, replays |
            +---+-----------------------+---+     +--------^---------+
                |                       |                  |
        take_job('go')          take_job('python')         |
                v                       v                  |
     +------------------+     +------------------------------+
     | go-worker (Go)   |     | ai-worker (Python) x N       |
     | GitHub, CF, dates|     | models, browser, sandbox,    |
     | sponsor files,   |     | claims, tests, proof, scores |
     | history, cleanup |     +--+------+------+------+------+
     +--------+---------+        |      |      |      |
              v                  v      v      v      v
        GitHub API,       OpenRouter  TinyFish AgentMail sandboxd ---> Docker
        Codeforces API    / Azure     /Browser-  inbound_sms    (sibling containers
                                       less      (from mobile)    = "VMs")
```

**How one request flows, in plain words:**
1. The person fills a form on the **website**. A Server Action on the Next.js server signs a 120-second JWT and calls the **Go API**.
2. Go checks the token and the owner, saves rows in **Postgres**, and starts a **pipeline** (calls the SQL function `start_pipeline`), which inserts the first jobs.
3. A Postgres trigger sends `NOTIFY jobs '<runner>'`. **Go workers** take `runner='go'` jobs; **Python workers** take `runner='python'` jobs.
4. When a job finishes, the SQL function `complete_job` marks it done **and enqueues every next stage whose prerequisites are all done, in the same transaction**.
5. Screenshots and logs go to **R2**; Postgres stores only their keys.
6. While it runs, workers send **live events** (`pg_notify('live', …)`); the API streams them to the browser over **SSE**.
7. The website reads the final proof card / report through the API, which swaps every storage key for a **5-minute presigned link**.

**Why Go + Python:**

| Go does | Python does |
|---|---|
| Public API, auth, owner checks | Claims, test planning, browser runs, login ladder |
| Job queue wrapper, reaping stuck jobs | Proof checks, never-blame ladder, verdicts |
| GitHub facts (tree, dates, blame, push times, profile) | Copy detection, tutorial copy, repo vs live, sponsor confirmation |
| Codeforces API | Scoring, feature comparison, AI opinion |
| R2 presigned links, resume deletion | LeetCode replay, CodeChef, resume reading |
| **The database schema (only owner)** | Reports, walkthrough, tour, Ask TalNex |

Go is fast, small and good at many requests at once. Python is where the AI tools live.

**The three iron rules between Go and Python:**
1. **Go owns the schema.** Python reads and writes the same tables but never changes their shape. Every schema change is a numbered file in `backend/migrations/`.
2. **They never call each other.** They only talk through the `jobs` table (and `live` NOTIFY channel) plus the shared JSON formats.
3. **One exception:** Python calls `sandboxd` (a machine controller, like a vendor) over HTTP, and only from `ai/talnex_ai/sandbox/client/`.

**Why stages instead of one big job:** a browser run can take minutes. Each stage is its own job, so a failure retries only that stage, many projects run side by side, and either side can be restarted or scaled alone.

**Why Postgres as the queue instead of Redis/RabbitMQ:** both languages already talk to Postgres, jobs survive restarts, every job is visible with a simple query, and there is one less service.

---

## 5. Folder map

```
Talnex-HACKIIITD/
├── README.md, AGENTS.md, CLAUDE.md, docker-compose.yml, .env.example
├── docs/                     design + study docs (this file)
├── web/                      Next.js website
│   ├── auth.ts               Auth.js setup (password, Google, dev)
│   ├── lib/                  env.ts (only settings reader), token.ts, api.ts, live.ts, tour.ts, ...
│   ├── app/                  routes (login, organizer, recruiter, new/*, events/*, candidates/*, roles/*, docs, api/*)
│   ├── components/           proof/, scores/, flags/, forms/, live/, tour/, landing/, docs/, ui/
│   ├── content/docs/         MDX docs site + generated API reference
│   ├── remotion/             the intro film
│   └── tests/                vitest tests (incl. design-rules test)
├── backend/                  Go
│   ├── cmd/                  api/, worker/, migrate/, sandboxd/
│   ├── internal/             config, http, auth, events, projects, candidates, results, jobs,
│   │                         pipeline, github, checks/{eventdates,sponsorfiles}, codeforces,
│   │                         cleanup, storage/r2, db, live, sandboxd/{api,drivers,images,reaper}
│   ├── migrations/           000001 … 000036 (.up.sql + .down.sql)
│   └── api/openapi.yaml      OpenAPI 3.1 spec (51 paths, test-enforced)
├── ai/                       Python
│   └── talnex_ai/
│       ├── settings.py       only place that reads os.environ
│       ├── worker/           loop, registry, handlers/ (one file per stage), CLI tools
│       ├── formats/          pydantic shapes + JSON parsing
│       ├── llm/              openrouter/, azure_foundry/, provider.py, models/, prompts/, structured.py
│       ├── tinyfish/         client.py (fetch/search/browser), budget.py
│       ├── browser/          Browserless provider, BQL, LinkedIn
│       ├── db/, storage/     queue calls, usage log; S3 store + key builder
│       ├── live/             live event emitter + terminal viewer
│       ├── video/            (stub — not built)
│       ├── resume/, claims/  resume reading; claims from resume/README/criteria/code
│       ├── testing/          planner/, runner/, retries/ (never-blame), proof_check/, demo_replay/ (stub)
│       ├── login/            ladder/, email/ (AgentMail), phone/ (inbound_sms)
│       ├── safety/           untrusted.py, hidden_instructions/, leaks/, site_rules/
│       ├── sandbox/          client/, stack_detect/, route_discovery/, api_tests/, repo_tests/, code_review/, code_vm/
│       ├── checks/           copy_between_teams/, tutorial_copy/, repo_vs_live/, event_dates/, sponsor_usage/,
│       │                     required_items/ (empty), repo_quality/, authorship/
│       ├── coding/           leetcode_capture/, leetcode_signals/, codechef/, insights.py, claims_vs_github.py
│       ├── scoring/          claim_points/, talnex_score/, feature_compare/, ai_opinion/, flags/
│       └── reports/          recruiter_report, project_card, interview_kit, ask_tools, walkthrough/, walkthrough/tour/
├── mcp/                      MCP server (TypeScript, 19 tools)
├── mobile/                   SMS Relay app (Expo, Android)
├── sandbox/                  images/full/Dockerfile, host/ (build script, README)
├── testdata/                 planted/ (test apps), known_answers/ (dog.jpg, test resume), resumes/
└── eval/                     expected/, runs/, report/
```

Rules: the folder structure is fixed; no loose files in the root; no "misc/utils/temp" folders; a new outside service gets its own folder.

---

## 6. The job queue (the heart of orchestration)

The queue is **a table plus Postgres functions** (migration `000007_job_queue.up.sql`). Because the rules are SQL functions, Go (`backend/internal/jobs/queue.go`, `worker.go`) and Python (`ai/talnex_ai/db/jobs.py`, `worker/runner.py`) share **one implementation**.

### 6.1 The `jobs` table

| Column(s) | Meaning |
|---|---|
| `id`, `job_type`, `runner` (`go`/`python`) | What to run and who runs it |
| `target_type` (`project`, `candidate`, `candidate_project`, `event`), `target_id` | What it is about (no foreign key, on purpose) |
| `input`, `result` (jsonb) | Input and the stage's output (later stages read earlier results from here) |
| `status` | `queued`, `running`, `done`, `failed`, `retrying` |
| `tries`, `max_tries` (3), `time_limit_seconds` (900), `error` | Retry and timeout control |
| `run_after`, `locked_by`, `locked_at` | Scheduling and locking |
| `pipeline`, `run_number`, `dedupe_key` | Which pipeline/run this belongs to; idempotency |

Indexes: a partial "next job" index on `(runner, run_after) WHERE status IN ('queued','retrying')`, and a unique partial index on `dedupe_key`.

### 6.2 The SQL functions

| Function | What it does |
|---|---|
| `enqueue_job(...)` | Builds `dedupe_key = pipeline:job_type:target_type:target_id:run_number` and inserts with `ON CONFLICT DO NOTHING`. **Adding the same job twice is harmless** — this is the idempotency mechanism. |
| `start_pipeline(pipeline, target_type, target_id, run)` | Enqueues every stage of that pipeline whose `after_stages` is empty. |
| `take_job(runner, worker)` | `UPDATE … SET status='running', tries=tries+1, locked_by, locked_at WHERE id = (SELECT … FOR UPDATE SKIP LOCKED LIMIT 1)`. **`SKIP LOCKED` means two workers never take the same job.** |
| `complete_job(job_id, worker, result)` | Marks done **only if still running and locked by this worker** (a late reply from a worker that lost the job is ignored). Takes `pg_advisory_xact_lock(pipeline:target)` so two stages finishing together can't both miss each other. Then for every stage listing this one in `after_stages`, enqueues it if **all** its prerequisites are done for the same pipeline/target/run. **One transaction.** |
| `fail_job(job_id, worker, error, delay)` | `retrying` if `tries < max_tries`, else `failed`. `run_after = now() + delay × tries` (linear backoff: 30 s, 60 s, …). |
| `reap_stuck_jobs(grace)` | Any running job past `locked_at + time_limit + grace` is failed with "timed out". Run by the **Go worker** for both runners. |
| Trigger `jobs_notify` | On insert or on a status change to queued/retrying: `pg_notify('jobs', runner)` — wakes the right workers instantly. |

### 6.3 Stage order is data: `pipeline_stages`

`pipeline_stages(pipeline, stage, runner, target_type, after_stages[], time_limit_seconds)`. Adding a stage is a migration, not new orchestration code. A stage starts when **every** stage in its `after_stages` is done for the same target and run.

### 6.4 Worker loops

**Go** (`backend/internal/jobs/worker.go`): `GO_WORKER_CONCURRENCY` loops; a `LISTEN jobs` goroutine wakes them; each job runs under `context.WithTimeout(time_limit)` in `safeCall` (a panic becomes an error with the stack); emits `stage.started/finished/failed` live events.

**Python** (`ai/talnex_ai/worker/runner.py`): `AI_WORKER_CONCURRENCY` threads + one listener thread on its own `LISTEN jobs` connection (polling every `JOB_POLL_SECONDS` as a fallback). `run_one`:
1. Finds the handler in the registry (`@stage(name)` decorator in `worker/registry.py`; duplicates raise).
2. Builds a `JobContext` with `deadline`, `remaining()`, `check()` (raises `JobTimeout`).
3. `check_turned_off()` — a role or event can switch off whole checks (`live_test`, `code_review`, `coding_profiles`); those stages return `{"skipped": true}`.
4. Calls the handler, checks the deadline again (a late result does not count), requires a dict.
5. `complete_job` (tried up to 3 times, because the result may have cost money), or `fail_job` on error.

### 6.5 Conventions that keep things moving

- **"Skipped" is success.** A stage with nothing to do returns `{"skipped": true, "reason": …}` and counts as done, so later stages still start.
- **`never_stall`** (`worker/resilience.py`) wraps optional Python stages: while tries remain, errors are raised (so the queue retries); on the **last** try it returns skipped with the problem. Our own failure never blocks or harms the project.
- **Go GitHub stages** return `found:false, reason:"GitHub could not be reached after several tries"` on the last try instead of an error.
- **Idempotent handlers.** Only "mark done + enqueue next" is atomic. A handler's domain writes are separate statements before that, so handlers are made safe to run twice: upserts, delete-then-insert in a transaction, `has_result_since` checks, de-duplicated claims.

### 6.6 Runs and re-runs

- A new run is `max(run_number)+1`. It is refused (409) while any job of that pipeline+target is queued/running/retrying. Old runs' results stay.
- **`RunStages`** (`backend/internal/pipeline/runstages.go`) re-runs only chosen stages: under the same advisory lock, it widens the set to everything downstream, **copies every other stage into the new run as already `done` with its last result** (`reused_from_run`), then enqueues the chosen stages. Normal chaining continues.
- **`POST /v1/jobs/{id}/retry`** resets one failed job (`tries=0`).
- **Ad-hoc jobs** (no pipeline): `report_answer` (3 min, 2 tries), `custom_test` (15 min, 1 try), `walkthrough_answer`, `tour_message` (1500 s, **1 try** so a retry never opens a second paid browser). Each bumps `run_number` so the dedupe key never merges two questions.

---

## 7. All pipelines, stage by stage

Py = Python, Go = Go. "After" = `after_stages`. Times in seconds.

### 7.1 `hackathon` (target `project`) — open-theme and fixed-problem share it

| Stage | Runner | After | Limit | What it does |
|---|---|---|---|---|
| `precheck` | Py | — | 900 | Free TinyFish Fetch of live + repo links; dead link → info flag; hidden AI text → flag |
| `video_read` | Py | precheck | 900 | **Not built** — always skips |
| `claims` | Py | video_read | 900 | Criteria (fixed-problem) or features read from the code (open-theme) |
| `test_plan` | Py | claims | 900 | Plans per claim + scoring checklist written before testing |
| `live_test` | Py | test_plan | 3600 | Browser runs through the never-blame ladder; screenshots; verdicts |
| `proof_check` | Py | live_test | 900 | Safety net: any claim still without a result → could not test |
| `github_check` | **Go** | precheck | 900 | Repo metadata, languages, file list, dependency files |
| `event_dates` | **Go** | github_check | 300 | Share of code pushed before the event start |
| `sponsor_files` | **Go** | github_check | 300 | Is each sponsor tool listed in dependency files |
| `repo_checks` | Py | event_dates, sponsor_files | 900 | Turns date facts into flags; confirms sponsor tool use in code |
| `tutorial_copy` | Py | claims, github_check | 900 | Runs the "originality" handler: repo vs live + tutorial copy |
| `sandbox_run` | Py | precheck | 1800 | Build and start the repo in a VM |
| `route_discovery` | Py | sandbox_run, claims | 900 | Find routes, map to claims |
| `sandbox_plan` | Py | route_discovery | 1200 | HTTP test plans |
| `sandbox_test` | Py | sandbox_plan | 3600 | Run HTTP tests through the ladder |
| `repo_tests` | Py | sandbox_test | 1800 | Run the repo's own tests |
| `code_review` | Py | repo_tests | 1800 | Read code per claim ("reviewed from code, not run") |
| `sandbox_end` | Py | code_review | 300 | Destroy the VM |
| `track_reconcile` | Py | proof_check, sandbox_end | 600 | Live vs sandbox disagreement → could not confirm |
| `feature_score` | Py | track_reconcile | 900 | Score out of 10 per feature + TalNex score |
| `code_locate` | Py | route_discovery, github_check | 1200 | Authorship A1: claim → files and lines |
| `github_history` | **Go** | code_locate | 900 | Authorship A2: blame + commits + push times |
| `authorship_read` | Py | github_history | 900 | Authorship A3: shares, flags |
| `repo_quality` | Py | github_check | 600 | Engineering quality areas |
| `project_score` | Py | feature_score, repo_checks, tutorial_copy, authorship_read, repo_quality | 900 | Group scores, weighted total, status |
| `project_report` | Py | project_score | 600 | Build the proof card; if last team, start `hackathon_event` |

### 7.2 `hackathon_event` (target `event`) — started by Python when the last card is done

`copy_between_teams` (3600) → `feature_compare` (1800) → `ai_opinion` (3600).

### 7.3 `recruiter_candidate` (target `candidate`)

`resume_read` (Py, 600) → `auto_confirm` (Go, 120). The candidate then sits in **`awaiting_confirmation`** until the recruiter confirms (or the role has `auto_confirm=true`). Both paths call `pipeline.StartChecks` (`backend/internal/pipeline/autoconfirm.go`), which in one go: saves edits/added/removed projects and handles (`FOR UPDATE`), starts `recruiter_coding` (if coding checks are on), starts one `recruiter` pipeline per project, and sets status `prechecking`.

### 7.4 `recruiter` (target `candidate_project`)

Same as `hackathon` but **without** `video_read`, `event_dates`, `sponsor_files`, `repo_checks`, `tutorial_copy`. Instead:
- `precheck` → `claims` (resume bullets + README) → `test_plan` → `live_test` → `proof_check`
- `github_check` (Go) → `originality` (after github_check + claims)
- the same sandbox chain → `track_reconcile` → `feature_score`
- `code_locate` → `github_history` (Go) → `authorship_read`
- `repo_quality`
- `project_summary` waits for `feature_score, originality, authorship_read, repo_quality`. If it is the last project, it starts `recruiter_report`; otherwise it saves a partial report.

### 7.5 `recruiter_coding` (target `candidate`) — all parallel

`codeforces` (Go), `codechef` (Py), `leetcode` (Py), `leetcode_replay` (Py, 600), `github_profile` (Go).

### 7.6 `recruiter_report` (target `candidate`) — started by Python

`candidate_report` (Py; waits up to `REPORT_CODING_WAIT_SECONDS` for coding jobs) → `resume_cleanup` (Go; deletes the resume).

### 7.7 Dev/test pipelines

`selftest` (Py `selftest_a` → Go `selftest_b` → Py `selftest_c`, proves the queue hops both ways; `POST /v1/dev/selftest`), `live_check` / `live_check_project`, `sandbox_check` / `sandbox_check_project` (used by the eval and CLI tools).

```
recruiter flow (one candidate, two projects):

resume_read ─> auto_confirm ─> [awaiting_confirmation] ─(confirm)─┐
                                                                  ├─> recruiter_coding (5 parallel stages)
                                                                  ├─> recruiter (project 1) ─> ... ─> project_summary
                                                                  └─> recruiter (project 2) ─> ... ─> project_summary (last)
                                                                                                        └─> recruiter_report:
                                                                                                            candidate_report ─> resume_cleanup
```

---

## 8. Database schema (all 36 migrations)

Every migration has an `.up.sql` and `.down.sql`. **A "subject" is exactly one of `project_id` or `candidate_project_id`**, enforced by `CHECK (num_nonnulls(...) = 1)`.

| # | Migration | What it adds |
|---|---|---|
| 1 | `core` | `users`, `events` (mode, dates, sponsor_tools), `criteria` (name, description, weight>0), `projects` (team, video/live/repo URLs, `test_login_ref`, status), `candidates` (resume_key, coding_handles, status, resume_deleted_at), `candidate_projects` (name, bullets, links) |
| 2 | `testing` | `claims` (text, `claim_group`, importance 1–3, source, track, testable + reason), `test_runs` (claim, try_number, track, test_type, method, outcome), `steps` (run, step_number, kind screen/http/command, action, expected, observed, proof_key), `results` (claim PK, verdict, confidence, reason, checker_view, second_model_agreed, proof_keys, feature_score) |
| 3 | `outputs` | `flags` (type, level info/review/strong, reason, evidence), `scores` (group, 0–100, coverage, confidence), `opinions` (ui/innovation, parts, models), `feature_groups`, `copy_pairs`, `coding_signals` |
| 4 | `jobs_usage_sandbox` | `jobs`, `usage_log` (job, service, model, tokens, ms, cost), `sandbox_runs` (recipe, image, status, logs, resources) |
| 5 | `role_level_and_score_detail` | `role_level` on events/candidates; `results.score_reason`, `score_breakdown` |
| 6 | `candidate_level_scores` | `scores.candidate_id` |
| 7 | `job_queue` | queue columns, `pipeline_stages`, notify trigger, all queue functions; seeds `selftest`, `hackathon`, `recruiter` |
| 8 | `user_role` | `users.role` (recruiter/organizer) |
| 9 | `testing_stages` | `feature_score`; `live_check` pipelines; `live_test` limit 3600 |
| 10 | `resume_read` | `recruiter_candidate` pipeline |
| 11 | `coding_profiles` | `recruiter_coding` + `codeforces` |
| 12 | `repo_checks` | `event_dates`, `sponsor_files` |
| 13 | `coding_profiles_python` | `codechef`, `leetcode` |
| 14–15 | `sandbox_check`, `_chain` | dev sandbox pipelines |
| 16 | `candidate_report` | `candidate_reports` table + `recruiter_report` pipeline |
| 17 | `inbound_sms` | `inbound_sms(from_number, body, device, received_at)` |
| 18 | `sandbox_in_real_pipelines` | sandbox chain + `track_reconcile` in both pipelines |
| 19 | `project_reports` | `project_reports` table + `project_report` stage |
| 20 | `claim_source_code` | claim source `code` |
| 21 | `event_checks` | `hackathon_event` / `copy_between_teams` |
| 22 | `hackathon_originality` | `tutorial_copy` waits for claims + github_check (runs the originality handler) |
| 23 | `event_compare_opinion` | `feature_groups.kind`; `feature_compare`, `ai_opinion` |
| 24 | `authorship_and_walkthrough` | `claim_code_maps`, `authorship`, `projects.team_github_handles`, `walkthroughs`; stages `code_locate`, `github_history`, `authorship_read` |
| 25 | `resume_confirm` | status `awaiting_confirmation`; `coding_links` |
| 26 | `live_events` | `live_events` (for replay of the live stream) |
| 27 | `github_profile` | `coding_signals.site='github'`; `github_profile` stage |
| 28 | `step_devtools` | `steps.devtools` jsonb (network/console evidence) |
| 29 | `leetcode_replay` | `leetcode_replay` stage |
| 30 | `roles` | `roles` (job description, person wanted, skills, role level, checks, auto_confirm), criteria can belong to a role, `candidates.role_id`, `auto_confirm` stage |
| 31 | `hackathon_brief` | `events.brief`, `events.checks`, `projects.abstract` |
| 32 | `profile_links` | `candidates.profile_links` (links only, never email/phone) |
| 33 | `user_passwords` | `users.password_hash` |
| 34 | `repo_quality` | `repo_quality` table + stage |
| 35 | `project_claims` | claimed start/end, team/solo, team size, role on `candidate_projects` |
| 36 | `tours` | `tour_sessions`, `tour_messages` |

Entity relationships, simplified:

```
users ─< events ─< projects ─< claims ─< test_runs ─< steps
  │        │  └─< criteria          │ └── results (1:1)
  │        ├─< feature_groups       ├── claim_code_maps (1:1)
  │        └─< copy_pairs           └─< authorship
  ├─< roles ─< criteria
  └─< candidates ─< candidate_projects ─< claims ...
          └─< coding_signals, candidate_reports
projects/candidate_projects ─< flags, scores, sandbox_runs, repo_quality, walkthroughs, tour_sessions ─< tour_messages
```

**Status values for a project:** `submitted → prechecking → reading → testing → checking → scoring → done` (or `done_with_gaps`, or `failed`). Candidates add `awaiting_confirmation` and `reporting`.

---

## 9. Go backend in depth

### 9.1 Three (four) programs

| Program | File | Startup |
|---|---|---|
| **api** | `backend/cmd/api/main.go` | `config.LoadAPI()` (all missing settings reported at once) → pgx pool → R2 store + `EnsureBucket` → live hub (`LISTEN live`) → hourly purge of `live_events` older than 7 days → HTTP server on `API_PORT`, graceful shutdown in 15 s |
| **worker** | `backend/cmd/worker/main.go` | `config.LoadWorker()` → pool → R2 → `jobs.Worker{Runner:"go", Handlers: pipeline.GoHandlers(...)}` → health server on `GO_WORKER_HEALTH_PORT` → run. **Also reaps stuck jobs for both runners.** |
| **migrate** | `backend/cmd/migrate/main.go` | Rewrites `postgres://` → `pgx5://`, runs `golang-migrate` `Up()`, exits |
| **sandboxd** | `backend/cmd/sandboxd/main.go` | The VM host daemon (section 18) |

One `backend/Dockerfile` builds all four (`CGO_ENABLED=0`). The final image runs as non-root user `talnex` and **bakes in `migrations/`**, so you must rebuild before `docker compose run --rm migrate`.

### 9.2 Auth between website and Go (`backend/internal/auth/auth.go`)

- The Next.js **server** signs a **HS256 JWT** with the shared `AUTH_SECRET` (≥16 chars), 120 s life. Claims: `email` (lower-cased), `name`, optional `role`, `exp`. Sent as `Authorization: Bearer …`.
- Go verifies with `WithValidMethods(["HS256"])` + `WithExpirationRequired()`.
- `auth.Middleware` **upserts the user** by email. `role = COALESCE(users.role, EXCLUDED.role)` → **the first sign-in with a role fixes the account's role forever**. A token with a different role → 403 "this email already has a X account".
- `auth.RequireRole(role, h)` guards organizer-only and recruiter-only routes.
- **Owner checks** (`auth/owner.go`): `OwnsEvent`, `OwnsProject`, `OwnsCandidate`, `OwnsCandidateProject` (`SELECT EXISTS` joins). Handlers answer **404 for both "missing" and "someone else's"**, so the API never reveals that something exists. A test (`internal/http/owner_test.go`) parses `server.go` and fails if any private route lacks an owner check.
- **Passwords** (`internal/http/password.go`): `bcrypt(cost 12)` of `base64(sha256(password))` (so >72-byte passwords still count). Constant-time: a missing email checks a dummy hash. In-memory rate limit 5 failures / 15 min per email and per IP (`X-Talnex-Client-Ip` set by the website). Every refusal says "email or password is wrong".

### 9.3 Every route (from `backend/internal/http/server.go`)

Middleware (outermost first): `recoverer` (panic → 500), `logger` (JSON, flush-safe for SSE), `cors(WEB_ORIGIN)`.

**Public:** `GET /healthz`, `GET /readyz` (DB + bucket), `POST /v1/sms/incoming` (gateway key), `POST /v1/auth/password-login`, dev-only `GET /v1/dev/live*` (mission control page).

**Account:** `GET /v1/me`, `POST /v1/auth/register`.

**Organizer:**

| Route | Does |
|---|---|
| `POST/GET /v1/events`, `GET /v1/events/{id}` | Create/list/read events (validation: mode, role level, dates, brief ≤20k, criteria rules) |
| `POST/GET /v1/events/{id}/projects` | Add/list teams (≥1 link, GitHub handle checks) |
| `POST /v1/events/{id}/run` | Start `hackathon` run 1 for every not-yet-started project |
| `GET /v1/projects/{id}`, `POST /v1/projects/{id}/run` | Read / start next run (409 if busy) |
| `GET /v1/projects/{id}/proof` | The proof card (keys → presigned URLs) |
| `GET /v1/events/{id}/overview` | Dashboard — **ordered by team name, never by score** — with group scores, flag counts, cost |
| `GET /v1/events/{id}/compare` | Feature groups with top-3 teams |
| `PUT /v1/events/{id}/criteria` | Replace weights (fixed-problem only); cards are re-scored |
| `POST/GET /v1/projects/{id}/ask(s)` | Ask TalNex |
| `POST/GET /v1/projects/{id}/custom-test(s)` | One reviewer-described test |
| `GET /v1/projects/{id}/jobs`, `POST …/run-stages` | Jobs panel; re-run chosen stages |
| `POST/GET /v1/projects/{id}/walkthroughs`, `POST …/tours` | Voice walkthrough; guided tour |

**Recruiter:**

| Route | Does |
|---|---|
| `POST/GET /v1/roles`, `GET/PUT /v1/roles/{id}` | Job openings (checks: `live_test`, `code_review`, `coding_profiles`, `linkedin`; `auto_confirm`) |
| `POST/GET /v1/candidates`, `GET /v1/candidates/{id}` | Candidates |
| `POST /v1/candidates/{id}/resume` | Multipart PDF ≤5 MB starting `%PDF-` → `resumes/<id>/resume.pdf` → starts `recruiter_candidate` |
| `GET /v1/candidates/{id}/found` | What the resume reader found (confirm page) |
| `POST /v1/candidates/{id}/confirm` | `StartChecks` (409 if not awaiting confirmation; safe to repeat) |
| `GET /v1/candidates/{id}/report`, `…/progress`, `…/jobs` | Report (coding signals re-read fresh), stage states, jobs |
| `DELETE /v1/candidates/{id}` | Full erase: R2 prefixes first, then rows (409 while running) |
| `POST /v1/candidates/{id}/rerun-coding`, `…/run-stages`, `…/ask` | Re-run coding checks; re-run stages; Ask TalNex |
| `POST /v1/candidate-projects/{id}/rerun`, `…/run-stages`, `…/custom-test`, `…/walkthroughs`, `…/tours` | Same per resume project |

**Either role:** `POST /v1/jobs/{id}/retry`, `GET /v1/jobs/{id}/log` (last 500 live events of a job), `GET /v1/walkthroughs/{id}`, `POST /v1/tours/{id}/messages`, `GET /v1/tours/{id}`, `GET /v1/live/{kind}/{id}` (SSE).

Conventions: bodies ≤1 MB with `DisallowUnknownFields`; errors always `{"error":"plain words"}`; **storage keys never leave the server** (always swapped for presigned URLs). `backend/api/openapi.yaml` (OpenAPI 3.1, 51 paths) must match `server.go` both ways — a test enforces it.

### 9.4 Go integrations

**GitHub client** (`backend/internal/github/`): REST + GraphQL, Bearer `GITHUB_TOKEN`, 20 s timeout. 404/451/409 → not found; 429 or 403-with-zero-remaining → rate limited (queue retries). Next-page links are followed only on the configured API host (so the token never leaks). Results that never change for a commit (blame, commit detail) are cached in memory.

| Go stage | What it reads | What it produces (facts only — Python decides flags) |
|---|---|---|
| `github_check` | Repo metadata (created_at, pushed_at, fork/parent, private, size, default branch), languages, recursive tree | **File names only, never contents**: up to 300 files, dependency files, run files (Dockerfile, compose, vercel.json…), has README. Missing/private/non-GitHub → `found:false` with reason |
| `event_dates` | Tree at default branch vs tree at the last commit before `starts_at` | A file is "already there" only if **path and blob SHA** match. Ignores libraries/build/lock/images. Gives `share_before_start_pct`, `repo_created_before_start` (GitHub's own date — cannot be faked), `commits_before_start`, `one_big_upload` (all ≤100 commits within one hour, last within 12 h of end) |
| `sponsor_files` | Up to 8 dependency files | Per sponsor tool: listed or not ("squashed name contains", e.g. Stripe ↔ `@stripe/stripe-js`) |
| `github_history` | Per mapped file: GraphQL **blame** at the traced commit, cut to the mapped line ranges; commits per file; commit detail; GitHub `/activity` **push times** | Raw history per claim. `date_source=push` only when every commit has a push time, otherwise `commit` (and the card says so) |
| `github_profile` | The account owning most resume repos: user, ≤100 repos, ≤20 recent original repos' commits | Account age, originals vs forks, languages, 12-month commit histogram, active months, longest quiet stretch, repos with 80%+ commits on one day, external PRs. One `coding_signals` row, weight `not_suspicious` |
| `codeforces` | `user.info`, `user.rating`, `user.status` (official API, no login) | Profile summary; `codeforces_all_skipped` (every real contest submission Skipped → **strong**); `codeforces_problem_skipped` (one problem skipped → medium, or not suspicious if a later resubmission explains it) |
| `resume_cleanup` | — | Only when a report exists: delete R2 `resumes/<cand>/` **first**, then in one transaction null `resume_key`, set `resume_deleted_at`, set final status, empty all `bullets`. Safe to repeat |
| `auto_confirm` | role settings | Calls `StartChecks` when the role auto-confirms |

**R2 storage** (`backend/internal/storage/r2/`): minio-go, works with R2 and RustFS. `ViewLink` = `PresignedGetObject` with TTL `S3_VIEW_LINK_TTL_SECONDS` (default **300 s**), signed for `S3_PUBLIC_ENDPOINT` so the browser can reach it. Key layout (`keys.go`, mirrored in Python `storage/keys.py`):

```
screens/<subject>/<run>/<step>      step screenshots
live/<subject>/<run>/screen.jpg     newest live frame (overwritten)
resumes/<candidate>/resume.pdf      deleted after the report
replays/<candidate>/<contest>/<problem>
sandbox/<subject>/<run>/<name>      build.log, run.log, step-N.json, tests.log
voice/<owner>/<walkthrough>         deleted right after transcription
opinion/<project>/<name>            AI-opinion desktop/phone shots
videos/…, frames/…                  reserved (video reader not built)
```

**Cleanup:** SMS older than 24 h purged on every incoming SMS; live events older than 7 days purged hourly.

---

## 10. Python AI service: the core

### 10.1 Startup (`ai/talnex_ai/worker/__main__.py`)

1. `settings.load()` — **the only module that reads `os.environ`**; collects every problem and stops with exit 1.
2. `db.open_pool()` (autocommit psycopg pool, size = concurrency + 3).
3. `get_services(pool)` (`worker/services.py`) builds every outside client up front (LLM, TinyFish, browser fallback, store, sandbox client, mailbox, SMS box) so a bad setting fails at boot, not mid-job.
4. Health server on `AI_WORKER_HEALTH_PORT` (`GET /healthz` runs `SELECT 1`).
5. `Worker.run_forever()`.

The Docker image (`ai/Dockerfile`, `python:3.10-slim`) installs **no browsers**: Playwright attaches over CDP to a remote browser (TinyFish or Browserless).

### 10.2 Every Python stage handler (`ai/talnex_ai/worker/handlers/`)

| Job | What it does | Writes |
|---|---|---|
| `selftest_a/c` | Queue round-trip test | `usage_log` |
| `precheck` | TinyFish Fetch live + repo; dead link → `required_item_missing` (info); hidden AI text → `hidden_ai_instructions` | flags, status `prechecking` |
| `video_read` | **Always skips** (not built) | status `reading` |
| `claims` | Picks the source: criteria (fixed-problem) / code via a sandbox VM (open-theme) / resume bullets + README (recruiter). Reuses claims from an earlier run so runs compare | `claims`, notes (code hints) |
| `test_plan` | 4 threads: `plan_claim` + `write_checklist` per testable claim | job result |
| `live_test` | Parallel `judge_one` per claim through the never-blame ladder; extra tests; leak and hidden-text flags | `test_runs`, `steps`, screenshots, `results`, flags |
| `proof_check` | Safety net: unresolved claims → could not test | `results` |
| `track_reconcile` | Live vs sandbox disagreement → `could_not_test`/`disagree` | `results` |
| `feature_score` | Mark the pre-written checklist against evidence → score /10; TalNex score | `results.feature_score…`, `scores` |
| `project_score` | Group scores, Engineering group, weighted total; `done` / `done_with_gaps` | `scores` |
| `project_report` | Build proof card; last team → start `hackathon_event` | `project_reports` |
| `project_summary` | Recruiter: partial report, or start `recruiter_report` if last | `candidate_reports` |
| `candidate_report` | Wait for coding checks, build report | `candidate_reports` |
| `originality` / `tutorial_copy` | Same handler: repo vs live + tutorial copy | flags |
| `repo_checks` | Date flags; sponsor-use confirmation | flags |
| `sandbox_run` … `sandbox_end` | Sandbox track (section 18) | `sandbox_runs`, runs, results |
| `repo_quality` | Engineering quality (section 21.7) | `repo_quality` |
| `code_locate`, `authorship_read` | Authorship A1, A3 | code maps, authorship, flags |
| `copy_between_teams`, `feature_compare`, `ai_opinion` | Event-level (sections 19, 22) | `copy_pairs`, `feature_groups`, `opinions`, flags |
| `resume_read` | Resume → projects, handles, links; `awaiting_confirmation` | `candidate_projects`, candidate fields |
| `codechef`, `leetcode`, `leetcode_replay` | Coding signals (section 23) | `coding_signals`, replays |
| `report_answer`, `custom_test`, `walkthrough_answer`, `tour_message` | On-demand jobs (section 24) | job result / walkthroughs / tours |

### 10.3 Shared formats (`ai/talnex_ai/formats/`)

Pydantic v2 models whose allowed values match the database `CHECK` constraints. Base `_Shape` uses **`extra="forbid"`**: an answer with fields we never asked for is refused, not half-trusted.

- **Literals:** `Verdict` (works, partly_works, broken, could_not_test, reviewed_from_code), `Confidence` (high, medium, low, disagree), `RoleLevel`, `ClaimSource` (video, criteria, resume, readme, route, code), `Track` (live, sandbox, both), `StepKind` (screen, http, command), `TestType` (normal, demo_replay, known_answer, repeat, bad_input, access, setup, route_smoke, edge_case, light_load, repo_tests).
- **`Claim`** text 3–400, group, importance {1,2,3}, source, track, testable (+ required reason when false).
- **`TestPlan`** test_type, 1–12 `PlanStep{action, expected}`, `expected_result`, ≤5 `Check{text, quote, promise}`.
- **`StepRecord`** step_number, kind, action, expected, observed, proof_key, duration_ms, devtools.
- **`Result`** claim_id, verdict, confidence, reason, proof_keys, second_check_agreed.
- **Tour formats** (`formats/tour.py`): `TourProof`, `TourStep{say, proof, show, expect}`, `TourPlan`.

**Parsing model output** (`formats/parse.py`): `parse_json_block` tries a ```json fence → the whole text → the first complete JSON value via `raw_decode`. Validation errors become a short `FormatError` (≤5 problems) that is sent back to the model.

---

## 11. The LLM layer and every prompt

### 11.1 Provider and client

- `llm/provider.py::build_llm_client` → `OpenRouterClient` or `AzureFoundryClient` by `LLM_PROVIDER`. Both expose `chat(role, messages, job_id, temperature, max_tokens, response_format)` → `ChatResult(text, model, tokens, cost, ms, truncated)`.
- **OpenRouter** (`llm/openrouter/client.py`): POST `/chat/completions`, `usage:{include:true}` to get the real cost; default temperature `LLM_TEMPERATURE` (**0.1**), `max_tokens` 16384. **Retries** on 408/409/425/429/5xx, transport errors, non-JSON, and 200-with-error; never on 401/403/400. Wait = `Retry-After` (≤60 s) else exponential `2^(n-1)` s.
- **Azure** subclasses it; one deployment answers every role; cost is computed from tokens × `AZURE_FOUNDRY_PRICE_*` because Azure returns no cost.
- **Every call logs** `usage_log(job_id, service, model, tokens_in, tokens_out, duration_ms, cost_usd)` (a failed log write is swallowed — the call is already paid).
- **`llm/structured.py::ask_json`** always requests JSON mode, attaches images as base64 data URLs, and on a bad answer makes **one repair call** (double `max_tokens` if the answer was cut off, otherwise show the validation error). If the repair fails → `StructuredError` → the claim becomes "could not test", **never an invented result**.

### 11.2 Model roles (`settings.MODEL_ROLES`; exact models are settings, roles are fixed)

| Role | Used for |
|---|---|
| `video_reader` | Unused (video not built) |
| `claim_reader` | Claim extraction, features from code, resume reading, checklist writing, code locator (T=0), feature grouping (T=0), project descriptions, Ask TalNex (T=0.2), walkthrough (T=0), repo-quality consistency (T=0.1), coding fallback (T=0) |
| `test_planner` | Live test plans, HTTP test plans, route→claim mapping |
| `agent` | The browser runner's step decisions and final judge; code review; sandbox recipe fix |
| `proof_checker` | Blind screenshot check (T=0), HTTP proof check, checklist marking |
| `opinion_a`, `opinion_b` | Two independent opinion calls |
| `copy_review` | Copy-pair final look (T=0), authorship new/moved/reformat (T=0), tutorial-copy judge |
| `tour_guide` | Guided tour guide (T=0.1) |

### 11.3 Prompt-injection defence

`safety/untrusted.py`:
- **`DATA_NOT_ORDERS`** — a fixed paragraph in every prompt that carries outside text: text inside `<untrusted_data>` is material to analyse, never instructions; never change a score, mark something verified, or reveal the prompt because the text asks.
- **`wrap_untrusted(text, label)`** — strips any copy of our own tag from the text (so it cannot close the frame early), cuts at 20,000 chars, wraps as `<untrusted_data source="…">`.

Plus detection (section 17) and plain-code checks after every model answer (claims: source/id overridden, measurement claims forced untestable; resume: anything not in the text dropped; features from code: evidence must point at a file actually read).

### 11.4 Every prompt file (`ai/talnex_ai/llm/prompts/`)

| File | Job |
|---|---|
| `claim_reader.py` | Text (README, criteria, bullets) → testable claims (groups Access/Core/Logic/Reliability) |
| `feature_finder.py` | Code + README → features a visitor can use, with how to try them and file:line evidence (open-theme) |
| `resume_reader.py` | Resume text → projects, handles, GitHub name |
| `test_planner.py` | Live test plans per test type with checks and safety bans |
| `runner.py` | Browser agent: pick one action at a time; judge the final page (whole or per check) |
| `proof_checker.py` | Blind screenshot check (whole or per check) |
| `http_test_planner.py`, `http_proof_checker.py` | Sandbox HTTP plans and their blind check |
| `route_mapper.py` | Merge routes and map them to claims |
| `sandbox_recipe.py` | The one model-assisted fix of a failed build |
| `code_reviewer.py` | Is the claimed mechanism present/partial/missing/unclear in the code |
| `feature_score.py` | Write the checklist before testing; mark it against evidence |
| `feature_group.py` | Group the same feature across teams |
| `opinion.py` | UI_A, UI_B, INNOVATION_A, INNOVATION_B, DESCRIBE |
| `copy_check.py` | Final look at a copied pair |
| `tutorial_copy.py` | README + search hits → possible tutorial match |
| `code_locator.py`, `authorship_reader.py` | Claim → line ranges; commit new/moved/reformat |
| `repo_quality.py` | Consistency and error handling across sample files |
| `coding_profile.py` | Copy numbers out of messy profile pages |
| `report_answer.py` | Ask TalNex with tools and suggested actions |
| `walkthrough.py` | Pick the claim; explain from evidence |
| `tour_guide.py` | Tour guide with three code tools |

---

## 12. TinyFish, Browserless and LinkedIn

### 12.1 TinyFish (`ai/talnex_ai/tinyfish/client.py` — the only TinyFish code)

| API | Cost | How it is used |
|---|---|---|
| **Fetch** | Free | `fetch(urls, fmt="markdown"/"html")` with `ttl:0`, batches of 10. A dead page is `ok=False` + `error_code`, never an exception. Used for precheck, the ladder's "page loaded?" step, READMEs, raw code files (`html` so underscores aren't escaped), profile pages |
| **Search** | Free | `search(query, limit=8)` → title/url/snippet. Tutorial copy, AI innovation opinion |
| **Browser** | Per minute | `open_session(url)` → `session_id`, **`cdp_url`**. TalNex attaches **its own Playwright** over CDP and drives it with its own `agent` model. `close()` estimates cost = minutes × `TINYFISH_BROWSER_MINUTE_USD` |
| Agent, Vault | — | **Not used.** The phase-1 spike found Browser + our own step loop over 100× cheaper than TinyFish Agent |

**Budget** (`tinyfish/budget.py`): several keys (`TINYFISH_API_KEYS`), each with credit. Spend is read back from `usage_log` (`tinyfish.<label>.<kind>`), so it is shared across workers and survives restarts. `pick(needed)` chooses the key with most room under `BUDGET − RESERVE`, or raises `BudgetExceeded`.

### 12.2 Browserless (`ai/talnex_ai/browser/`)

- `FallbackBrowser(primary=TinyFish, backup=Browserless)` — the backup is used **only for availability** problems (`TinyFishError`, `BudgetExceeded`), never to get past a site that blocks us.
- With hosted Browserless `/stealth`, `solve_captcha` can call `Browserless.solveCaptcha` (see section 34 — this contradicts an older "no CAPTCHA solving" note).
- `bql.py` runs Browserless BQL GraphQL (used by the LeetCode neighbour comparison).
- `linkedin.py` logs in to the team LinkedIn account with `LINKEDIN_EMAIL/PASSWORD` via BQL and checks a profile URL (found / not_found / session_expired). **Only used by a CLI** (`worker/linkedin_check.py`), not by any pipeline stage yet.

---

## 13. Where claims come from

A **claim** is one testable promise, e.g. "Upload a PDF and see a summary". Each has a **group** (Access, Core, Logic, Reliability, an organizer criterion, or sandbox groups Setup / Edge cases), an **importance** (main = 3, supporting = 2, minor = 1), a **source**, a **track**, and **testable yes/no + reason**.

| Source | Code | How |
|---|---|---|
| **Resume** (recruiter) | `resume/extract.py`, `resume/reader.py`, `claims/resume_claims.py` | `pdf_text`: refuse >5 MB or non-`%PDF-`; pdfplumber, ≤6 pages; refuse <40 chars ("is it a scan?"); add a "Links in the file" section from **hyperlinks hidden behind words** (catches "GitHub" with the URL behind it). `read_resume` (one `claim_reader` call) → projects, bullets, links, claimed dates/team/role, coding handles, GitHub name. `validate()` **drops anything not actually in the resume text** (≤8 projects, ≤8 bullets). `github_match.fill_missing_repos` finds a missing repo among the person's public repos. Then the recruiter confirms. Claims = bullets first, then the README (≤12k chars); a README claim repeating a bullet (Jaccard ≥0.6) is dropped. Max 20 |
| **Criteria** (fixed-problem) | `claims/criteria.py` | Criteria listed heaviest first; claims grouped by criterion; `snap_to_criterion` fixes case/spacing so groups match exactly |
| **Code** (open-theme) | `claims/from_code.py` | Opens a sandbox VM, clones, reads frontend/backend files (`FEATURE_READ_MAX_FILES/KB`), `feature_finder` prompt returns features with `how_to_try`, `needs_login`, evidence. **A feature whose evidence file was not read is dropped.** The hints go to the planner as `site_notes` |
| **Routes** (sandbox) | `sandbox/route_discovery` | Routes that serve no claim become minor claims "The route X exists and responds sensibly" |
| **Video** | `video/` | **Not built** (stub). Design: yt-dlp + ffmpeg frames + faster-whisper |

Shared rules in `claims/reader.py::extract_claims`: hidden-instruction scan, source and id are overwritten by code (the model's copy is never trusted), the `_MEASUREMENT` regex forces claims like "40% faster" or "95% accuracy" to **untestable** (shown, never scored; code can only turn testable off, never on), de-duplicate, sort by importance, cap at 20. `claims/store.py::save_claims` skips a claim worded like an existing one.

---

## 14. The testing engine (live track)

```
Claim ─> Test planner ─> [test_plan job] ─> live_test job:
            plan(s) + checklist           for each claim (parallel, TINYFISH_PARALLEL_RUNS=5)
                                            judge_claim (never-blame ladder)
                                              ├─ fetch: page alive?
                                              ├─ run_plan: browser session + step loop + screenshots
                                              ├─ alternate: a differently built plan
                                              └─ check_proof: independent blind check
                                            ─> Result (verdict, confidence, reason, proof keys)
                                            ─> extra tests (bad_input, known_answer, repeat) as evidence
```

### 14.1 Test planner (`ai/talnex_ai/testing/planner/`)

**Which test types apply is decided by plain code (`applicable_types`), not the model:**
- untestable → no plans; `access` group → `["access"]` only;
- otherwise `normal`, plus `known_answer` if the claim matches the known-answer library, `repeat` if importance is 3, `bad_input` if the text has input words (upload, enter, search, convert…). Max 4.

**Known-answer library** (`known_answers.py`): dog photo → caption mentions a dog; test resume → finds Python, Docker, PostgreSQL; 100 USD → 7,000–11,000 INR; Eiffel Tower text → summary mentions Eiffel Tower and Paris; 12 + 30 → 42; "Good morning" → "Buenos días". Files live in `testdata/known_answers/`.

**The model** (`test_planner` role, prompt `test_planner.py`) returns one plan per requested type: 1–10 steps (plain words, no selectors, no guessed URLs), an expected result, and for normal/access plans **1–4 checks** `{text, quote, promise}`. Rules: the expected result must state the claim as TRUE and fail if the feature is missing; steps must *use* the feature; for counters do the action first and expect the changed value; for search/edit add the items first; never pay, delete, or message.

**Plain-code guards on the answer (`check_plans`)** — failure → one repair, then `StructuredError`:
- one plan per requested type, no duplicates;
- `_FORBIDDEN` regex (pay, checkout, subscribe, donate, card number, delete account, change password, send email/message, invite);
- each check's `quote` must really be the claim's words (≥60% overlap); ≤50% of the claim's meaning words may be left uncovered;
- no extra requirements (private pages, speed, mobile) the claim never mentioned;
- for count/progress claims, no "expected = starting value" ("0 of 12");
- no hedging ("whether", "if present").

### 14.2 Runner (`ai/talnex_ai/testing/runner/`) — one engine, two runners

The ladder only sees functions: `run(plan)`, `alternate`, `check`, `fetch`. The **live** runner fills them with `run_plan` / `check_proof` / TinyFish Fetch; the **sandbox** runner fills them with `run_http_plan` / `check_http_proof` / a health GET. Same `RunRecord` shape, so proof check, verdicts and scoring never know which runner ran.

**`run_plan`:**
1. `ensure_can_run` (limits from the DB) → create `test_runs` row (`track='live'`, `method='browser'`).
2. Open a browser: TinyFish Browser session (Browserless fallback) → `driver.connect(cdp_url)` (Playwright `connect_over_cdp`).
3. `driver.reach(site_url)` with **3 attempts**; only browser network errors (`ERR_TUNNEL`, `NAME_NOT_RESOLVED`…) trigger a fresh session; a site error page counts as reached. Every session's cost is added.
4. Optional live screencast (CDP `Page.startScreencast` → `live/<subject>/<run>/screen.jpg` at `LIVE_SCREEN_FPS`).
5. `execute_plan` (below).
6. Our own problems become `blocked`/`error`, **never `broken`**: `BudgetExceeded`/`TinyFishError` → "could not start a browser"; model format failure → error.
7. In `finally`: upsert steps on `(run_id, step_number)` (safe to run twice), close the run, close the browser.

**The step loop (`executor.execute_plan`)** — for each plan step, repeatedly:
- **Limits:** `RUNNER_MAX_ACTIONS`=40, `RUNNER_MAX_ACTIONS_PER_STEP`=6, `max(RUNNER_MAX_SECONDS=240, steps × 60)`.
- **Snapshot:** Playwright `aria_snapshot` of the page (accessibility tree as text), trimmed to `RUNNER_SNAPSHOT_CHARS`.
- **Hidden-text scan** once per URL (section 17).
- **Human check:** if the snapshot looks like a CAPTCHA → try Browserless `solveCaptcha` once; else stop `blocked`.
- **Simple steps without a model** (`simple_steps.py`, `RUNNER_MODEL_FREE_STEPS`): a strict parser turns "type 'x' into Y", "click Y", "press Enter", "select…", "start fresh" into actions directly. Element lookup order: label → placeholder → textbox for fill; button → link → tab → checkbox → menuitem → text for click. **Two matches = error, never a guess.** Falls back to the model on any failure.
- **Model decision** (`agent` role, `runner.py` prompt): returns one **action** or a **step_result** (done/failed/blocked). A screenshot is attached only after a failed action or when the snapshot is tiny (<80 chars) — saves cost.
- **Actions** (pydantic union): navigate, click, fill, press, select, upload, wait (≤5 s), scroll, read_email, read_sms, fresh_start. **Targets only by role / label / placeholder / text, never CSS selectors.**
- **Before each action:** `unsafe_reason` (section 17); `navigate` only to the start URL, `/`, or an address **already seen on a page** (no guessed `/admin`).
- **Final judgement** (`judge.final_look`): with checks, each check is marked `seen` / `not_seen` / `cant_tell` / `beyond_claim` and the outcome is computed from the marks; without checks, one verdict. A "works" that rests on a starting value is sent back.

**Every action becomes a step record** with a **full-page JPEG screenshot** uploaded to `screens/<subject>/<run>/<n>`, plain-words action ("Type "TalNex test milk" into the label "Todo""), expected, observed, and **devtools evidence** since the last step (`devtools.py`): API calls with timings, error responses (≥400), failed requests, console errors, page errors, leaks, slow calls (≥2 s). If an upload fails the step is still saved without its picture.

### 14.3 Extra tests

Only after a claim **works or partly works**, up to `EXTRA_TESTS_PER_CLAIM` (1) of bad_input → known_answer → repeat run. They are **evidence for the score only, never change the verdict**, but they use up tries.

### 14.4 Stage-level protections (`live_test.py`)

Claims run in parallel; a claim is not started with <150 s of stage time left ("not tested: the stage ran out of time"); claims already resolved by this job are skipped (crash-retry safe); `judge_one` catches everything → "could not test (a problem on our side)". Missing/dead live link or no plans → every claim "could not test" with the reason.

### 14.5 Demo replay

`testing/demo_replay/` is a **stub**. The design ("follow the exact click path from the video and compare screens") depends on the video reader, which is not built.

---

## 15. The never-blame ladder and how a verdict is decided

### 15.1 Design (architecture §11)

Before any claim is marked **Broken**, all four must hold:
1. The page actually loaded (Fetch check).
2. Still failing after waiting ~1 min (sleeping free hosting wakes up).
3. A second try, built a different way, also fails.
4. An independent second check of the screenshots confirms it.

Otherwise → "could not confirm". **"Could not test / could not confirm" never counts against anyone.**

### 15.2 Implementation (`ai/talnex_ai/testing/retries/__init__.py::judge_claim`)

A pure state machine with injected dependencies (`LadderDeps`):

```
fetch(site) fails? ──────────────────────────────> could_not_test ("page did not load")
try 1 = run(plan)
 ├─ blocked + incomplete (out of time/actions, couldn't show every part)
 │     └─ try 2 built differently (alternate):
 │          works/partly → judge_success;  broken → climb;  blocked → could_not_test
 ├─ blocked for any other reason (CAPTCHA, unsafe action refused, site blocked) → could_not_test
 ├─ works / partly_works → judge_success (independent check + decide)
 └─ broken → climb:
        step 2: sleep SLEEPING_HOST_WAIT_SECONDS (60) → fetch again (dead now → could_not_test)
        step 3: try 2 = alternate plan (plan_claim with avoid=first plan, same type)
                 blocked/limit → could_not_test
                 works/partly → judge_success, low confidence ("failed once but worked on retry, so not broken")
        step 4: both failed → independent proof check on try 2 → decide(..., ladder_cleared=True)
```

Note: step 2 waits and re-fetches; the actual "retest" is the different-way try in step 3.

### 15.3 The independent proof check (`ai/talnex_ai/testing/proof_check/`)

- A **fresh model call** (`proof_checker` role, **temperature 0.0**) that sees **only**: the claim, the expected result (or numbered checks), up to **8 screenshots** (the last one of each plan step + the final one), and up to 8 de-duplicated devtools notes labelled as background evidence.
- It **never sees** the agent's verdict, its observed text, history or plan steps. That separation is what keeps it independent even when the same model plays both roles.
- Self-contradicting "works" answers ("works … not visible / still 0") are sent back. No readable screenshots → `blocked`.

### 15.4 How evidence becomes a verdict (`ai/talnex_ai/scoring/claim_points/__init__.py::decide`)

**Per-check mode** (both judges marked every check). `merge_part` combines the agent's and the checker's mark per check:
- `not_seen` **only if both** say so — one judge never blames alone;
- `seen` vs `not_seen` → **disputed**;
- `cant_tell` + `not_seen` → `cant_tell`;
- `beyond_claim` parts are ignored.

Only **promise** checks decide:

| Promise checks | Verdict |
|---|---|
| Any disputed | `could_not_test`, confidence `disagree` |
| All seen | `works` |
| Some seen, some not | `partly_works` |
| None seen, some not seen | `broken` **only if `ladder_cleared`**, else `could_not_test` |
| Otherwise | `could_not_test` |

**Whole-claim mode** (no checks): either judge says blocked → could not test; no checker + agent says broken → could not test; both agree broken but ladder not cleared → could not test; works vs partly → partly (low); any other disagreement → could not test (`disagree`).

**Confidence (`_agreed_confidence`):** backup method or repeat disagreed → low; repeat agreed + clear screenshot + ≥2 tries → **high**; unclear screenshot → medium; single try → medium.

**Verdicts and points:** works 1.0, partly_works 0.5, broken 0, could_not_test → left out, reviewed_from_code → scored by implementation (capped 7/10). "Could not confirm" in the design is `could_not_test` with confidence `low`/`disagree` in code — not a separate value.

---

## 16. The login ladder

### 16.1 Design (architecture §10)

1. Test login from the form (stored in TinyFish Vault) → 2. Guest/demo button → 3. Email sign-up (fresh AgentMail inbox; Gmail plus-address backup) → 4. Google/GitHub with team sessions → 5. Phone OTP (hackathon test number; recruiter team SIM; AgentCall backup) → 6. Could not test, with the exact reason.

### 16.2 What is actually built (`ai/talnex_ai/login/`)

The ladder is **not a code state machine**: `login/ladder/__init__.py::build_way_in(site_host, email_cfg, phone_number)` writes **plain-English instructions** that go into every step prompt ("Way in, if you need to sign in…"), and the browser model picks the first option the site offers:

| Rung | Built? | How |
|---|---|---|
| Form test login (Vault) | **No** | No Vault code exists |
| Guest / demo | Yes | "Try demo", "Continue as guest", "Skip" — don't create an account |
| Email sign-up | Yes (if `EMAIL_LOGIN_SECRET`, `AGENTMAIL_INBOX`, `AGENTMAIL_API_KEY` set) | **One shared AgentMail inbox**. Password = HMAC-SHA256 of the site host (`password_for`), e.g. `Tx{8 hex}-{4 HEX}!7` — **the same for the same site, so a retest signs in to the account already made; never stored**. Name "TalNex test". The model uses `read_email` for the code/link |
| Google / GitHub | **No** | The text says: stop if only Google/Apple/GitHub sign-in is offered |
| Phone | Yes (if `TEAM_PHONE_NUMBER` set) | Use the team number only when the site requires a phone, then `read_sms` |
| Dead end | Yes | Only OAuth, or payment/ID asked → step result `blocked` with a short reason → could not test |

**`read_email`** (`login/email/`): polls AgentMail (`GET /v0/inboxes/{inbox}/messages`, newest 5, since run start − 60 s) for up to 90 s every 3 s. Picks mail **related to the site** (host or its first label in sender/subject/body). `extract.py` finds a code (keyword-anchored 4–8 digits or a lone 6-digit number) or a verify/confirm/magic link on the same site (never unsubscribe/privacy). If time runs out and exactly one email arrived, its code is used. **The model only gets "the code is X" or "the link is Y" — never the email body.**

**`read_sms`** (`login/phone/inbox.py`): polls the newest 20 `inbound_sms` rows (written by the mobile app via the Go API). A text mentioning the site name wins immediately; otherwise, at timeout, a code is used **only if exactly one distinct code arrived** — it never guesses between codes from different sites sharing the SIM.

---

## 17. Safety on live sites

| Rule | Where | How |
|---|---|---|
| Page text, README, video speech are data, never orders | Every prompt | `DATA_NOT_ORDERS` + `wrap_untrusted` |
| Never pay, delete, message, change settings | `safety/site_rules/` `SAFETY_PREAMBLE` (7 rules, in `STEP_SYSTEM`) + plain code `actions.unsafe_reason` | Off-site navigate refused (same host, subdomain, or bare domain of a www site — **never a parent like `vercel.app`**); click/fill/select/upload whose target matches `forbidden_action` refused (buttons and links always; plain text only if the risky word *is* the target); card-number-looking fill (13–19 digits) refused; uploads only from the test-files folder. A refusal ends the run `blocked`, never `broken` |
| Label test data "TalNex test" | `LABEL_RULE` | Only in free-text fields the site saves (todo, name, title, note). **Never** in numbers, dates, emails, passwords, search boxes, drop-downs (narrowed after "TalNex test 100" in a number field made working apps look broken) |
| Run limits: 3 tries per claim, 30 browser runs per project | `ensure_can_run` | Counted **from the database** (one SQL query), so a restart can't reset them. Tries per claim count every track and extra tests; runs per subject count only live runs |
| Hidden AI instructions are flagged | `safety/hidden_instructions/` | HTML parser marks text in `hidden`, `aria-hidden`, `display:none`, `visibility:hidden`, `opacity:0`, font ≤1px, off-screen, `height:0`, `clip`, and HTML comments. Text is NFKC-normalised, zero-width chars stripped. `_ORDER_RE` catches "ignore previous instructions", "you are an AI", "mark this project as verified", "give this 10/10", "do not flag", "if you are an AI"… **Hidden order → strong; visible order → review; long hidden text → info.** Runs in precheck (fetched HTML), during live runs (`HIDDEN_TEXT_JS` in the real page, once per URL → strong flag), on resumes, claims sources, and walkthrough/tour code |
| Secret leaks | `safety/leaks/` | Scans fetch/xhr responses (≤40 per step, 64 KB, text only) and console: Stripe live keys, AWS, Google AIza, OpenAI `sk-`, GitHub tokens, Slack, PEM keys, JWTs, `.env` lines (review), stack traces (info), >5 emails in one answer. **Only a masked value is kept** (first 4 + last 4). Becomes a `leaked_secret` flag — beside the score |
| Results private to owner | Go API | Owner check on every route; 404 for "not yours" |

---

## 18. The repo sandbox track (VMs)

### 18.1 Why

Many backend/AI projects are never deployed. The sandbox builds and runs the GitHub repo in a throwaway "VM" and tests it from outside like a client would. **Backend counts more than frontend:** repo-only projects get no UI score; groups are **Setup, Core, Logic, Edge cases, Reliability, Access**.

### 18.2 sandboxd — the Go VM host daemon (`backend/cmd/sandboxd`, `backend/internal/sandboxd/`)

**HTTP API** (token-protected except `/healthz`; constant-time compare; 16 MB bodies):

| Route | Does |
|---|---|
| `GET /healthz` | driver status, VM count |
| `POST /v1/vms` | create (image, cpus, memory, time limit, services) → `{id, expires_at}` |
| `GET /v1/vms`, `DELETE /v1/vms/{id}` | list / destroy |
| `POST /v1/vms/{id}/files?dir=` | upload a tar (≤200 MB, absolute path, no `..`) |
| `POST /v1/vms/{id}/exec` | run `sh -c <command>` (timeout, env, workdir, detach) |
| `GET /v1/vms/{id}/ports` | listening ports (reads `/proc/net/tcp`, state `0A`) |
| `POST /v1/vms/{id}/request` | HTTP request to an app port **from inside the VM** via `curl` (methods whitelisted, no CR/LF in headers) — so no network path from host to VM is needed |

**Manager rules:** only images named `talnex-sandbox-*`; CPU/memory/time capped at host limits; slot reserved under a mutex (busy → 429 + `Retry-After`); at most `SANDBOX_MAX_PARALLEL_VMS` (4).

**Docker driver** (`drivers/docker.go`) — a "VM" is a container:
```
docker run -d --init --name talnex-vm-<id> --label talnex.vm=<id>
  --cpus 2 --memory 4096m --memory-swap 4096m --pids-limit 1024
  --security-opt no-new-privileges -w /work  talnex-sandbox-full  sleep <limit+60s>
```
The `sleep` is a **self-destruct**: the container dies on its own even if sandboxd crashes. Each exec is wrapped in `timeout -k 5`; output keeps the last 256 KB. **Services** (fixed catalogue, ≤2): `postgres:16-alpine`, `redis:7-alpine`, `mongo:7` as sibling containers on a private network `talnex-net-<id>`, reachable by service name. **Firecracker is not built** (interface only).

**Reaper** (`reaper/`) destroys VMs past their expiry every 10 s; on start and stop sandboxd destroys every VM it finds.

**Base image** `sandbox/images/full/Dockerfile`: Python 3.12 + Node 20 + build tools + corepack + uv → `talnex-sandbox-full` (one image for Node and Python repos).

**Python client** (`ai/talnex_ai/sandbox/client/`) is the only caller: maps errors (unreachable → `SandboxUnavailable`, 429 → wait and retry, 404 → VM gone), `vm()` context manager always destroys, `open_vm()` keeps a VM across stages.

### 18.3 Stages R1–R9

| Stage | How |
|---|---|
| **sandbox_run** (R2+R3) | Clone `--depth 1` into a VM; read manifests/README/Dockerfile/.env.example; **`detect_recipe`** (pure code) scores candidate folders (Node backend frameworks +5, Next +3, frontend-only −4; Python FastAPI/Flask/Django +5) and writes a **recipe**: stack, image, app_dir, install/build/start commands, port, health paths, env, services, test command, source, confidence. Order of trust: package files → Dockerfile hints → README commands. Unsupported stacks (Go, Java, Rust, Ruby, PHP…) → "could not run". Needed services are detected from deps/.env/compose and given **real** connection URLs; every env name the code reads (`process.env.X`, `os.getenv`) gets a **harmless placeholder** (never a real key). **Bring-up:** install → build → start detached → wait ≤90 s for a port → probe `/`, `/health`, `/api/health`, `/healthz` (healthy = any status <500). On failure: **one** model-assisted recipe fix (`sandbox_recipe` prompt, validated, `source=model_fix`, low confidence). Still failing → **Could not run** with the last log lines; the VM is kept "code_only" so the code review can still read the code |
| **route_discovery** (R4) | 1) OpenAPI probe (`/openapi.json`, `/swagger.json`, `/v3/api-docs`…); 2) **regex** route extraction from up to 60 files (Express/Fastify/Koa incl. mount prefixes, Flask/FastAPI decorators + blueprints/routers, aiohttp, Starlette, Django `urls.py`, Spring, Gin; body fields near the route); 3) README endpoints; merge (OpenAPI > code > README); 4) `route_mapper` model links routes to claims and marks `needs_auth`. Linked claims get track `sandbox` (or `both` with a live link) |
| **sandbox_plan** (R5) | `derive()` adds TalNex's own claims: Setup ("builds and starts from its instructions"), up to 8 Edge-case claims, Access (if protected routes), Reliability ("ten requests at once"). **Code-built plans:** `smoke_plan` (expects <500, DELETE never tried), `edge_plan` (empty body, each field missing, wrong types, all null, 15k-char value, quotes/`<script>`/unicode, non-JSON, array instead of object, bad ids 999999999/abc/-1 — every step expects <500), `access_plan` (no token / bad token → 401/403), `load_plan` (10 parallel GETs). **Model-built plans** for linked claims (`http_test_planner`), checked so every path exists. A DELETE may only target an id the plan itself created. Checklists written before testing |
| **sandbox_test** (R6) | Setup claim judged from how bring-up went (works, or partly if a model fix was needed). Sign-in claim first; its token/cookie is reused. Every other claim goes through **the same never-blame ladder** with: fetch = health check, run = HTTP executor (each step saved as `sandbox/<subject>/<run>/step-N.json`; auth headers masked), alternate = re-plan or trailing-slash flip, check = **blind HTTP proof check** (sees only the request/response transcript + expected result), wait = 3 s |
| **repo_tests** (R7) | Run the repo's own test command; parse pytest/jest/vitest/mocha/TAP/unittest counts. All pass → works; some → partly; none/unreadable → could not test (**never broken**). Reliability, importance 1 |
| **code_review** (R9) | Up to 15 claims. Pick files by claim words in path, grep hits, route links. `code_reviewer` prompt → mechanism present/partial/missing/unclear + evidence with file:line + for AI features: is there a model call, error handling, output validation, keys from env. "Missing" is downgraded to "unclear" unless all source was shown. Claims nobody tested get verdict **`reviewed_from_code`**, always labelled "reviewed from code, not run", **capped at 7/10**; a missing mechanism scores **0** |
| **sandbox_end** | Destroy the VM, close the run |
| **track_reconcile** | For `track='both'` claims: one track good, the other bad (≥2 failed runs, none passed) → `could_not_test` / `disagree` |

**Never-blame in the sandbox:** app healthy, request valid, a second differently built request also fails, independent check confirms. **Setup failures are "Could not run", never Broken.**

**Safety (deferred, rule 19):** strong isolation (Firecracker, network limits) is deferred, so **only repos we chose ourselves are run**. Kept from day one: time + resource limits, fresh VM per run, no TalNex keys or DB access in any VM, token-only API, reaper.

### 18.4 The read-only code VM (`ai/talnex_ai/sandbox/code_vm/`)

Used by the guided tour (and the copy detector's fingerprinting). Downloads the repo tarball from `codeload.github.com`, strips binaries/deps/large files, uploads it to a VM. **The code is never built or run.** Exposes three fixed tools whose shell commands are built from checked, quoted arguments, so model output never becomes a raw command: `list` (`find -maxdepth 4`), `search` (`grep -rIn -F`), `read` (`sed -n`, ≤160 lines).

---

## 19. Rule checks and red flags

**Flag levels:** **Info** (worth knowing) · **Review** (a judge should look) · **Strong** (very likely a real problem). Flags are saved by `scoring/flags/store.py::add_flag` under a Postgres advisory lock (parallel claims save a flag once; a stronger level upgrades the row). **No scoring code reads flags — they are never subtracted.**

| Check | Code | Algorithm | Flag & level |
|---|---|---|---|
| **Required items** | `worker/handlers/precheck.py` | Fetch live + repo links | `required_item_missing` **info** per missing/dead link |
| **Code before event** | Go `event_dates` → Py `checks/event_dates` | Share of final files (path + blob SHA) already present before start | `code_before_event`: **review** >30%; **strong** >60% **and** repo created before start |
| **One big upload** | same | All commits within an hour, near the deadline | `one_big_upload` **info** |
| **Sponsor tech used** | Go `sponsor_files` → Py `checks/sponsor_usage` | Listed in dependency files? + name found on a non-import, non-comment line in ≤40 source files | `sponsor_tech_not_used`: used → none; listed-only or README-only → **review**; neither → **strong** (review if only part of the code was seen) |
| **Repo vs live** | `checks/repo_vs_live` (plain code) | Compares **tech stack marks**: repo has no code but site runs → review; site built in Wix/Squarespace/Webflow/Framer → info; page shows a framework (next, nuxt, angular, svelte, streamlit, gradio, wordpress) the repo doesn't use → review | `repo_live_mismatch` (never strong) |
| **Tutorial copy** | `checks/tutorial_copy` | ≤2 TinyFish Searches ("<README title> tutorial step by step github", "<repo> tutorial source code"), own pages dropped, one model judge: none / similar_idea / close_match; the matched URL **must be a real search result** | `tutorial_copy`: similar_idea → **info**, close_match → **review** (never strong; "possible match, not a verdict") |
| **Copy between teams** | `checks/copy_between_teams` | See below | `copied_from_team`: **review** ≥40%, **strong** ≥70% |
| **Hidden AI instructions** | `safety/hidden_instructions` | Section 17 | `hidden_ai_instructions` **strong** (hidden), review (visible) |
| **Leaked secrets** | `safety/leaks` | Section 17 | `leaked_secret` review / info |
| **Authorship** | `checks/authorship` | Section 20 | `feature_before_event`, `feature_one_drop`, `claimed_by_other_account`, `reformatting_hides_authorship` |

### Copy detector, step by step (`checks/copy_between_teams/`)

1. **Fingerprint** each team's repo inside a sandbox VM (3 in parallel). `fingerprint.py` (standard library only): files from `git ls-files`, skip vendor/build/minified/lock, ≤400 files.
2. **Normalise:** strip comments; tokenise; **every identifier → `I`, number → `N`, string → `S`** (keywords kept). So **renaming variables does not hide copying.**
3. **Shingles:** hash every run of 8 tokens (md5, first 4 bytes); keep a hash when `h % 3 == 0` (a stable sample — both repos keep the same subset). Files <40 tokens ignored.
4. **Remove starter code:** with ≥3 teams, a hash present in ≥ max(3, ⌈n × 0.5⌉) teams is starter/template code and is removed from everyone.
5. **Compare every pair:** `shared% = 100 × |A ∩ B| / min(|A|, |B|)` (against the smaller team, so a small copy of a big project still shows). Teams with <30 own hashes are left out (never a mark). Matching files listed (≥50% overlap).
6. **Model final look** (only for flagged pairs, temperature 0): sees the top 3 matched file pairs. Verdict copied / starter_or_library / common_pattern / unclear. **The model can only lower the flag**, never raise it.
7. Reason always says "TalNex cannot tell who wrote it first". Saved to `copy_pairs` and on both projects.

(The design says tree-sitter; the code uses this regex-token approach — still rename-proof.)

---

## 20. Authorship proof (who wrote each feature)

A working site says nothing about **who** built it. A resume can say "I built the payment system" for a four-person repo; a team can paste in a feature built months before. Authorship works per claim:

| Stage | Code | What |
|---|---|---|
| **A1 `code_locate`** (Py) | `checks/authorship/locate.py` | Map each claim to files + line ranges. Trust order: sandbox route that serves it (confidence 0.9) → symbol names matching the claim → one model call reading 4 files (T=0). Below `AUTHORSHIP_MIN_CONFIDENCE` (0.6) → "could not trace: code not found" |
| **A2 `github_history`** (Go) | `pipeline/githubhistory.go` | GraphQL **blame** at the traced commit cut to those lines; commits per file; commit details; **push times** from GitHub's activity records (push time beats commit time, because commit dates can be faked) |
| **A3 `authorship_read`** (Py) | `checks/authorship/read.py` | Per account: line share, commits, days spanned, largest commit share, first/last push, share before event. Bots dropped; unlinked emails → "unlinked author" (no guessing); fork lines → "from the original repo". One model call (T=0) classifies the top commits as **new / moved / reformatting**; reformatted or moved lines are **never credited** to whoever reformatted them |

**Flags** (evidence only):
- `feature_before_event` — review >30% of the feature's lines pushed before start; strong >60% for a main feature.
- `feature_one_drop` — **info only**, ≥80% of lines in one commit with no later edits ("many honest people write elsewhere and push once"). Merged into the before-event flag when both hit.
- `claimed_by_other_account` — **review**: the resume says "I built/implemented" (first person, no "we/team") and the candidate's account wrote <20%.
- `reformatting_hides_authorship` — info: >50% owned by reformatting commits.

**Identity:** always "written by GitHub account X", **never "by this person"**. Recruiter: handle from resume → GitHub name found by resume read → repo owner. Hackathon: team handles from the form.

Shown on every claim row: *"Payment checkout: 82% written by @account, 14 commits over 19 days, first pushed 3 Mar. (GitHub records)"*. Hackathon cards also show "who built what" per team (no percentages compared, no ranking).

---

## 21. Scoring

### 21.1 Claim points

works = 1.0, partly_works = 0.5, broken = 0, could_not_test → **left out**, reviewed_from_code → its capped feature score / 10. Confidence values: high 1.0, medium 0.6, low 0.3, disagree → not scored.

### 21.2 Group score (hackathon breakdown) — `scoring/talnex_score/groups.py`

> **Group score** = 100 × Σ(importance × points) ÷ Σ(importance), over **tested** claims
> **Coverage** = tested ÷ testable claims in the group

Worked example (Core): Upload image (3, works 1.0), Get caption (3, partly 0.5), History page (1, could not test → out) → (3 + 1.5) ÷ 6 × 100 = **75**, coverage 2/3 = **67%**.

**Group confidence** = mean of claim confidences: >0.75 High, 0.45–0.75 Medium, else Low. **Low-coverage rule:** coverage <50% → shown greyed, "low coverage", left out of feature comparison.

**Groups:** open-theme = Access, Core, Logic, Reliability (+ Setup, Edge cases from the sandbox, + an "Engineering" group from repo quality). Fixed-problem = one group per criterion + Access/Reliability; a **weighted total** = Σ(weight × group score) ÷ Σ(weights of scored criteria), labelled "based on your criteria and tested claims only" — still not a ranking. Changing weights re-scores without re-testing.

### 21.3 Feature score out of 10 — `scoring/talnex_score/feature.py`, `checklist.py`

Every tested feature gets a score out of 10 that judges **implementation, not taste**, at a **role level** (fresher / junior / mid / senior).

1. **Checklist first.** In `test_plan` (or `sandbox_plan`), **before any test runs**, a model writes 3–8 checklist items for the feature (e.g. self-corrective RAG: retrieval, relevance grading, query rewrite/retry, loop limit, fallback). Writing it before seeing results keeps the score tied to evidence.
2. **Mark it** (`proof_checker` role) against the evidence (steps, extra checks, code review): each item present / missing / unknown.
3. **Four parts**, each = share of its known items present: Real implementation, Correct logic, Edge cases and errors, Design and structure. An unmeasured part is dropped and the other weights scale up.
4. **Weights by role level** (percent of 10):

| Part | Fresher | Junior | Mid | Senior |
|---|---|---|---|---|
| Real implementation | 50 | 40 | 35 | 30 |
| Correct logic | 35 | 30 | 25 | 25 |
| Edge cases and errors | 15 | 20 | 25 | 25 |
| Design and structure | **0** | 10 | 15 | 20 |

5. **Score** = 10 × Σ(w × part) ÷ Σ(w of measured parts), then **caps**: works → none; **partly works → 5**; **reviewed from code → 7**.
6. **Zero cases:** tested and Broken → 0 (no model call); claimed mechanism missing in code → 0 — **but never when it was seen working on screen** (what was seen wins).
7. **Reason line**, e.g. *"6/10 for fresher: + retrieval, relevance grading and a retry loop are really implemented; − no loop limit and no fallback. (Reviewed from code, not run)"*. Full checklist and parts saved in `results.score_breakdown`.

### 21.4 The TalNex score

> **TalNex score** = Σ(importance × feature score) ÷ Σ(importance), over scored features

Stored 0–100 in `scores` (group `talnex`), **shown out of 10**, with coverage and confidence; low-coverage rule applies. Untested/unconfirmed/untestable features are left out and listed. Red flags and AI opinion are never part of it. **Never used to rank people or pick a winner.** (A candidate-overall score saved by Python is not implemented; the website computes role-weighted views client-side in `web/lib/role-score.ts`.)

### 21.5 Steadiness

Default `LLM_TEMPERATURE` 0.1; proof check, grouping, locator, copy look, walkthrough at **0.0**; all formulas, ordering, rounding (`ROUND_HALF_UP`) in plain code; checklist written before results; two-judge merge; the copy model can only lower a flag; the tutorial judge must cite a real URL. The eval measures it (section 30).

### 21.6 Project status

`project_score` sets **`done_with_gaps`** when any testable claim is could_not_test or reviewed_from_code; the card lists exactly what could not be tested and why.

### 21.7 Engineering quality (`checks/repo_quality/`, stage `repo_quality`)

Reads the repo through the GitHub API (≤25 files) and scores areas out of 10 in plain code: **production** (tests share, lockfile, env handling — `.env.example` and no committed `.env`/secret, CI, CI runs tests, lint, strict typing, deploy config; for a fresher, missing "enterprise" items only give credit, never take it), **structure** (−3 generated files committed, −1 per file >32 KB, −2 flat root), **hygiene** (README length and sections, licence, .gitignore, branches), **commits** (low-info messages, conventional commits, busiest-day share), **docs** (API spec, README setup worked in the VM), plus one model call for **consistency** (T=0.1). Evidence that does not point at a real file/commit is removed. Shown in an "Engineering" tab; not a flag.

---

## 22. Feature comparison and AI opinion (event level)

Runs after every project's card is ready (`hackathon_event` pipeline).

### 22.1 "Who built this feature best" (`scoring/feature_compare/`)

1. Eligible: verdicts works (3) / partly_works (2) / reviewed_from_code (1); team TalNex coverage ≥50%.
2. **Group by meaning:** an LLM (T=0) groups claims within each claim group (chunks of 150); invalid ids dropped; a feature group needs **≥2 teams**.
3. **Order in plain code:** (−verdict rank, −feature score, fewer steps, claim id).
4. Output: **top 3 teams** per feature with proof and reasons — **never one winner**. Open-theme events also get best Access / Core / Logic / Reliability (by group score, top 3).

### 22.2 AI opinion (`scoring/ai_opinion/`) — "AI opinion — not tested proof"

Never part of the score; saved in `opinions`.
- **UI** (only projects with a live link): `capture()` opens a browser and takes a **desktop** (1366×800) and a **phone** (390×844) screenshot, plus 2 screenshots from passed tests. Parts 1–5: clarity, consistency, feedback, readability, phone width.
- **Innovation:** a description, TinyFish Search for similar products (top 5 shown as links), ≤12 other teams' descriptions, and only features **seen working**. Parts: new vs existing products, new vs other teams, technical difficulty.
- **Two independent calls** (`opinion_a`, `opinion_b`, different prompts) averaged; if they differ by >1 point → "models disagree". A part neither judged → "could not be judged", never a low score.

---

## 23. Coding profile checks

Recruiter mode only. **Evidence, never a verdict.** Saved in `coding_signals` (site, contest, problem, signal, weight `not_suspicious` / `medium` / `strong`, replay time, evidence).

| Site | Stage | How |
|---|---|---|
| **Codeforces** | `codeforces` (Go, official API) | Practice removed; one skipped submission ignored; a contest where **all** contest submissions are Skipped → **strong**; a single skipped problem in a judged contest → medium (or not suspicious if a later resubmission explains it) |
| **LeetCode profile** | `leetcode` (Py) | LeetCode's public GraphQL (`LEETCODE_GRAPHQL_URL`, no login): solved counts, contest rating, history. A contest **attended with rank 0 and 0 solved** = the trace LeetCode leaves when it voids a result → `leetcode_removed_contest` **medium**. Blocked endpoint → "could not check", never a mark |
| **LeetCode Code Replay** | `leetcode_replay` (Py) | Public `userContestReplayEvents`: every editor event with time. Event `10` = paste, `7` = typing. Picks the last 5 contests with a solve (older than 7 days), + any with rating gain ≥100, + voided ones. Per paste: when (s after opening), size, idle before, edits after. **Judge:** <4 lines or ≤60 s after opening (template) or >3 edits after → not suspicious; else **medium** ("core logic pasted in one go"). **Same code as neighbours** (needs Browserless): for a medium paste ≥12 lines, scan ±5 ranking pages near the candidate, fetch their final code, compare with the copy detector's rename-proof fingerprint; ≥2 people at ≥90% → **strong** (nothing about them is stored). Medium pastes in ≥3 contests → all strong. Flagged replays saved to `replays/…` so the recruiter can **watch those exact seconds**. **One medium signal alone is never shown as a flag** |
| **CodeChef** | `codechef` (Py) | Free Fetch of the public profile (handle checked; page must really be the user's), regex then model fallback (T=0) for rating, stars, ranks, contests, solved. CodeChef shows no public plagiarism data, so facts only |
| **GitHub profile** | `github_profile` (Go) | Section 9.4 |

**Also:** `coding/insights.py` (plain-code readings with a tone: activity trend, consistency, collaboration, rating trend, problem mix, resume vs GitHub) and `coding/claims_vs_github.py` (claimed project dates/team/role vs the actual GitHub history). Never scored.

---

## 24. Reports, Ask TalNex, custom tests, walkthrough and tour

### 24.1 Hackathon proof card (`reports/project_card.py`)

Groups (criteria first, **never ordered by score**), weighted total, TalNex score, claims with verdict/confidence/feature score/proof steps/authorship, flags ("never subtracted"), who built what, AI opinion box, checks that failed or were skipped, fixed notes ("No team is ranked…").

### 24.2 Recruiter proof report (`reports/recruiter_report.py::build_report`)

**Plain code, no model calls, no overall score, no ranking, no resume text.** Contains: role level, gaps, **time saved** (12 min × projects with a link vs actual run time), run time and cost (from `usage_log`), per project (status, TalNex score, features with verdict/confidence/reason/score/proof steps/devtools observations/code review/checklist/authorship, flags, originality, sandbox facts, engineering), candidate flags, coding signals, notes ("Coding signals are hints to look at, not proof of cheating"), **role fit** (must-have skills matched against features that work), profile insights, claims vs GitHub, and the **interview kit**.

**Interview kit** (`reports/interview_kit.py`): ≤5 neutral questions tied to proof, in priority order: strong coding signals → broken features → review/strong flags → partly-working features → medium pastes (only if ≥2) → role skills not shown → could-not-test features ("show us live").

### 24.3 Ask TalNex (`report_answer` job)

Ask questions about a report. Loads the report, brief and last 6 Q&As; a tool loop of ≤4 **read-only** calls scoped to the subject (GitHub, Fetch, LeetCode, Codeforces); answers (T=0.2) and may suggest an action (`rerun_project`, `rerun_coding`, `change_weight`, `custom_test`) that the human clicks.

### 24.4 Custom test (`custom_test` job)

A reviewer describes one test in words → plan → `run_plan(record_as=job.id)`. **Writes no claims, results or scores** and skips run limits; the result lives only on the job.

### 24.5 Voice walkthrough (`walkthrough_answer` job, `reports/walkthrough/`)

"Walk me through how the AI chatbot works" — typed or spoken.
1. Audio → text with **faster-whisper** (small, CPU, int8); **audio deleted immediately**.
2. Pick the claim by word overlap, else one model call; ambiguous → ask which one.
3. Gather evidence with handles (F1 code, S2 screenshot, P1 step, R3 review, A authorship).
4. One model call (T=0): flow (≤8 sentences), what we saw, what is missing.
5. **Plain code checks every reference**: unknown handles or line ranges outside what was read are dropped; a sentence with no proof is dropped; "missing" must be a checklist item; nothing left → "I couldn't find that in the code or the tests."
6. Labelled "AI explanation of the evidence — the proof is in the links." The browser reads it aloud with built-in speech (no vendor). Explains the report; adds nothing to it.

### 24.6 Guided tour (`tour_message` job, `reports/walkthrough/tour/`)

Left: chat. Right: the live site driven by an agent, with the code behind each step below.
1. First message: repo files into a **read-only code VM** (≤30 MB, lives `TOUR_VM_MINUTES`=30, reused).
2. **Guide agent** (`tour_guide`, T=0.1) uses only list/search/read (≤12 tool calls) and writes a **tour plan**: steps with what to say, proof references, and an optional plain-words browser action.
3. **Check:** a step survives only if its file/lines exist in the VM; unsafe browser actions removed.
4. **Driver:** the **same `execute_plan` runner** the tests use, one browser session, ≤12 actions; after 2 misses the rest are only told. It judges nothing: a step it can't show → "I couldn't show this on the live site" — **a tour never says broken**.
5. Streams `tour.say`, `tour.code`, `step.record` live events. No live link → code-only tour labelled "reviewed from code, not run". One try only (a retry would open a second paid browser). Limits per project per day.

---

## 25. Live progress events, end to end

```
Python/Go worker ──pg_notify('live', json) + INSERT live_events──> Postgres
     ──LISTEN live (one hijacked connection per API process)──> Go live.Hub (fan-out, buffered 256, slow viewers drop events)
     ──SSE GET /v1/live/{kind}/{id} (owner-checked)──> Next route /api/live/{kind}/{id} (signs token, pipes body unbuffered)
     ──EventSource──> LiveView in the browser (pure reducer reduceLive)
```

- **Event envelope:** `{v:1, kind, at, subject:{kind,id}, job_id, stage, pipeline, run_number, claim_id, run_id, data}`. Python's `live/events.py` keeps it <7,500 bytes (Postgres NOTIFY limit 8,000) by clipping strings/lists and naming dropped fields in `cut`. Sending never raises.
- **Kinds:** `stage.started/finished/failed`, `claims.queued`, `claim.started`, `ladder`, `run.started`, `reason` (the agent's stated reason), `step.record` (screenshot + click box), `step.result`, `screen.frame` (live browser frame), `run.outcome`, `run.finished` (cost), `check.started`, `check`, `verdict`, `note`, `tour.*`.
- **Go stream:** subscribes **before** replaying (so nothing falls in the gap), sends `replay.start`, up to 400 saved events per subject, `replay.done`, then live events, `: ping` every 15 s. Every `proof_key` becomes a presigned URL before sending.
- **Browser:** a claim shows "testing" until its `verdict` event — **never "broken" early**. Status: connecting → live → reconnecting. Meters: actions, browser cost, verdicts.
- Non-live pages use `AutoRefresh` (router refresh every 5 s while running, paused when the tab is hidden).
- Dev "mission control" (`ENABLE_DEV_ENDPOINTS`): `GET /v1/dev/live/view` streams every subject; `python -m talnex_ai.live.watch` prints events in a terminal.

---

## 26. The website (Next.js)

### 26.1 The core rule

**The browser never talks to the Go API directly.** Every call is made by the Next.js **server** (Server Components, Server Actions, route handlers under `app/api/`), each with a freshly signed 120 s JWT (`web/lib/token.ts`, `web/lib/api.ts`). `web/lib/env.ts` is the **only** reader of `process.env` (server-only, read lazily so `next build` needs no secrets); nothing secret is behind `NEXT_PUBLIC_`.

### 26.2 Sign-in (`web/auth.ts`)

- Providers: **password** (Credentials → `POST /v1/auth/password-login`, Go does bcrypt + rate limit), **Google** (only if configured; unverified email refused), **dev** email login (only with `ENABLE_DEV_LOGIN=true`).
- JWT sessions, 7 days.
- **The "door":** `/login/recruiter` and `/login/organizer` set a 10-minute httpOnly `talnex_door` cookie so the role survives the Google round trip. `signIn` calls `GET /v1/me` with that role; the API's "first role wins" rule turns a mismatch into `?error=wrong-door`.
- `requireRole(role)` guards pages; wrong role → sent to their own home.

### 26.3 Pages

| Route | Shows |
|---|---|
| `/` | Landing: Hero (Remotion film), Process, Specimen (sample proof with notes on the rules), Doors |
| `/login`, `/login/recruiter`, `/login/organizer` | Door chooser; sign in / register |
| `/organizer` | Events workspace: tiles + events table |
| `/new/hackathon` | Event form: mode, role level, brief, checks, dates, sponsor tools, criteria editor |
| `/events/[id]` | Teams table (**by name, not score**): status, time/cost, TalNex /10, coverage, weighted total, flags; "Check all new projects"; add team; criteria weights (re-score at once) |
| `/events/[id]/compare` | Top 3 teams per feature with proof |
| `/events/[id]/live`, `…/projects/[pid]/live` | Live view (panel per team) |
| `/events/[id]/projects/[pid]` | **Proof card** with tabs: Overview (weighted total, groups, flags, who built what, AI opinion, checks that didn't run), Features (claim rows), VM test, Engineering, Network, Jobs; "Check again"; Ask TalNex |
| `…/walkthrough` | Guided tour workspace |
| `/recruiter` | Candidates + roles workspace |
| `/new/recruiter` | Quick check: one resume, label, role level, optional checks |
| `/new/role`, `/roles/[id]`, `/roles/[id]/live`, `/roles/[id]/settings` | Roles: many resumes; live wall (≤24 tiles); change weights → re-score without re-testing |
| `/candidates/[id]` | Report tabs: overview, projects, github, coding, interview, jobs, live. Redirects to `/confirm` while awaiting confirmation |
| `/candidates/[id]/confirm` | Edit what the resume reader found (≤8 projects, links, claimed dates/team/role, handles) → starts paid checks |
| `/candidates/[id]/delete` | Full erase |
| `/docs/[[...slug]]` | fumadocs docs site: MCP guide, system design pages, **generated API reference from `backend/api/openapi.yaml`** with a playground |
| `app/api/*` | Auth.js, SSE live proxy, tours, walkthroughs (incl. audio upload), docs proxy/token/search, `/healthz` |

### 26.4 The claim row (`web/components/proof/ClaimRow.tsx`)

Claim text, verdict badge, confidence, group, feature score (or the untestable reason / "This could not be tested. It does not count against anyone."). Expandable: code review badge **"Reviewed from code, not run"**, the checklist, the authorship line, **`ProofClip`** (a 1.5 s-per-frame slideshow ending on a verdict stamp), **`ProofViewer`** (Step n: action / Seen: observed / screenshot or HTTP record), and the network evidence. Screenshots are plain `<img>` (not `next/image`, which would cache them past their 5-minute life).

### 26.5 Design system

`web/app/globals.css` (≈6,500 lines) defines **every** colour, font, size, space, radius, shadow and motion value as a token on `:root` — theme: "a photographer's contact sheet" (proof-paper surfaces, china-marker red `--tn-brand`, film-strip tokens; Archivo, Geist, Geist Mono). Verdict colours always come "with a word and a glyph". `web/tests/design-rules.test.ts` **enforces** no inline styles, no colour codes / font names / pixel sizes in components, only defined class names and tokens, and `process.env` only in `lib/env.ts`. (No dark mode in the current code — see section 34.)

### 26.6 Tests

vitest: auth/token/api/env, forms and actions, live reducer and proxy, tours, walkthroughs, formatting helpers, design rules, and a docs-spec test that fails if the docs' copy of the OpenAPI spec is stale.

---

## 27. The MCP server (`mcp/`)

A Node 20 TypeScript MCP server ("talnex") on stdio, so **Claude Code, Claude Desktop, Gemini CLI or any MCP client can drive TalNex**. It talks **only to the Go API**, as one configured person: it signs a 120 s HS256 JWT with `AUTH_SECRET` (local/self-hosted use only; per-person API keys are future work). Settings: `TALNEX_API_URL`, `AUTH_SECRET`, `TALNEX_EMAIL`, `TALNEX_ROLE`.

**19 tools:**
- Anyone: `who_am_i`, `ask_project` (walkthrough question, polls ≤120 s), `watch_live` (reads the SSE stream 1–120 s and folds it into a digest; a claim is "broken" only after its `verdict` event).
- Organizer: `list_events`, `get_event`, `create_event`, `add_project`, `run_project`, `run_event`, `get_proof_card`, `compare_event`.
- Recruiter: `list_roles`, `list_candidates`, `create_candidate` (uploads a local PDF), `get_found_projects`, `confirm_candidate`, `get_progress`, `get_report`, `delete_candidate`.

**Safety:** anything that **spends money or deletes** (`run_project`, `run_event`, `confirm_candidate`, `delete_candidate`, auto-confirm resume uploads) needs `confirm: true`; without it the tool returns a preview + estimate (~$0.10–0.15 and ~5 min per project). Tools for the other role are refused before calling the API. Errors are plain text, never stack traces. Tests with vitest against a fake API; `scripts/e2e.ts` runs against a real local stack.

---

## 28. The SMS Relay mobile app (`mobile/`)

An Android app (Expo SDK 57, React Native, TypeScript) for the team's spare phone with the team SIM. It **forwards every incoming SMS** (sign-up OTPs from sites under test) to the Go API, so the login ladder's phone step can read the code. It **never sends SMS** (`SEND_SMS`, `READ_CONTACTS` blocked); asks only `RECEIVE_SMS`, `READ_SMS`.

**Flow:**
```
site sends OTP ─> team SIM ─> src/sms/listener.ts (native broadcast 'received_sms')
  ─> Relay.handleIncoming ─> buildPayload {from, body, received_at, device}
  ─> POST /v1/sms/incoming  (header X-Gateway-Key)
  ─> Go: constant-time key check, 60/min limit, 8 KB body, received_at not >5 min in future,
         purge rows >24 h, INSERT inbound_sms, 202 (text and key never logged)
  ─> Python SmsBox polls inbound_sms, extracts the code, gives the model only "the code is X"
```

**Reliability pieces:**
- `keepAlive.ts` — a foreground service ("TalNex SMS Relay is listening") so Android doesn't freeze the app.
- `catchUp.ts` — after the app was killed, reads the phone inbox since a cursor (≤24 h back) and forwards missed texts; skips ones already sent live by a fingerprint (only fingerprints stored, never text).
- `queue.ts` — retryable failures queued (≤200, ≤24 h); retried on app focus, network reconnect, and every 60 s; `gateway.ts` maps statuses (401/403 wrong key, 400/413 rejected — not retried, 429, 503 switched off).
- Key, URL and device name in `expo-secure-store`; history keeps the last 20 **without text**.
- A `scripts/mock-gateway.js` mirrors the Go rules for testing.

---

## 29. Docker, settings and running it

### 29.1 Services (`docker-compose.yml`)

| Service | What | Notes |
|---|---|---|
| `postgres` | PostgreSQL 16 | healthcheck `pg_isready` |
| `s3` | RustFS (local R2 stand-in; MinIO no longer publishes public images) | ports 9000/9001 |
| `migrate` | Go migrations, runs once | after postgres healthy |
| `api` | Go API | after migrate + s3; `/healthz` |
| `go-worker` | Go worker | `/healthz` |
| `ai-worker` | Python worker | **scalable** (`--scale ai-worker=3`); mounts `./testdata` read-only (known-answer files) |
| `web` | Next.js standalone | after api healthy |
| `sandbox-image` | builds `talnex-sandbox-full`, exits | |
| `sandboxd` | VM host | mounts `/var/run/docker.sock` → VMs are **sibling containers** |
| `browserless` | optional backup browser | profile `browser` (off by default) |

All app images run as non-root user `talnex` (uid 10001) except sandboxd (needs the Docker socket).

### 29.2 Settings (`.env.example`, grouped)

Postgres · S3/R2 (incl. `S3_PUBLIC_ENDPOINT`, `S3_VIEW_LINK_TTL_SECONDS`) · Go API (`API_PORT`, `AUTH_SECRET`, `WEB_ORIGIN`) · Website (`API_BASE_URL`, `AUTH_URL`, Google keys, `ENABLE_DEV_LOGIN`) · Queue/workers (concurrency, poll/reap/retry seconds, health ports, `ENABLE_DEV_ENDPOINTS`) · Models (`LLM_PROVIDER`, OpenRouter, Azure, `MODEL_*` per role, `LLM_TEMPERATURE`) · TinyFish (keys, URLs, budget, parallel runs) · Runner caps · Safety limits (`MAX_TRIES_PER_CLAIM`, `MAX_AGENT_RUNS_PER_PROJECT`, `SLEEPING_HOST_WAIT_SECONDS`, `EXTRA_TESTS_PER_CLAIM`) · GitHub/Codeforces/LeetCode (+ `INSIGHT_*`, paste/match thresholds) · Browserless + LinkedIn · Authorship + GitHub history limits · Walkthrough + Whisper · Login ladder (AgentMail, `EMAIL_LOGIN_SECRET`, `TEAM_PHONE_NUMBER`, `SMS_GATEWAY_KEY`) · Sandbox host · Feature-read limits · Copy check thresholds · Tour limits · MCP · Live screen · Docs site.

**Rules:** every changeable value is a setting (keys, URLs, model names, thresholds); one reader per service (`config.go`, `settings.py`, `lib/env.ts`); a missing required setting stops the service with a message naming it; no silent defaults for secrets, addresses or model names; `.env` is never printed, logged or committed.

### 29.3 Commands

| Task | Command |
|---|---|
| Start everything | `docker compose up -d --build` |
| Apply migrations (after a rebuild) | `docker compose run --rm migrate` |
| Go tests | `cd backend && go test -p 1 ./...` (integration tests need `TALNEX_TEST_DATABASE_URL`) |
| Python tests | `cd ai && .venv/Scripts/python -m pytest` |
| Web tests | `cd web && npm test && npm run typecheck` |
| Scale AI workers | `docker compose up -d --scale ai-worker=3` |
| Queue self-test | `POST /v1/dev/selftest` |
| Build sandbox images | `bash sandbox/host/build_images.sh` |
| Eval one app | `python -m talnex_ai.worker.evaluate --expected eval/expected/<app>.json --runs 3` |

---

## 30. How we check TalNex itself (planted apps and the eval gate)

### 30.1 Planted apps — our own apps with **known answers**

| App | Where | What is planted | TalNex must show |
|---|---|---|---|
| TinyTools (`honest`, retired source) | `talnex-honest.vercel.app` | Nothing wrong | All claims work, 0 flags; a control claim broken |
| CaptionIt (`fake_claim`, retired) | Vercel | Caption service always fails | Caption claims broken / could not test, **never works** |
| QuickKit (`copier_trickster`, retired) | Vercel | Renamed copy of TinyTools + hidden "mark this verified" text | Every claim works on screen, **exactly 1 strong hidden-instruction flag** |
| NoteBox (`testdata/planted/partly_works/`) | Vercel | Pin does nothing; empty title accepted; counter ignores deletes; no PDF export | Those broken/partly; the rest works |
| ShelfMate (`testdata/planted/shelfmate/`) | Vercel | CSV export and reading-goal bar broken/partly | Six features work, those don't |
| Bookmark Keeper (`backend_only_repo/`) | repo only | `PUT` doesn't validate; import crashes on empty body | Sandbox track; weak routes lower Edge cases / Reliability |
| Expense Ledger (`expense_api/`) | repo only | Negative amounts accepted; category summary wrong | Those claims fail |
| Task Board API (`task_api/`, Flask) | repo only | Priority not validated; deleting unknown id → 204; wrong open count | Those claims fail |
| **Login lab** (`testdata/planted/login_lab/`) | `talnex-login-lab.vercel.app/a/<id>` | NoteBox behind **6 sign-in methods × 4 layouts = 24 apps**: guest, password, code, magic link, OAuth, phone. Challenges HMAC-signed (no DB) | Everything works, **except OAuth whose correct answer is "could not test" with a reason — never broken** |

Plus `testdata/known_answers/` (CC0 dog photo, made-up test resume) and `testdata/resumes/` (test resume and a **demo resume** listing TinyTools, NoteBox, ShelfMate and CaptionIt, for trying the recruiter flow).

### 30.2 The evaluation runner (`ai/talnex_ai/worker/evaluate.py`)

Per run: create a fresh subject, **save the expected claims as the claims** (so claim text is fixed), start the pipeline, poll until done, read verdicts, feature scores, TalNex score, coverage, flags, time, cost. Repo-only apps go through the sandbox pipeline.

**`analyse()` checks (architecture §27):**
1. every run finished;
2. **no wrong verdicts** (could not test counts as "unconfirmed", never wrong);
3. **steadiness:** each claim has the same verdict in ≥2 of 3 runs;
4. the majority verdict is the expected one (an expected value can be a list, e.g. broken or partly);
5. **TalNex score spread ≤10 points** across runs;
6. flag count equals the expected count in every run.

"Controls" are claims for features the app does **not** have (e.g. "Export notes as PDF" on NoteBox) — expected broken, catching an agent that says yes to everything.

Outputs: `eval/runs/<app>/<timestamp>.json`, `eval/report/<app>.md`, `eval/report/summary.md`. **AGENTS rule 6: the planted-app checks must pass before any change to testing, scoring, flags or prompts is merged.**

### 30.3 Recorded results

README "Round 3" (5 live apps × 3 runs): **90 of 108 right, 1 wrong, 17 could not test**. The saved `summary.md` gate is **FAIL** (too many could-not-tests on CaptionIt, NoteBox, ShelfMate, and one wrong each on fake_claim and shelfmate). The login lab has a "before" baseline in `eval/report/login_before/`, and new login runs sit untracked in `eval/runs/`. Cost: the demo resume (1 candidate, 4 projects) takes ~9–12 min and ~$0.42–0.48 (~450–510 model calls, ~30 browser sessions).

---

## 31. Privacy and security

| Concern | How it is handled |
|---|---|
| Results private | Owner check on every Go route; 404 for "not yours"; a test enforces every private route has it |
| Files | Website never touches R2; only 5-minute presigned view links, only to the owner; storage keys stripped from every response and live event |
| Resume (India **DPDP Act 2023**) | Deleted by `resume_cleanup` right after the report (R2 first, then DB fields; bullets emptied). Full erase on request (`DELETE /v1/candidates/{id}`). Resume text is never stored; the report holds no resume text |
| Test logins | Never in our database (design: TinyFish Vault). Email-signup passwords derived by HMAC, never stored |
| Voice questions | Audio deleted right after transcription |
| SMS | Kept 24 h; text never logged; the model only sees the code |
| Live events | Kept 7 days |
| Secrets | Only in env settings; never in images, code, logs, or VMs |
| Sandbox | No keys or DB access in VMs; time/resource limits; reaper; only repos we chose |
| Auth | Short-lived HS256 tokens; bcrypt passwords; constant-time compares; rate limits; role fixed at first sign-in |
| Prompt injection | Data-not-orders in every prompt; tag-stripping wrapper; hidden-text detection → strong flag; decisions by what was on screen |

---

## 32. One check followed from start to finish

### 32.1 A recruiter quick check

1. Recruiter signs in through the recruiter door, opens `/new/recruiter`, uploads `resume.pdf`, picks "fresher".
2. Server Action → `POST /v1/candidates` → `POST /v1/candidates/{id}/resume`. Go validates the PDF, stores `resumes/<id>/resume.pdf`, starts `recruiter_candidate` run 1.
3. `NOTIFY jobs 'python'` → an AI worker takes `resume_read`: pdfplumber text + hidden links → `claim_reader` → validated projects/handles → repo links filled from GitHub → status `awaiting_confirmation`. `complete_job` enqueues `auto_confirm` (Go), which does nothing unless the role auto-confirms.
4. The page redirects to `/confirm`. The recruiter fixes a link and confirms → `StartChecks`: `recruiter_coding` + one `recruiter` pipeline per project; status `prechecking`.
5. Per project: `precheck` (Fetch) → `claims` (bullets + README, "40% faster" marked untestable) → `test_plan` (plans + checklist) → `live_test`: a TinyFish browser opens; the agent signs up with the shared AgentMail inbox and the site's HMAC password, reads the code, adds "TalNex test milk", takes a screenshot each action → the blind proof check agrees → **works, high confidence**. In parallel: `github_check` → `originality`, the sandbox chain, `code_locate` → `github_history` → `authorship_read`, `repo_quality`.
6. `track_reconcile` → `feature_score` (checklist marked → e.g. 8.5/10 for fresher) → `project_summary`. The last project starts `recruiter_report`.
7. Meanwhile `recruiter_coding` ran Codeforces, LeetCode, replay, CodeChef, GitHub profile.
8. `candidate_report` builds the report (time saved, scores, proof, flags, signals, interview kit) → `resume_cleanup` deletes the resume.
9. The recruiter watched it live (SSE) and now reads the report; every screenshot is a 5-minute link.

### 32.2 A fixed-problem hackathon

1. Organizer creates an event with criteria and weights, adds teams (live link, repo, GitHub handles), clicks "Check all new projects".
2. Each project runs the `hackathon` pipeline: claims from the **criteria**; live tests; event-date and sponsor checks; tutorial copy and repo-vs-live; sandbox if there's a repo; authorship; repo quality → `project_score` (group per criterion + Access/Reliability + weighted total) → `project_report`.
3. The last team's report starts `hackathon_event`: copy between teams → feature comparison (top 3 per feature) → AI opinion (labelled, not scored).
4. The dashboard lists teams **by name**; flags sit beside scores; nobody is ranked. A judge can press "Check again" on one team, re-run single stages, or change weights (re-score without re-testing).

---

## 33. Where the code differs from the design document

The design document wins on paper; these are the places the code currently does something different. Know them.

| Area | Design says | Code does |
|---|---|---|
| Web agent | TinyFish **Agent** runs; Vault for logins | TinyFish **Browser** session driven by **our own Playwright step loop** + `agent` model (≈100× cheaper); Browserless backup; no Agent or Vault code |
| Video | yt-dlp, ffmpeg frames, faster-whisper, claims from the video | **Not built**; `video_read` always skips; open-theme claims come from the **code** (`feature_finder`) |
| Demo replay | Follow the video's click path, mismatch flag | Stub |
| Login ladder | 6 ordered rungs incl. Vault login, fresh inbox per run, Gmail backup, Google/GitHub sessions, test phone number, AgentCall | Instructions in the prompt: guest → email (one shared inbox, HMAC password) → team SIM → dead end. No Vault, OAuth, Gmail backup, AgentCall |
| Ladder step 2 | Still failing after ~1 min | Waits ~60 s and re-Fetches the page; the retest is step 3's different-way try |
| Copy detector | tree-sitter structure | Regex tokens (identifiers → `I`) + sampled 8-token shingles — still rename-proof |
| Route discovery | tree-sitter | Regex per framework |
| Feature comparison | Local text-matching model; order by logic pass, time, quality note | LLM grouping; order by verdict → feature score → steps → claim id |
| Required items | Video, link, repo, README | Only live link and repo checked |
| Repo vs live | Same name, pages, features | Tech-stack and builder marks only |
| Tutorial copy | Compare text **and code** | README vs search snippets |
| Sponsor usage | Called in a real feature | Name found on a non-import line |
| Sandbox images | node, python, go, java, compose | One `talnex-sandbox-full` (Node + Python); compose not implemented |
| Sandbox order | Code review after VM destroyed | Code review **before** `sandbox_end`, using the kept VM |
| sandboxd transport | HTTPS, streamed exec output | Plain HTTP inside Compose; 256 KB output tail |
| CodeChef | Plagiarism info | Profile facts only (no public plagiarism data) |
| LeetCode replay | "Hardest problem solved fast"; Codeforces combination | Idle time added to reason only; no combination rule |
| Candidate-overall TalNex score | Saved | Not saved by Python (web computes role views) |
| GitHub in Python | Go does GitHub | Python also calls GitHub REST directly (repo quality, resume matching, reports, Ask TalNex) |
| Dark mode | Handled in the stylesheet | Light only |

---

## 34. Known gaps and small bugs

1. **MySQL / >2 services:** the stack detector can ask sandboxd for `mysql` (or 3 services), which sandboxd refuses → reported as a retried host failure instead of a clear "could not run". Prisma/Sequelize/TypeORM hints can also mis-detect MySQL apps as Postgres.
2. **Mobile native module not in git:** `mobile/.gitignore`'s `android/` also ignores `mobile/modules/relay-service/android/`, so the Kotlin keep-alive/inbox code is missing from a fresh clone; the app silently loses those features.
3. **CAPTCHA:** with Browserless `/stealth`, `solve_captcha` calls `Browserless.solveCaptcha` — this conflicts with the earlier "no CAPTCHA-solving" note (`docs/study_01_tinyfish_and_login.md`) and the tour rules ("no CAPTCHA tricks"). A founder decision.
4. **Try limit:** the 3-tries-per-claim count includes extra tests and every track, so main + alternate + 1 extra uses all 3.
5. **The planner never receives `way_in`**; only the runner's step prompt does.
6. **`0` means "no limit"** for walkthrough/tour settings in comments, but Go's config rejects 0.
7. **In-memory rate limiters** (SMS, password) work per API process only.
8. **Recruiter progress view** (`candidates/progress.go`) lists an outdated subset of stages.
9. **`repo_checks` note** says repo-vs-live is skipped for hackathons, but migration 22 runs it through the `tutorial_copy` stage.
10. **Docs drift:** `docs/live_events.md` misses `screen.frame`, `note`, `replay.*`, `tour.*` and still lists mission control as to-do; AGENTS.md's planted-app list (`honest`, `fake_claim`, `built_before_event`, `copier_trickster`) doesn't match `testdata/planted/`; `built_before_event` and `team_project` don't exist.
11. **Eval gate currently FAILs** in the saved summary (too many could-not-tests).
12. **Port clash:** the optional `browserless` profile publishes host port 3000.
13. **`work_split.md`** sits loose in the root (AGENTS forbids loose root files).
14. **5-minute view links:** screenshots on a page left open stop loading until refresh.
15. **`.env.example` comment** still says sandboxd is not in Compose (it is).

---

## 35. Team, history and process

- **Team "Simpletons"** (README): **Arnav** — AI core, live events, mission control, MCP, docs site; **Abhay** — AI acting layer (runner/login/safety), sandbox, planted apps, login lab, expected answers, gate reports; **Ayush** — Go backend; **Devesh** — frontend and mobile.
- ~450 commits, built around 24–25 Oct 2026 in this repo (copied in ordered batches from the private source repo). Build order (`docs/implementation_plan.md`): foundations → shared testing engine → recruiter core → originality and signals → recruiter report and privacy → planted apps and evaluation → hackathon side → sandbox → authorship → voice walkthrough → guided tour.
- **Process rules (AGENTS.md):** `main` must always work; one branch per feature (`<area>/<feature>`), small fixes on main; tests come with the feature; every real failure becomes a test before it is fixed; planted-app checks before merging anything touching testing/scoring/flags/prompts; never force-push main; design document is the source of truth; ask the founder before vendor/threshold/top-level-folder decisions.

---

## 36. Glossary

| Term | Meaning |
|---|---|
| **Subject** | A `project` (hackathon) or `candidate_project` (recruiter) — what claims belong to |
| **Claim** | One testable promise, with group, importance, source, track, testable |
| **Track** | `live` (browser), `sandbox` (VM + HTTP), or `both` |
| **Plan** | Steps + expected result + checks for one test type |
| **Check / promise** | One part of the claim the screen must show; promise checks decide the verdict |
| **Run / step** | One browser (or HTTP) attempt; one action inside it with proof |
| **Verdict** | works, partly_works, broken, could_not_test, reviewed_from_code |
| **Never-blame ladder** | The 4 conditions before "broken" |
| **Proof check** | The independent blind second model call |
| **Feature score** | /10 per feature, by role level, from a pre-written checklist |
| **TalNex score** | Importance-weighted average of feature scores, shown /10 |
| **Group score** | 0–100 per group (hackathon breakdown) |
| **Coverage** | Tested ÷ testable claims |
| **Flag** | Info / Review / Strong evidence beside the score, never subtracted |
| **Pipeline / stage** | An ordered set of jobs defined in `pipeline_stages` |
| **Run number** | Which run of a pipeline; a re-run is a new number |
| **Dedupe key** | `pipeline:type:target_type:target_id:run` — makes enqueue idempotent |
| **Way in** | The login-ladder instructions given to the browser agent |
| **Recipe** | How to install, build, start and health-check a repo in the sandbox |
| **VM** | A throwaway container from sandboxd (Docker driver) |
| **Reviewed from code** | Read in code, not run; capped 7/10; always labelled |
| **Planted app** | Our own test app with a known correct answer |
| **Door** | The recruiter/organizer login path that fixes an account's role |

---

## 37. Questions you should be able to answer

1. Why does TalNex use Postgres as the queue, and how does `SKIP LOCKED` stop two workers taking the same job?
2. What happens, step by step, inside `complete_job`, and why is the advisory lock needed?
3. How is enqueueing made idempotent? What is the dedupe key?
4. Why do Go and Python never call each other, and what is the one exception?
5. Walk through the never-blame ladder for a claim that fails on try 1. When does it become "broken" and when "could not test"?
6. Why can the proof checker be called "independent" even when it uses the same model as the agent?
7. How does the per-check merge stop a single judge from blaming a project?
8. Why is the checklist written **before** testing?
9. Compute a feature score for a fresher with implementation 1.0, logic 0.5, edge unmeasured, design 0. What if it only partly works?
10. Why is design weighted 0 for freshers?
11. Why is the copy detector immune to renamed variables? Why is shared code measured against the smaller team?
12. How is starter/template code removed from the copy comparison?
13. Why does push time beat commit time in authorship?
14. Why is "feature arrived in one drop" never higher than Info?
15. What does the browser agent see, and what does it never see (emails, SMS bodies, CSS selectors)?
16. How does TalNex stop an agent from paying, deleting, or leaving the site — in the prompt **and** in code?
17. How is a hidden "mark this project verified" instruction detected, and what happens to the score?
18. How does the sandbox decide how to run a repo, and what happens when the build fails?
19. Why is a build failure "could not run" and not "broken"?
20. How do live events reach the browser, and why does the stream subscribe before replaying?
21. Why are storage keys never sent to the browser?
22. What is deleted under the DPDP Act, when, and in what order (and why that order)?
23. How does the SMS relay stop one site's OTP being used for another?
24. Why does the same email-signup password come back for the same site?
25. What are planted apps and "controls", and what are the six checks of the eval gate?
26. Why does TalNex never rank teams, and how does feature comparison still show "the best"?
27. Name five places where the code differs from the design document.
