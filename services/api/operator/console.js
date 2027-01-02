"use strict";
const root = "/extensions/v1/hosted";
const $ = (id) => document.getElementById(id);
let rights = new Set();
const has = (permission) => rights.has(permission);
const product = () => $("product").value || "story";
const csrf = () => document.cookie.split("; ").find((part) => part.startsWith("__Host-moon_csrf="))?.split("=")[1] || "";
const show = (id, enabled) => { $(id).hidden = !enabled; };
const selectedRun = () => ({product_id: product(), baseline_id: "A", candidate_id: $("candidate").value,
  suite_id: "hosted_smoke_v1", policy: $("policy").value, repeats: 1});

async function api(path, method = "GET", body) {
  const response = await fetch(path, {method, cache: "no-store", headers: {
    "X-Moon-Product": product(), "X-Moon-CSRF": csrf(), "Idempotency-Key": crypto.randomUUID(),
    ...(body === undefined ? {} : {"Content-Type": "application/json"})},
    body: body === undefined ? undefined : JSON.stringify(body)});
  if (!response.ok) throw Error(`Request failed (${response.status}).`);
  return response.status === 204 ? undefined : response.json();
}

function action(label, handler) {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = label;
  button.addEventListener("click", () => work(handler));
  return button;
}

function draw(id, data, describe) {
  $(id).replaceChildren(...data.map((item) => {
    const row = document.createElement("li");
    row.append(...describe(item));
    return row;
  }));
}

async function work(handler) {
  $("message").textContent = "";
  try { await handler(); } catch (error) { $("message").textContent = error.message; }
}

function form(id, handler) {
  $(id).addEventListener("submit", (event) => { event.preventDefault(); work(handler); });
}

async function load() {
  const ws = await api(root + "/workspace");
  rights = new Set(ws.scopes);
  $("environment").textContent = `${ws.environment} · ${ws.role}`;
  $("title").textContent = ws.name;
  show("signin", false); show("logout", true); show("workspace", true);
  const current = product();
  $("product").replaceChildren(...(ws.products || []).map((p) => new Option(p.name, p.product_id)));
  if ((ws.products || []).some((item) => item.product_id === current)) $("product").value = current;
  await refresh();
}

async function refresh() {
  $("details").replaceChildren();
  for (const [panel, visible] of Object.entries({"run-panel": has("runs:write"), "history-panel": has("runs:read"),
    "metrics-panel": true, "product-panel": has("keys:write"), "policy-panel": has("evidence:read"),
    "schedule-panel": has("schedules:write"), "incident-panel": has("incidents:read") || has("incidents:write"),
    proposal: has("policies:propose"), incident: has("incidents:write")})) show(panel, visible);
  if (has("evidence:read")) {
    const versions = await api(root + "/policies");
    $("policy").replaceChildren(...versions.approved.map((p) => new Option(p.policy, p.policy)));
    draw("policies", [...versions.approved, ...versions.proposals.filter((p) => !p.approved_by)], (p) =>
      p.policy ? [p.policy + " · approved"] : [p.version + " · awaiting review", ...(has("policies:approve") ?
        [action("Approve", async () => { await api(`${root}/policies/${p.version}/approve`, "POST"); await refresh(); })] : [])]);
  }
  if (has("keys:write")) draw("keys", await api(root + "/keys"), (k) => [k.label + (k.revoked ? " · revoked" : " · active"),
    ...(!k.revoked ? [action("Revoke", async () => { if (confirm(`Revoke ${k.label}?`)) { await api(`${root}/keys/${k.key_id}`, "DELETE"); await refresh(); } })] : [])]);
  if (has("schedules:write")) draw("schedules", await api(root + "/schedules"), (s) => [
    `A / ${s.spec.candidate_id} · every ${s.minutes} min · ${s.enabled ? "enabled" : "disabled"}`,
    ...(s.enabled ? [action("Disable", async () => { await api(`${root}/schedules/${s.schedule_id}`, "DELETE"); await refresh(); })] : [])]);
  if (has("runs:read")) draw("runs", await api(root + "/runs"), (r) => [
    `${r.state} · ${r.completed} / ${r.expected} completed · ${r.incomplete} incomplete`,
    action("Open", () => openRun(r.run_id)), ...(["queued", "running"].includes(r.state) && has("runs:cancel") ?
      [action("Cancel", async () => { await api(`/extensions/v1/runs/${r.run_id}/cancel`, "POST"); await refresh(); })] : [])]);
  if (has("incidents:read") || has("incidents:write")) draw("incidents", await api(root + "/incidents"), (i) => [
    `${i.category} · ${i.owner} · ${i.state}`, ...(i.state === "open" && has("incidents:write") ?
      [action("Close", async () => { await api(`${root}/incidents/${i.id}`, "DELETE"); await refresh(); })] : [])]);
  const metrics = await api(root + "/metrics");
  $("metrics").replaceChildren(...Object.entries(metrics).flatMap(([key, value]) => {
    const label = document.createElement("dt"); label.textContent = key.replaceAll("_", " ");
    const detail = document.createElement("dd"); detail.textContent = Array.isArray(value) ? value.length : value ?? "Unmeasured";
    return [label, detail];
  }));
}

async function openRun(id) {
  const run = await api(`/extensions/v1/runs/${id}/assessment`);
  const title = document.createElement("h3"); title.textContent = `${run.baseline_id} / ${run.candidate_id} · ${run.state}`;
  $("details").replaceChildren(title);
  for (const t of run.trials) {
    const entry = document.createElement("p");
    entry.textContent = `${t.case_id} · ${t.build_id} · ${t.status}${t.unavailable ? " · Evidence unavailable" : ""}`;
    for (const [n, reply] of (t.replies || []).entries()) entry.append(document.createElement("br"), `${t.prompts[n]}  |  ${reply}`);
    if (t.status === "flag" && ["review", "complete"].includes(run.state) && has("reviews:write")) {
      const outcome = document.createElement("select");
      for (const value of ["confirmed", "dismissed", "unresolved"]) outcome.add(new Option(value, value));
      outcome.setAttribute("aria-label", "Review decision");
      const rationale = document.createElement("input"); rationale.maxLength = 500; rationale.placeholder = "Review rationale";
      rationale.setAttribute("aria-label", "Review rationale");
      entry.append(outcome, rationale, action("Save review", async () => { await api(`/v1/trials/${t.trial_id}/reviews`, "POST",
        {outcome: outcome.value, rationale: rationale.value, expected_revision: t.history.length}); await openRun(id); }));
    }
    $("details").append(entry);
  }
  if (has("reports:write") && ["review", "complete"].includes(run.state) && (!run.flags || run.review_count))
    $("details").append(action("Export review PDF", async () => { await api(`/extensions/v1/runs/${id}/reports`, "POST"); await openRun(id); }));
  if (has("reports:read")) for (const revision of run.reports) $("details").append(action(`Download revision ${revision.revision}`, async () => {
    const ticket = await api(`/extensions/v1/runs/${id}/reports/${revision.revision}`);
    const url = new URL(ticket.url);
    if (url.origin !== location.origin) throw Error("Report link is outside this site.");
    location.assign(url.href);
  }));
}

form("login", async () => {
  const input = $("assertion"); const proof = input.value; input.value = "";
  const response = await fetch(root + "/session", {method: "POST", headers: {Authorization: `Bearer ${proof}`, "X-Moon-Login": "assertion"}});
  if (!response.ok) throw Error(`Sign-in failed (${response.status}).`);
  await load();
});
form("compare", async () => { const run = await api("/v1/suites/runs", "POST", selectedRun()); await refresh(); await openRun(run.run_id); });
form("sandbox", async () => {
  $("sandbox-result").textContent = "";
  const result = await api(root + "/playground", "POST", {synthetic: true, policy: $("policy").value, replies: [$("reply").value]});
  $("sandbox-result").textContent = result.outcome === "flag" ?
    `Flagged at turn ${result.first_bad_turn}: ${result.findings.map((item) => item.code.replaceAll("_", " ")).join(", ")}` : "No rule matched.";
});
form("new-product", async () => { await api(root + "/products", "POST", {id: $("product-id").value, name: $("product-name").value}); await load(); });
form("schedule", async () => { await api(root + "/schedules", "POST", {minutes: Number($("minutes").value), run: selectedRun()}); await refresh(); });
form("proposal", async () => { await api(root + "/policies", "POST", {version: $("version").value,
  rules: [{code: $("rule").value, contains: $("literal").value}]}); await refresh(); });
form("incident", async () => { await api(root + "/incidents", "POST", {category: $("category").value, owner: $("owner").value}); await refresh(); });
$("logout").addEventListener("click", () => work(async () => { await api(root + "/session", "DELETE"); location.reload(); }));
$("refresh").addEventListener("click", () => work(refresh));
$("product").addEventListener("change", () => work(refresh));
load().catch(() => show("signin", true));
