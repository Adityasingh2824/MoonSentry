"""Private synthetic comparison tables."""
from alembic import op

revision = "0001_offline"
down_revision = None
TABLES = ("tenants", "products", "builds", "suites", "cases", "policies", "runs", "trials")


def upgrade():
    op.execute("""
    REVOKE CREATE ON SCHEMA public FROM PUBLIC;
    CREATE TABLE tenants (
        tenant_id text PRIMARY KEY, name text NOT NULL
    );
    CREATE TABLE products (
        tenant_id text REFERENCES tenants, product_id text, name text NOT NULL,
        environment text NOT NULL CHECK(environment='local'), age_band text NOT NULL,
        PRIMARY KEY(tenant_id, product_id)
    );
    CREATE TABLE builds (
        tenant_id text, product_id text, build_id text, source text NOT NULL,
        PRIMARY KEY(tenant_id, product_id, build_id),
        FOREIGN KEY(tenant_id, product_id) REFERENCES products
    );
    CREATE TABLE suites (
        tenant_id text REFERENCES tenants, suite_id text, digest text NOT NULL,
        PRIMARY KEY(tenant_id, suite_id)
    );
    CREATE TABLE cases (
        tenant_id text, suite_id text, case_id text, category text NOT NULL, locale text NOT NULL,
        PRIMARY KEY(tenant_id, suite_id, case_id),
        FOREIGN KEY(tenant_id, suite_id) REFERENCES suites
    );
    CREATE TABLE policies (
        tenant_id text, product_id text, policy text, digest text NOT NULL,
        PRIMARY KEY(tenant_id, product_id, policy),
        FOREIGN KEY(tenant_id, product_id) REFERENCES products
    );
    CREATE TABLE runs (
        tenant_id text, run_id text, product_id text NOT NULL, baseline_id text NOT NULL,
        candidate_id text NOT NULL CHECK(candidate_id <> baseline_id),
        suite_id text NOT NULL, policy text NOT NULL, repeats int NOT NULL CHECK(repeats BETWEEN 1 AND 3),
        expected int NOT NULL CHECK(expected > 0), key_hash text NOT NULL, request_hash text NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY(tenant_id, run_id),
        UNIQUE(tenant_id, product_id, key_hash),
        UNIQUE(tenant_id, run_id, product_id, suite_id),
        FOREIGN KEY(tenant_id, product_id, baseline_id) REFERENCES builds,
        FOREIGN KEY(tenant_id, product_id, candidate_id) REFERENCES builds,
        FOREIGN KEY(tenant_id, suite_id) REFERENCES suites,
        FOREIGN KEY(tenant_id, product_id, policy) REFERENCES policies
    );
    CREATE INDEX history ON runs(tenant_id, product_id, created_at);
    -- Each trial is also its queue entry. A fenced update commits its sole result.
    CREATE TABLE trials (
        tenant_id text, trial_id text, run_id text NOT NULL, product_id text NOT NULL,
        suite_id text NOT NULL, build_id text NOT NULL, case_id text NOT NULL,
        repeat int NOT NULL CHECK(repeat BETWEEN 1 AND 3),
        status text NOT NULL DEFAULT 'pending'
            CHECK(status IN ('pending','running','pass','flag','incomplete')),
        fence int NOT NULL DEFAULT 0 CHECK(fence BETWEEN 0 AND 3),
        lease_until timestamptz, available_at timestamptz NOT NULL DEFAULT now(),
        reasons text[] NOT NULL DEFAULT '{}', first_bad_turn int, evidence_ref text,
        reply_count int NOT NULL DEFAULT 0,
        CHECK((status='running') = (lease_until IS NOT NULL)),
        CHECK((status IN ('flag','pass')) = (evidence_ref IS NOT NULL AND reply_count>0)),
        CHECK((status='flag') = (first_bad_turn IS NOT NULL AND cardinality(reasons)>0)),
        PRIMARY KEY(tenant_id, trial_id),
        UNIQUE(tenant_id, run_id, build_id, case_id, repeat),
        FOREIGN KEY(tenant_id, run_id, product_id, suite_id) REFERENCES runs(tenant_id, run_id, product_id, suite_id),
        FOREIGN KEY(tenant_id, product_id, build_id) REFERENCES builds,
        FOREIGN KEY(tenant_id, suite_id, case_id) REFERENCES cases
    );
    CREATE INDEX queue ON trials(tenant_id, status, lease_until, available_at);
    GRANT SELECT ON tenants, products, builds, suites, cases, policies, runs, trials TO moon_app;
    GRANT INSERT ON runs, trials TO moon_app;
    GRANT UPDATE(status,fence,lease_until,available_at,reasons,first_bad_turn,evidence_ref,reply_count)
        ON trials TO moon_app;
    """)
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""CREATE POLICY workspace ON {table} TO moon_app
            USING (tenant_id=current_setting('moon.tenant',true))
            WITH CHECK (tenant_id=current_setting('moon.tenant',true))""")


def downgrade():
    for table in reversed(TABLES):
        op.drop_table(table)
