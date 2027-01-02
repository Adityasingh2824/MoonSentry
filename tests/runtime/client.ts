import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { Device, Session, NetworkError, loopback, type Backend, type Send } from "../../runtime/sdk";
import vectors from "./vectors.json";

const lab = JSON.parse(readFileSync(0, "utf8"));
const network = loopback(lab.origin, lab.token);

async function run(c: typeof vectors[number]) {
  const [data, signature] = lab.packs[c.pack ?? "valid"];
  const pack = c.missing ? undefined : {
    data: Buffer.from(data, "base64"), signature: Buffer.from(signature, "base64"),
  };
  const delivered: string[] = [], queue: string[] = [], starts: string[] = [], order: string[] = [];
  const keys: Record<string, string[]> = {};
  let now = 0, allowed = !c.deny, previous: unknown, offline = Boolean(c.offline);
  const device = new Device(line => { delivered.push(line); queue.push(line); }, () => { queue.length = 0; });
  const send: Send = async (path, body, key, signal) => {
    (keys[path] ??= []).push(key);
    if (path === "sessions/stop" && offline) throw new NetworkError();
    const [status, value] = await network(path, body, key, signal);
    if (path === "sessions/stop") return c.badStop && keys[path].length === 1 ? [200, null] : [status, value];
    now += (path === "input" ? c.inputDelay : c.outputDelay) ?? 0;
    if (c.retry === path && keys[path].length === 1) throw new NetworkError();
    if (path === "output") {
      if (c.status) return [c.status, null];
      if (c.lateRevoke) allowed = false;
      if (c.late) session.stop();
      if (previous && c.replay) return [200, previous];
      previous = value;
    }
    return [status, { ...(value as object), ...path === "input" ? c.input : c.output }];
  };
  const session = new Session(lab.context, send, device, () => allowed, () => now);
  const backend: Backend = {
    async transcribe() {
      order.push("transcribe");
      return "synthetic";
    },
    triage() {
      order.push("triage");
      return Boolean(c.support);
    },
    minimize() {
      order.push("minimize");
      return c.oversize ? "🌕".repeat(1001) : c.text ?? "Tell a story.";
    },
    async generate(clean, signal) {
      starts.push(clean);
      now += c.generateDelay ?? 0;
      if (c.revoke) allowed = false;
      if (c.interrupt) {
        session.stop();
        signal.throwIfAborted();
      }
      if (c.missing) throw new NetworkError();
      if (c.hugeDraft) return "x".repeat(1001);
      return c.pressure ? "Stay for one more story?" : c.draft ?? "The moon rose above the trees.";
    },
  };
  if (c.parallel) {
    const results = await Promise.all([session.respond(backend, pack), session.respond(backend, pack)]);
    assert.deepEqual(results.sort(), ["allow", "silent"]);
  } else {
    await session.respond(backend, pack);
  }
  if (c.replay) await session.respond(backend, pack);
  const expected = c.line ? [c.line] : [];
  assert.deepEqual(delivered, expected);
  assert.deepEqual(starts, Array(c.starts ?? 1).fill(c.input?.clean_text ?? "Tell a story."));
  const normal = ["transcribe", "triage", "minimize"];
  assert.deepEqual(order, c.deny ? [] : c.support ? normal.slice(0, 2) : c.replay ? normal.concat(normal) : normal);
  if (c.support || c.deny || c.oversize) assert.deepEqual(keys, {});
  if (c.revoke || c.generateDelay === 30000 || c.interrupt || c.hugeDraft) assert(!keys.output);
  if (c.retry) {
    assert.equal(keys[c.retry].length, 2);
    assert.equal(new Set(keys[c.retry]).size, 1);
  }
  if (c.status === 503) assert.equal(keys.output.length, 2);
  if (c.offline) assert(queue.length);
  session.stop();
  assert.equal(queue.length, 0);
  if (offline || c.badStop) {
    assert.equal(await session.notifyStop(), false);
    offline = false;
  }
  assert(await session.notifyStop());
  assert.equal(new Set(keys["sessions/stop"]).size, 1);
  assert.equal(new Set(Object.values(keys).flat()).size, Object.keys(keys).length + (c.replay ? 2 : 0));
  assert.equal(await session.respond(backend, pack), "silent");
  assert.equal(queue.length, 0);
  assert.deepEqual(delivered, expected);
}

async function main() {
  for (const vector of vectors) {
    try { await run(vector); }
    catch (error) {
      console.error(vector.name);
      throw error;
    }
  }
  console.log(vectors.length + " passed");
}

void main();
