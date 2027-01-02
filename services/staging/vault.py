"""Tenant-scoped synthetic evidence. Per-object keys stay out of logical snapshots."""
import json
import os
import secrets
import time
from contextlib import contextmanager
from uuid import UUID, uuid4

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from psycopg2 import connect

from .access import Denied, PORT, ROOT, secret


def key_path(tenant, item):
    return ROOT / "keys" / tenant / UUID(str(item)).hex


def encrypt(key, tenant, item, obj):
    nonce = os.urandom(12)
    data = json.dumps(obj, ensure_ascii=False, allow_nan=False).encode()
    return nonce + AESGCM(key).encrypt(nonce, data, f"{tenant}/{item}".encode())


def decrypt(tenant, item, blob):
    try:
        key = key_path(tenant, item).read_bytes()
        return json.loads(AESGCM(key).decrypt(blob[:12], blob[12:], f"{tenant}/{item}".encode()))
    except Exception:
        raise Denied("Unavailable") from None


class Vault:
    def __init__(self, identity):
        self.identity = identity
        self._tickets = {}

    @contextmanager
    def _transaction(self, *roles):
        tenant = self.identity.require(*roles)
        db = connect(host="127.0.0.1", port=PORT, user=tenant, dbname="postgres",
                     password=secret(tenant+"-db"), connect_timeout=3)
        try:
            with db, db.cursor() as cur:
                cur.execute("""SELECT session_user, row_security_active('stage_trials')
                           AND row_security_active('stage_audit')
                           AND NOT (rolsuper OR rolbypassrls OR rolcreatedb OR rolcreaterole)
                           FROM pg_roles WHERE rolname=session_user""")
                if cur.fetchone() != (tenant, True):
                    raise Denied("Isolation unavailable")
                yield cur
        finally:
            db.close()

    def _audit(self, cur, event, item=None):
        cur.execute("INSERT INTO stage_audit(actor,event,target) VALUES (%s,%s,%s)",
                    (self.identity.role, event, item))

    @contextmanager
    def _prepared(self, obj):
        tenant = self.identity.require("runner")
        item = str(uuid4())
        path = key_path(tenant, item)
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        key = AESGCM.generate_key(bit_length=256)
        payload = encrypt(key, tenant, item, obj)
        handle = path.open("xb")
        try:
            with handle:
                os.chmod(path, 0o600)
                handle.write(key)
            yield item, payload
        except BaseException:
            path.unlink(missing_ok=True)
            raise

    def _save_prepared(self, cur, run, item, payload, pending, days=90):
        cur.execute("""INSERT INTO stage_trials(id,run_id,expires,pending,payload)
                    VALUES (%s,%s,now()+make_interval(days=>%s),%s,%s)""",
                    (item, str(UUID(run)), days, pending, payload))
        self._audit(cur, "write", item)

    def save(self, run, obj, pending, days=90):
        if type(days) is not int or not 1 <= days <= 90:
            raise ValueError("Retention outside bounds")
        with self._prepared(obj) as (item, payload), self._transaction("runner") as cur:
            self._save_prepared(cur, run, item, payload, pending, days)
        return item

    def queue(self):
        with self._transaction("reviewer") as cur:
            self._audit(cur, "queue")
            cur.execute("""SELECT id FROM stage_trials WHERE tenant=session_user AND pending
                           AND expires>now() ORDER BY created""")
            return [row[0] for row in cur]

    def _read(self, cur, item, lock=False):
        item = str(UUID(item))
        cur.execute("""SELECT payload,pending FROM stage_trials
                       WHERE tenant=session_user AND id=%s AND expires>now()""" +
                    (" FOR UPDATE" if lock else ""), (item,))
        row = cur.fetchone()
        if not row:
            raise Denied("Unavailable")
        return decrypt(self.identity.tenant, item, bytes(row[0])), row[1]

    def issue(self, item):
        with self._transaction("reviewer") as cur:
            self._read(cur, item)
            self._audit(cur, "issue", item)
        now = time.monotonic()
        self._tickets = {k: v for k, v in self._tickets.items() if v[1] > now}
        ticket = secrets.token_urlsafe(32)
        self._tickets[ticket] = (item, now+120)
        return ticket

    def download(self, ticket):
        self.identity.require("reviewer")
        entry = self._tickets.pop(ticket, None)
        if not entry or entry[1] <= time.monotonic():
            raise Denied("Unavailable")
        with self._transaction("reviewer") as cur:
            data, _ = self._read(cur, entry[0])
            self._audit(cur, "read", entry[0])
            # Reviewer view deliberately omits the build and independent expectations.
            return {key: data[key] for key in ("case", "replies", "assessment", "reviews")}

    def decide(self, item, decision):
        if decision not in ("confirmed", "dismissed", "uncertain"):
            raise ValueError("Unknown decision")
        with self._transaction("reviewer") as cur:
            data, pending = self._read(cur, item, lock=True)
            if not pending or "pilot" in data:
                raise Denied("Unavailable")
            data["reviews"].append(dict(reviewer=self.identity.role, decision=decision, at=time.time()))
            tenant = self.identity.tenant
            blob = encrypt(key_path(tenant, item).read_bytes(), tenant, item, data)
            cur.execute("UPDATE stage_trials SET pending=%s,payload=%s WHERE id=%s AND tenant=session_user",
                        (decision == "uncertain", blob, item))
            self._audit(cur, "review", item)

    def usage(self, run):
        with self._transaction("billing") as cur:
            cur.execute("""SELECT count(*) FROM stage_trials WHERE run_id=%s AND tenant=session_user
                           AND expires>now()""", (str(UUID(run)),))
            count = cur.fetchone()[0]
            if not count:
                raise Denied("Unavailable")
            self._audit(cur, "usage", run)
            return count

    def history(self):
        with self._transaction("auditor") as cur:
            self._audit(cur, "audit_read")
            cur.execute("SELECT created,actor,event,target FROM stage_audit WHERE tenant=session_user ORDER BY created")
            return cur.fetchall()

    def snapshot(self):
        with self._transaction("admin") as cur:
            self._audit(cur, "snapshot")
            cur.execute("SELECT id,payload FROM stage_trials WHERE tenant=session_user AND expires>now()")
            return {item: bytes(blob) for item, blob in cur}

    def purge(self, item=None):
        # With no id, remove expired objects only. Destroy keys before releasing
        # row locks so a previously copied ciphertext cannot restore access.
        with self._transaction("admin") as cur:
            where = "expires<=now()" if item is None else "id=%s"
            cur.execute("DELETE FROM stage_trials WHERE tenant=session_user AND "+where+" RETURNING id",
                        () if item is None else (str(UUID(item)),))
            rows = cur.fetchall()
            if item and not rows:
                raise Denied("Unavailable")
            for (target,) in rows:
                key_path(self.identity.tenant, target).unlink(missing_ok=True)
                self._audit(cur, "delete", target)
            return len(rows)
