// Same-origin API proxy. The browser calls /api/* on the frontend; this
// forwards to the FastAPI backend (private, localhost only) and streams the
// response back — including SSE for the hero hop. This is what lets the whole
// app be shared over a single exposed port, with the backend never exposed.

import type { NextRequest } from "next/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const BACKEND = process.env.BACKEND_ORIGIN || "http://127.0.0.1:8000";

async function proxy(
  req: NextRequest,
  ctx: { params: Promise<{ path: string[] }> }
) {
  const { path } = await ctx.params;
  const target = `${BACKEND}/api/${path.join("/")}${req.nextUrl.search}`;
  const method = req.method;
  const body =
    method === "GET" || method === "HEAD" ? undefined : await req.text();

  const upstream = await fetch(target, {
    method,
    headers: {
      "content-type": req.headers.get("content-type") || "application/json",
    },
    body,
  });

  const headers = new Headers();
  const ct = upstream.headers.get("content-type");
  if (ct) headers.set("content-type", ct);
  // Discourage any intermediary from buffering the SSE stream.
  headers.set("cache-control", "no-cache, no-transform");
  headers.set("x-accel-buffering", "no");

  return new Response(upstream.body, { status: upstream.status, headers });
}

export const GET = proxy;
export const POST = proxy;
