"""Add hosted metadata while keeping existing synthetic comparison rows compatible."""
from alembic import op

revision = "0003_hosted"
down_revision = "0002_review"

PRIVATE = ("hosted_members", "hosted_keys", "hosted_sessions", "hosted_limits", "hosted_changes",
           "hosted_schedules", "hosted_incidents", "hosted_audit", "hosted_downloads")


def upgrade():
    op.execute("""
        ALTER TABLE products DROP CONSTRAINT products_environment_check;
        ALTER TABLE products ADD CONSTRAINT products_environment_check
            CHECK(environment IN ('local','ci','staging','production'));
        ALTER TABLE policies ADD COLUMN rules jsonb;
        GRANT INSERT ON products,builds,policies TO moon_app;
        CREATE TABLE hosted_profile (singleton boolean PRIMARY KEY DEFAULT true CHECK(singleton),
            environment text NOT NULL CHECK(environment IN ('ci','staging','production')));
        CREATE TABLE hosted_directory (tenant_id text PRIMARY KEY REFERENCES tenants);
        GRANT SELECT ON hosted_profile,hosted_directory TO moon_app;
        CREATE TABLE hosted_members (tenant_id text REFERENCES tenants, subject text, actor text NOT NULL,
            role text NOT NULL CHECK(role IN ('admin','developer','reviewer','billing')),
            PRIMARY KEY(tenant_id,subject), UNIQUE(tenant_id,actor));
        CREATE TABLE hosted_sessions (tenant_id text, credential text, subject text NOT NULL,
            replay text NOT NULL, csrf text NOT NULL, expires timestamptz NOT NULL,
            revoked boolean NOT NULL DEFAULT false,
            PRIMARY KEY(tenant_id,credential), UNIQUE(tenant_id,replay),
            FOREIGN KEY(tenant_id,subject) REFERENCES hosted_members);
        CREATE TABLE hosted_keys (tenant_id text, key_id text, product_id text NOT NULL,
            label text NOT NULL, verifier text NOT NULL, created timestamptz NOT NULL DEFAULT now(),
            revoked timestamptz, PRIMARY KEY(tenant_id,key_id),
            FOREIGN KEY(tenant_id,product_id) REFERENCES products);
        CREATE TABLE hosted_limits (tenant_id text REFERENCES tenants, credential text,
            bucket bigint NOT NULL, used integer NOT NULL, PRIMARY KEY(tenant_id,credential));
        CREATE TABLE hosted_downloads (tenant_id text, token text, session text NOT NULL,
            run_id text NOT NULL, revision int NOT NULL, expires timestamptz NOT NULL,
            PRIMARY KEY(tenant_id,token), FOREIGN KEY(tenant_id,run_id,revision) REFERENCES reports);
        CREATE TABLE hosted_changes (tenant_id text, product_id text, version text, rules jsonb NOT NULL,
            proposed_by text NOT NULL, approved_by text, created timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY(tenant_id,product_id,version), FOREIGN KEY(tenant_id,product_id) REFERENCES products,
            CHECK(approved_by IS DISTINCT FROM proposed_by));
        CREATE TABLE hosted_schedules (tenant_id text, product_id text, schedule_id text, spec jsonb NOT NULL,
            minutes int NOT NULL CHECK(minutes BETWEEN 5 AND 10080), enabled boolean NOT NULL DEFAULT true,
            next_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(tenant_id,product_id,schedule_id),
            FOREIGN KEY(tenant_id,product_id) REFERENCES products);
        CREATE TABLE hosted_incidents (tenant_id text REFERENCES tenants, id text, owner text NOT NULL,
            category text NOT NULL, state text NOT NULL DEFAULT 'open', created timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY(tenant_id,id));
        CREATE TABLE hosted_audit (tenant_id text REFERENCES tenants, event text NOT NULL,
            actor text NOT NULL, at timestamptz NOT NULL DEFAULT now());
        GRANT SELECT ON hosted_members TO moon_app;
        GRANT SELECT,INSERT ON hosted_sessions,hosted_keys,hosted_changes,hosted_schedules,hosted_incidents,
            hosted_limits,hosted_audit,hosted_downloads TO moon_app;
        GRANT DELETE ON hosted_downloads TO moon_app;
        GRANT UPDATE(revoked) ON hosted_sessions,hosted_keys TO moon_app;
        GRANT UPDATE(approved_by) ON hosted_changes TO moon_app;
        GRANT UPDATE(enabled,next_at) ON hosted_schedules TO moon_app;
        GRANT UPDATE(state,owner) ON hosted_incidents TO moon_app;
        GRANT UPDATE(bucket,used) ON hosted_limits TO moon_app;
    """)
    for table in PRIVATE:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""CREATE POLICY workspace ON {table} TO moon_app
            USING (tenant_id=current_setting('moon.tenant',true))
            WITH CHECK (tenant_id=current_setting('moon.tenant',true))""")


def downgrade():
    raise RuntimeError("Keep the additive schema during rollback to preserve hosted records")
