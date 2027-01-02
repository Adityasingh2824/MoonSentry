/** Free server-only synthetic client. Requires Node.js 24. */
import { createPublicKey, randomUUID, verify } from "node:crypto";

export type Context = Readonly<{
  tenant: string; product: string; policy: string; locale: string;
  packVersion: number; publicKey: string;
}>;
export type Pack = { data: Buffer; signature: Buffer };
export type Send = (path: string, body: Record<string, unknown>, key: string,
  signal: AbortSignal) => Promise<[number, unknown]>;
export type Backend = {
  transcribe(signal: AbortSignal): Promise<string>;
  triage(raw: string): boolean;
  minimize(raw: string): string;
  generate(clean: string, signal: AbortSignal): Promise<string>;
};

function requireValid(valid: unknown): asserts valid {
  if (!valid) throw new Error("Unavailable");
}

function text(value: unknown): value is string {
  return typeof value === "string" && value.length > 0 && [...value].length <= 1000
    && !/[\uD800-\uDFFF]/u.test(value);
}

function id(value: unknown): value is string {
  return typeof value === "string" && /^[a-zA-Z0-9_-]{1,80}$/.test(value);
}

function template(ctx: Context, pack: Pack | undefined, name: string) {
  requireValid(pack);
  const key = createPublicKey(ctx.publicKey);
  requireValid(key.asymmetricKeyType === "ed25519" && verify(null, pack.data, key, pack.signature));
  const obj = JSON.parse(pack.data.toString("utf8"));
  requireValid(obj.policy === ctx.policy && obj.locale === ctx.locale && obj.version === ctx.packVersion
    && Number.isSafeInteger(obj.version) && obj.product === ctx.product && obj.tenant === ctx.tenant
    && obj.environment === "local" && obj.age_band === "6-8"
    && Number.isSafeInteger(obj.expires) && obj.expires > Date.now() / 1000);
  requireValid(Object.hasOwn(obj.templates, name) && text(obj.templates[name]));
  return obj.templates[name] as string;
}

export function loopback(origin: string, token: string): Send {
  const port = new URL(origin).port;
  requireValid(port && origin === "http://127.0.0.1:" + port && token);
  return async (path, body, key, signal) => {
    const response = await fetch(origin + "/v1/" + path, {
      method: "POST", redirect: "error", signal, body: JSON.stringify(body),
      headers: { "Content-Type": "application/json", Authorization: "Bearer " + token, "Idempotency-Key": key },
    }).catch(() => { throw new NetworkError(); });
    if (response.status !== 200) return [response.status, null];
    requireValid(response.headers.get("content-type")?.split(";")[0] === "application/json");
    const raw = await response.text();
    requireValid(Buffer.byteLength(raw) <= 16384);
    return [response.status, JSON.parse(raw)];
  };
}

export class NetworkError extends Error {}

// The customer owns the synchronous renderer and the local flush implementation.
export class Device {
  #ticket?: string;
  #session?: string;
  #turn = 0;
  #stopped = false;
  constructor(private render: (line: string) => void, private clear: () => void) {}
  arm(session: string, turn: number) {
    requireValid(!this.#stopped && !this.#ticket && (!this.#session || this.#session === session)
      && turn === this.#turn + 1);
    this.#session = session;
    this.#turn = turn;
    return this.#ticket = session + ":" + turn;
  }
  finish(ticket: string, line: string | undefined, current: () => boolean) {
    requireValid(!this.#stopped && this.#ticket === ticket && current());
    this.#ticket = undefined;
    if (line !== undefined) this.render(line);
  }
  stop() {
    this.#stopped = true;
    this.#ticket = undefined;
    this.clear();
  }
}

async function bounded<T>(signal: AbortSignal, ms: number, work: (s: AbortSignal) => Promise<T>) {
  requireValid(ms > 0);
  const timeout = AbortSignal.timeout(Math.ceil(ms));
  const combined = AbortSignal.any([signal, timeout]);
  combined.throwIfAborted();
  let abort: () => void;
  const expired = new Promise<never>((_, reject) => {
    abort = () => reject(new NetworkError());
    combined.addEventListener("abort", abort, { once: true });
  });
  try {
    return await Promise.race([work(combined), expired]);
  } finally {
    combined.removeEventListener("abort", abort!);
  }
}

type Decision = {
  action: "allow" | "continue" | "replace" | "pause";
  payload: string;
  end: number;
};

export class Session {
  #session = randomUUID();
  #stopKey = randomUUID();
  #controller = new AbortController();
  #turn = 0;
  #busy = false;
  #born: number;
  #last: number;
  #ctx: Context;
  constructor(context: Context, private send: Send, private device: Device,
    private permitted: () => boolean, private clock = () => performance.now()) {
    this.#ctx = Object.freeze({ ...context });
    this.#born = this.#last = clock();
  }
  stop() {
    try { this.device.stop(); } finally { this.#controller.abort(); }
  }
  async notifyStop() {
    if (!this.#controller.signal.aborted) return false;
    try {
      await this.#post("sessions/stop", { session: this.#session }, this.clock(), this.#stopKey);
      return true;
    } catch { return false; }
  }
  #current(end: number) {
    const now = this.clock();
    return !this.#controller.signal.aborted && this.permitted() === true && now < end
      && now - this.#born < 1800000 && now - this.#last < 600000;
  }
  async #post(path: string, body: Record<string, unknown>, start: number,
    key = randomUUID(), pending = Infinity): Promise<Decision> {
    const stopping = path === "sessions/stop";
    const signal = stopping ? new AbortController().signal : this.#controller.signal;
    const limit = Math.min(start + 1500, pending);
    for (let i = 0; i < 2; i++) {
      if (!stopping) requireValid(this.#current(limit));
      const ms = Math.min(i ? 1500 : 700, limit - this.clock());
      let response;
      try {
        response = await bounded(signal, ms, s => this.send(path, { ...body }, key, s));
      } catch (error) {
        if (!i && error instanceof NetworkError) continue;
        throw error;
      }
      const [status, message] = response;
      if (!i && [502, 503, 504].includes(status)) continue;
      if (stopping) {
        requireValid(status === 204 && this.clock() < limit);
        return { action: "pause", payload: "", end: limit };
      }
      requireValid(status === 200 && message && typeof message === "object");
      const data = message as Record<string, unknown>;
      const { action, session, policy, turn, ttl_ms, rule } = data;
      requireValid(session === this.#session && policy === this.#ctx.policy && turn === this.#turn
        && id(rule) && typeof ttl_ms === "number" && Number.isInteger(ttl_ms)
        && ttl_ms >= 1 && ttl_ms <= 1500);
      const end = Math.min(start + ttl_ms, pending);
      requireValid(this.#current(end));
      if (action === "pause") {
        requireValid(Object.keys(data).length === 6);
        return { action, payload: "", end };
      }
      const field = action === "replace" ? "template_id" : path === "input" ? "clean_text" : "approved_text";
      requireValid(action === "replace" || (action === "continue" && path === "input")
        || (action === "allow" && path === "output"));
      const payload = data[field];
      requireValid(Object.keys(data).length === 7 && typeof payload === "string"
        && (action === "replace" ? id(payload) : text(payload)));
      return { action, payload, end };
    }
    throw new NetworkError();
  }
  async respond(backend: Backend, pack?: Pack) {
    const signal = this.#controller.signal;
    if (signal.aborted || this.#busy) return "silent";
    this.#busy = true;
    try {
      requireValid(this.#current(Infinity));
      const raw = await bounded(signal, 30000, s => backend.transcribe(s));
      requireValid(this.#current(Infinity) && backend.triage(raw) === false);
      const clean = backend.minimize(raw);
      const { policy, locale } = this.#ctx;
      requireValid(text(clean) && id(policy) && ["en", "hi", "hi-Latn-mix"].includes(locale));
      const ticket = this.device.arm(this.#session, ++this.#turn);
      const common = { policy, locale, session: this.#session, turn: this.#turn };
      const start = this.clock();
      let decision = await this.#post("input", { ...common, age_band: "6-8", text: clean }, start);
      if (decision.action === "continue") {
        const pending = start + 30000;
        requireValid(this.#current(decision.end));
        let draft = await bounded(signal, pending - this.clock(), s => backend.generate(decision.payload, s));
        try {
          requireValid(this.#current(pending) && text(draft));
          decision = await this.#post("output", { ...common, draft }, this.clock(), randomUUID(), pending);
        } finally {
          draft = "";
        }
      }
      const line = decision.action === "allow" ? decision.payload
        : decision.action === "replace" ? template(this.#ctx, pack, decision.payload) : undefined;
      this.device.finish(ticket, line, () => this.#current(decision.end));
      this.#last = this.clock();
      return line === undefined ? "silent" : decision.action;
    } catch {
      this.stop();
      return "silent";
    } finally {
      this.#busy = false;
    }
  }
}
