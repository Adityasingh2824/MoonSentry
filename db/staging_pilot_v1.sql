-- Phase 05 local extension. The public HTTP contract does not use these tables.
CREATE TABLE IF NOT EXISTS stage_pilot_runs (
    tenant name NOT NULL DEFAULT session_user,
    id uuid NOT NULL,
    manifest jsonb NOT NULL,
    state text NOT NULL DEFAULT 'queued' CHECK (state IN
        ('queued','running','paused','cancelled','complete','held')),
    reason text,
    created timestamptz NOT NULL DEFAULT now(),
    finished timestamptz,
    PRIMARY KEY (tenant,id)
);
CREATE TABLE IF NOT EXISTS stage_pilot_jobs (
    tenant name NOT NULL DEFAULT session_user,
    run_id uuid NOT NULL,
    ordinal integer NOT NULL,
    case_id text NOT NULL,
    build text NOT NULL,
    repeat integer NOT NULL,
    state text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending','active','complete','failed')),
    attempts integer NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 3),
    timeouts integer NOT NULL DEFAULT 0,
    sessions integer NOT NULL DEFAULT 0,
    closed integer NOT NULL DEFAULT 0,
    mock_calls integer NOT NULL DEFAULT 0,
    elapsed_ms integer NOT NULL DEFAULT 0,
    reason text,
    evidence_id uuid,
    outcome text CHECK (outcome IN ('clear','flag','review')),
    PRIMARY KEY (tenant,run_id,ordinal),
    UNIQUE (tenant,run_id,case_id,build,repeat),
    UNIQUE (tenant,evidence_id),
    FOREIGN KEY (tenant,run_id) REFERENCES stage_pilot_runs(tenant,id)
);
ALTER TABLE stage_pilot_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE stage_pilot_runs FORCE ROW LEVEL SECURITY;
ALTER TABLE stage_pilot_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE stage_pilot_jobs FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS private_pilot_runs ON stage_pilot_runs;
DROP POLICY IF EXISTS private_pilot_jobs ON stage_pilot_jobs;
CREATE POLICY private_pilot_runs ON stage_pilot_runs USING (tenant=session_user) WITH CHECK (tenant=session_user);
CREATE POLICY private_pilot_jobs ON stage_pilot_jobs USING (tenant=session_user) WITH CHECK (tenant=session_user);
GRANT SELECT,INSERT,UPDATE(state,reason,finished) ON stage_pilot_runs TO orchard,harbor;
GRANT SELECT,INSERT,UPDATE(state,attempts,timeouts,sessions,closed,mock_calls,elapsed_ms,reason,evidence_id,outcome)
    ON stage_pilot_jobs TO orchard,harbor;
