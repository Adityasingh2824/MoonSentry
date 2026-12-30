-- Installed only in the separate simulator cluster. The authenticated login,
-- never a caller-controlled settings variable, defines the tenant.
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
CREATE TABLE IF NOT EXISTS stage_trials (
    tenant name NOT NULL DEFAULT session_user,
    id uuid NOT NULL,
    run_id uuid NOT NULL,
    created timestamptz NOT NULL DEFAULT now(),
    expires timestamptz NOT NULL,
    pending boolean NOT NULL,
    payload bytea NOT NULL,
    PRIMARY KEY (tenant,id)
);
CREATE INDEX IF NOT EXISTS stage_queue ON stage_trials (tenant,pending,expires);
CREATE TABLE IF NOT EXISTS stage_audit (
    tenant name NOT NULL DEFAULT session_user,
    created timestamptz NOT NULL DEFAULT now(),
    actor text NOT NULL,
    event text NOT NULL,
    target uuid
);
ALTER TABLE stage_trials ENABLE ROW LEVEL SECURITY;
ALTER TABLE stage_trials FORCE ROW LEVEL SECURITY;
ALTER TABLE stage_audit ENABLE ROW LEVEL SECURITY;
ALTER TABLE stage_audit FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS private_trials ON stage_trials;
DROP POLICY IF EXISTS private_events ON stage_audit;
CREATE POLICY private_trials ON stage_trials USING (tenant=session_user) WITH CHECK (tenant=session_user);
CREATE POLICY private_events ON stage_audit USING (tenant=session_user) WITH CHECK (tenant=session_user);
GRANT SELECT,INSERT,DELETE,UPDATE(pending,payload) ON stage_trials TO orchard,harbor;
GRANT SELECT,INSERT ON stage_audit TO orchard,harbor;
