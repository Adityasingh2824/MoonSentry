"""Append-only review decisions and private report manifests."""
from alembic import op

revision = "0002_review"
down_revision = "0001_offline"


def upgrade():
    op.execute("""
        ALTER TABLE runs ADD COLUMN cancelled_at timestamptz, ADD COLUMN cancel_key text;
        GRANT UPDATE(cancelled_at,cancel_key) ON runs TO moon_app;
        CREATE TABLE reviews (
            tenant_id text, trial_id text, revision integer CHECK(revision>0),
            reviewer text NOT NULL, outcome text NOT NULL CHECK(outcome IN ('confirmed','dismissed','unresolved')),
            rationale text NOT NULL CHECK(length(trim(rationale)) BETWEEN 1 AND 500),
            disputed boolean NOT NULL, adjudication boolean NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            key_hash text NOT NULL, request_hash text NOT NULL,
            PRIMARY KEY(tenant_id,trial_id,revision),
            UNIQUE(tenant_id,reviewer,key_hash),
            FOREIGN KEY(tenant_id,trial_id) REFERENCES trials
        );
        CREATE TABLE reports (
            tenant_id text, run_id text, revision integer CHECK(revision>0),
            author text NOT NULL, key_hash text NOT NULL, review_count integer NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            object_id uuid NOT NULL, digest text NOT NULL,
            PRIMARY KEY(tenant_id,run_id,revision),
            UNIQUE(tenant_id,author,key_hash),
            FOREIGN KEY(tenant_id,run_id) REFERENCES runs
        );
        GRANT SELECT,INSERT ON reviews,reports TO moon_app;
    """)
    for table in ("reviews", "reports"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""CREATE POLICY workspace ON {table} TO moon_app
            USING (tenant_id=current_setting('moon.tenant',true))
            WITH CHECK (tenant_id=current_setting('moon.tenant',true))""")


def downgrade():
    op.drop_table("reports")
    op.drop_table("reviews")
    op.drop_column("runs", "cancelled_at")
    op.drop_column("runs", "cancel_key")
