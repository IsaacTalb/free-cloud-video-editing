CREATE TABLE jobs (
  id TEXT PRIMARY KEY,
  chat_id TEXT NOT NULL,
  style TEXT NOT NULL,
  kind TEXT NOT NULL CHECK(kind IN ('script','idea','scenes')),
  prompt TEXT NOT NULL,
  state TEXT NOT NULL CHECK(state IN ('draft','queued','running','delivered','failed','needs_review','cancelled')),
  created_at INTEGER NOT NULL,
  updated_at INTEGER NOT NULL,
  dispatched_at INTEGER,
  run_token TEXT,
  detail TEXT
);
CREATE INDEX jobs_state_created ON jobs(state,created_at);
CREATE TABLE updates (id INTEGER PRIMARY KEY, created_at INTEGER NOT NULL);
