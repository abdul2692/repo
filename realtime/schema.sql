-- Small table with a primary key for Neon Realtime live queries.
-- Row-level security MUST stay disabled on tables read by Neon Realtime (beta).
CREATE TABLE IF NOT EXISTS live_activity (
  id UUID PRIMARY KEY,
  title TEXT NOT NULL,
  source TEXT NOT NULL DEFAULT 'repolearn',
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
