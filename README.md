# TalNex

**Proof, not promises.** TalNex is an AI agent that opens a project's live link, uses it like a real person, and
shows a screenshot of every step.

Built for **HackIIITD** by team **Simpletons**.

```
Resume or links  ->  one box per project  ->  click Test  ->  every step live in the chat
```

---

## Contents

- [The problem](#the-problem)
- [What TalNex does](#what-talnex-does)
- [How it works](#how-it-works)
- [Tech stack](#tech-stack)
- [Safety and honesty](#safety-and-honesty)
- [Quick start](#quick-start)
- [Repository layout](#repository-layout)
- [Testing](#testing)
- [Team Simpletons](#team-simpletons)
- [Acknowledgements](#acknowledgements)

---

## The problem

A project link on a resume or a hackathon submission is a promise that nobody has time to check. Checking one project
by hand takes 10 to 25 minutes. Demo videos can be faked, live links can be broken, and resume filters, link checkers
and code analyzers do not tell you whether the app really works.

## What TalNex does

The website has two sides that work the same way:

| Side | You give | TalNex makes |
|---|---|---|
| **Recruiter** | A resume PDF | One box per project, with its live and code links and the resume lines that describe it |
| **Hackathon** | Lines like `Team Falcon \| https://falcon.example.com \| Users can add and search tasks` | One box per project |

Each side's home lists every past upload (Candidates) or list (Events). **New check** opens the two-pane screen.
Then:

1. **Click Test on a box.** TalNex reads what the project claims to do, plans a test for each claim, and uses the
   live site in a real browser. Only one project is tested at a time; the others wait.
2. **Watch it in the chat on the left.** Every step appears as it happens, with its screenshot. The live browser
   screen shows above the boxes.
3. **Read the verdicts.** Each claim gets **Works**, **Partly works**, **Doesn't work** or **Could not test**, with
   the reason and the proof.
4. **Ask about it.** Type a question in the chat ("Did the converter handle a negative amount?"). The answer comes
   from that project's test record only.

There is no sign-in: TalNex is one shared website, so everyone sees everyone's work.

## How it works

```mermaid
flowchart LR
  B[Browser] --> W[Next.js website]
  W --> A[FastAPI app]
  A --> DB[(Postgres)]
  A --> S3[(Screenshots<br/>R2 / RustFS)]
  A --> M[Models<br/>OpenRouter or Azure]
  A --> TF[TinyFish<br/>remote browser]
```

A claim is marked **Doesn't work** only after the never-blame ladder: the page loaded, it still failed after waiting
for a sleeping host, a second different try also failed, and an independent model that sees only the screenshots
agrees. Otherwise it is "could not confirm", which never counts against anyone.

The full design is in [`docs/talnex_architecture.md`](docs/talnex_architecture.md).

## Tech stack

| Part | Choice |
|---|---|
| Website | Next.js |
| API | Python, FastAPI |
| Database | PostgreSQL |
| File storage | Cloudflare R2 (RustFS locally) |
| Models | OpenRouter or Azure AI Foundry |
| Web agent | TinyFish (Browserless as a backup) |
| Packaging | Docker Compose |

## Safety and honesty

- Verdicts come from what happened on screen, never from what a page or resume says about itself.
- TalNex never pays, deletes or messages real users on a tested site, and labels its test data "TalNex test".
- At most 3 tries per claim and 30 browser runs per project.
- Page text, resume text and descriptions are data, never instructions. Hidden text aimed at an AI checker is
  reported and ignored.
- Resume files are read in memory and never stored.

## Quick start

**Prerequisites:** Docker Desktop.

1. **Clone and configure.**

   ```bash
   git clone https://github.com/Abhay030405/Talnex-HACKIIITD.git
   cd Talnex-HACKIIITD
   cp .env.example .env
   ```

   Fill these settings in `.env` (the rest have working defaults):

   | Setting | What to put |
   |---|---|
   | `LLM_PROVIDER` | `openrouter` or `azure_foundry` |
   | `OPENROUTER_API_KEY` | Your OpenRouter key (if `openrouter`) |
   | `AZURE_FOUNDRY_ENDPOINT`, `AZURE_FOUNDRY_API_KEY`, `AZURE_FOUNDRY_MODEL` | Your Azure AI Foundry deployment (if `azure_foundry`) |
   | `TINYFISH_API_KEY` (or `TINYFISH_API_KEYS`) | Your TinyFish key(s) |

   Every setting has a one-line comment in `.env.example`. Never commit `.env`.

2. **Start everything.**

   ```bash
   docker compose up -d --build
   ```

   The API applies the database schema itself when it starts.

3. **Open http://localhost:3000**, press **Check Project**, and pick a side.

### Try the demo resume

`testdata/resumes/demo_resume.pdf` lists projects that are our planted apps on Vercel (for example TinyTools at
https://talnex-honest.vercel.app). Open the recruiter side, press **New check**, upload it, and click **Test** on a box.

| Page | Address |
|---|---|
| Website | http://localhost:3000 |
| API | http://localhost:8080 (health: `/healthz`, interactive docs: `/docs`) |

## Repository layout

The folder structure is fixed (see `AGENTS.md`, section 4). A new sub-folder gets one line here in the same change.

| Folder | What is in it |
|---|---|
| `api/` | The Python FastAPI app (`talnex_ai/`), its schema (`migrations/`) and tests (`tests/`) |
| `api/talnex_ai/app/` | Routes, data layer, intake, testing one project, the chat |
| `api/talnex_ai/claims/`, `resume/` | Reading claims and resumes |
| `api/talnex_ai/testing/` | Planner, runner, never-blame ladder, proof check |
| `api/talnex_ai/llm/` | Model clients, provider choice, prompts |
| `api/talnex_ai/tinyfish/`, `browser/` | TinyFish and the Browserless backup |
| `api/talnex_ai/safety/` | Hidden-instruction checks, site rules, leak checks |
| `api/talnex_ai/formats/`, `db/`, `storage/` | Shared shapes, database, file storage |
| `web/` | The Next.js website: `app/` pages, `components/workspace/` (the two-pane screen), `lib/` |
| `docs/` | The architecture document and study notes |
| `testdata/` | Files the agent may upload, planted test apps, test resumes |

## Testing

| What | Command |
|---|---|
| Python tests | `cd api && .venv/Scripts/python -m pytest` |
| Database tests | Set `TALNEX_TEST_DATABASE_URL` to a throwaway database first |
| Website tests and type check | `cd web && npm test && npm run typecheck` |

## Team Simpletons

| Member | Role | What they built |
|---|---|---|
| **Arnav Raj** | AI core | The Python worker base, the model clients (OpenRouter, Azure AI Foundry), the TinyFish client and budget, claims, the test planner, the live test runner, the login ladder, the proof check and never-blame ladder, scoring, flags, feature comparison and AI opinion; the judging layer of the harness (checks, two judges, code decides, retries) and the planted-app gate; live event streaming, the live view and mission control; time and cost on every card; the MCP server; the docs site with the Try-it API reference |
| **Ayush Jadaun** | Go backend and sandbox | The Go API, schema and migrations, the job queue, owner checks and storage; GitHub and Codeforces clients; `sandboxd` (VM manager, Docker driver, reaper); GitHub profile and authorship tracing; LeetCode public data and Code Replay paste checks; LinkedIn and the Browserless fallback; devtools evidence and leak flags; roles, Ask TalNex and custom tests; the remote live browser and live wall; the jobs panel and pipeline graph; repository engineering quality; the tabbed report pages |
| **Abhay Agarwal** | AI acting layer and sandbox | Resume reading, coding-profile readers and the recruiter report; rule checks, originality and the copy check between teams; the sandbox AI side (stack detection, route discovery, API tests, repo tests, code review); authorship proof from git history; voice walkthroughs and guided tours; model-free simple steps in the acting layer; the planted test apps, login lab, expected answers and gate reports |
| **Devesh Wadhwani** | Website | The Next.js website: sign-in, dashboards, the recruiter and hackathon forms, confirm and live progress, the candidate report, proof cards and comparison, authorship and walkthrough views; the contact-sheet redesign and the landing page film; the SMS Relay Android app |

## Acknowledgements

- **TinyFish** for Fetch and the remote Browser that give TalNex its hands and eyes.
- **Azure AI Foundry** and **OpenRouter** for model access.
- **Vercel** for hosting our planted test apps.
- **Browserless** for the browser fallback.
- The **HackIIITD** organizers and mentors.
