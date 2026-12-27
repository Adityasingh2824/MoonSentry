import { NextRequest, NextResponse } from "next/server";

const cookie = "moon_local_session";
const backend = "http://127.0.0.1:8000";
const loopback = "127.0.0.1:3000";
const headers = { "Cache-Control": "private, no-store", "Referrer-Policy": "no-referrer" };
const failure = (status: number) => NextResponse.json({ status }, { status, headers });

async function relay(request: NextRequest, context: RouteContext<"/console/api/[...path]">) {
  const gateway = process.env.CONSOLE_GATEWAY;
  if (!gateway || process.env.APP_ENV !== "local" || process.env.NODE_ENV !== "development"
      || request.headers.get("host") !== loopback) return failure(404);
  const { path } = await context.params;
  if (!path.every(s => /^[a-zA-Z0-9_-]+$/.test(s))) return failure(404);
  const route = "/" + path.join("/");
  const login = route === "/extensions/v1/local/sessions" && request.method === "POST";
  const logout = route === "/extensions/v1/local/session" && request.method === "DELETE";
  if (request.method !== "GET" && request.headers.get("origin") !== "http://" + loopback) return failure(403);
  const credential = login ? gateway : request.cookies.get(cookie)?.value;
  if (!credential) return failure(401);
  const key = request.headers.get("Idempotency-Key");
  if (request.method === "POST" && !key) return failure(422);
  try {
    const response = await fetch(backend + route + request.nextUrl.search, {
      method: request.method, redirect: "error", cache: "no-store",
      signal: AbortSignal.timeout(15000),
      headers: { Authorization: "Bearer " + credential, "Content-Type": "application/json",
        ...(key ? {"Idempotency-Key": key} : {}) },
      body: request.method === "POST" ? await request.text() : undefined,
    });
    if (!response.ok && !logout) return failure(response.status);
    if (login || logout) {
      const result = NextResponse.json({ok:true}, {headers});
      result.cookies.set(cookie, login ? (await response.json()).session : "", {
        httpOnly: true, sameSite: "strict", path: "/console", maxAge: login ? 3600 : 0,
      });
      return result;
    }
    const type = response.headers.get("content-type") || "application/json";
    if (type === "application/pdf") {
      return new Response(response.body, { headers: { ...headers, "Content-Type": type,
        "Content-Disposition": response.headers.get("content-disposition") || "attachment",
        "X-Content-Type-Options": "nosniff", "Content-Security-Policy": "default-src 'none'; sandbox" } });
    }
    const data = await response.json();
    if (data.url) data.url = "/console/api" + new URL(data.url).pathname;
    return NextResponse.json(data, {status: response.status, headers});
  } catch {
    return failure(503);
  }
}

export { relay as GET, relay as POST, relay as DELETE };
