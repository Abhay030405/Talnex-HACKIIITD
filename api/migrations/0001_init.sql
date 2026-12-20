-- TalNex schema, version 1: one shared website, two sides (recruiter and hackathon) that work the same way.
--
--   batches   one resume upload (recruiter) or one list of pasted links (hackathon)
--   projects  one box on the right: a project with its live link
--   claims    what the project says it can do; each is tested on the live site
--   tests     one press of "Test" on a project; only one test runs at a time, across the whole site
--   test_runs one browser run for one claim (a claim can take a few tries)
--   steps     what happened in each step of a run, with its screenshot
--   results   the final verdict for each claim
--   messages  the chat on the left: the test's live steps, then the questions and answers
--   usage_log one row per model call or browser session, with its cost

CREATE TABLE batches (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    side        text NOT NULL CHECK (side IN ('recruiter', 'hackathon')),
    label       text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX batches_side_idx ON batches (side, created_at DESC);

CREATE TABLE projects (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    batch_id     uuid NOT NULL REFERENCES batches(id) ON DELETE CASCADE,
    position     integer NOT NULL DEFAULT 0,
    name         text NOT NULL,
    live_url     text,
    repo_url     text,
    -- The resume lines about the project, or what the organizer says it should do. Data, never orders.
    description  text NOT NULL DEFAULT '',
    status       text NOT NULL DEFAULT 'new' CHECK (status IN ('new', 'testing', 'done', 'failed')),
    summary      text,
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX projects_batch_idx ON projects (batch_id, position);

CREATE TABLE claims (
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id         uuid NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    text               text NOT NULL,
    claim_group        text NOT NULL,
    importance         smallint NOT NULL CHECK (importance IN (1, 2, 3)),
    source             text NOT NULL CHECK (source IN ('resume', 'description', 'site')),
    track              text NOT NULL DEFAULT 'live' CHECK (track = 'live'),
    testable           boolean NOT NULL DEFAULT true,
    untestable_reason  text,
    created_at         timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX claims_project_idx ON claims (project_id);

CREATE TABLE tests (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id   uuid NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    status       text NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'done', 'failed', 'stopped')),
    -- The storage key of the newest frame of the remote browser, while the test runs.
    live_key     text,
    error        text,
    started_at   timestamptz NOT NULL DEFAULT now(),
    finished_at  timestamptz
);
-- Only one test may run at a time, across the whole site.
CREATE UNIQUE INDEX tests_one_running ON tests ((true)) WHERE status = 'running';
CREATE INDEX tests_project_idx ON tests (project_id, started_at DESC);

CREATE TABLE test_runs (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    claim_id    uuid NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
    try_number  smallint NOT NULL DEFAULT 1,
    track       text NOT NULL DEFAULT 'live' CHECK (track = 'live'),
    test_type   text NOT NULL CHECK (test_type IN ('normal', 'known_answer', 'repeat', 'bad_input', 'access')),
    method      text,
    started_at  timestamptz,
    ended_at    timestamptz,
    outcome     text CHECK (outcome IN ('passed', 'failed', 'blocked', 'error'))
);
CREATE INDEX test_runs_claim_idx ON test_runs (claim_id, started_at);

CREATE TABLE steps (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id       uuid NOT NULL REFERENCES test_runs(id) ON DELETE CASCADE,
    step_number  integer NOT NULL,
    kind         text NOT NULL CHECK (kind = 'screen'),
    action       text NOT NULL,
    expected     text,
    observed     text,
    proof_key    text,
    duration_ms  integer,
    devtools     jsonb,
    created_at   timestamptz NOT NULL DEFAULT now(),
    UNIQUE (run_id, step_number)
);

CREATE TABLE results (
    claim_id             uuid PRIMARY KEY REFERENCES claims(id) ON DELETE CASCADE,
    verdict              text NOT NULL CHECK (verdict IN ('works', 'partly_works', 'broken', 'could_not_test')),
    confidence           text NOT NULL CHECK (confidence IN ('high', 'medium', 'low', 'disagree')),
    reason               text NOT NULL,
    second_model_agreed  boolean,
    proof_keys           text[] NOT NULL DEFAULT '{}',
    created_at           timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE messages (
    id          bigserial PRIMARY KEY,
    project_id  uuid NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    test_id     uuid REFERENCES tests(id) ON DELETE SET NULL,
    -- agent: what the test is doing; user: the reviewer's question; assistant: TalNex's answer.
    role        text NOT NULL CHECK (role IN ('agent', 'user', 'assistant')),
    kind        text NOT NULL CHECK (kind IN ('text', 'claim', 'step', 'check', 'verdict', 'summary', 'error')),
    text        text NOT NULL,
    data        jsonb NOT NULL DEFAULT '{}',
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX messages_project_idx ON messages (project_id, id);

CREATE TABLE usage_log (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    -- The test the call was made for (no foreign key: a usage row outlives what it was for).
    job_id       uuid,
    service      text NOT NULL,
    model        text,
    tokens_in    integer,
    tokens_out   integer,
    duration_ms  integer,
    cost_usd     numeric(10,5),
    created_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX usage_log_service_idx ON usage_log (service);
