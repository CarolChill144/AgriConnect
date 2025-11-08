// workers/payments_worker.js

// -------------------------------------------------------------
// Imports (Arc / EVM)
// -------------------------------------------------------------
import { JsonRpcProvider, Wallet, parseUnits } from "ethers";

// -------------------------------------------------------------
// Boilerplate helpers
// -------------------------------------------------------------
var __defProp = Object.defineProperty;
var __name = (target, value) => __defProp(target, "name", { value, configurable: true });

// -------------------------------------------------------------
// Helpers
// -------------------------------------------------------------
function getRoutes(env) {
  try {
    return JSON.parse(env.ROUTES_JSON);
  } catch {
    return { routes: {} };
  }
}
__name(getRoutes, "getRoutes");

function json(data, status = 200, extraHeaders = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json", ...extraHeaders },
  });
}
__name(json, "json");

function requireFields(obj, fields) {
  const missing = fields.filter(
    (k) => obj[k] === void 0 || obj[k] === null || obj[k] === ""
  );
  if (missing.length) throw new Error(`Missing field(s): ${missing.join(", ")}`);
}
__name(requireFields, "requireFields");

function asNumber(x) {
  const n = typeof x === "string" ? Number(x) : x;
  if (!Number.isFinite(n)) throw new Error("Amount must be a number");
  return n;
}
__name(asNumber, "asNumber");

function boolFromEnv(v, fallback = false) {
  if (typeof v !== "string") return fallback;
  const s = v.trim().toLowerCase();
  return s === "1" || s === "true" || s === "yes";
}
__name(boolFromEnv, "boolFromEnv");

function corsHeaders(env) {
  const origin = env.CORS_ORIGIN || "*";
  return {
    "Access-Control-Allow-Origin": origin,
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, Authorization, x-agri-secret",
    "Access-Control-Max-Age": "86400",
    Vary: "Origin",
  };
}
__name(corsHeaders, "corsHeaders");

/* -----------------------------------------------------------
   Auth helpers
   - Accept header `x-agri-secret` OR `?auth=` OR body.verification_token
   - Trim + constant-ish time compare
----------------------------------------------------------- */
function readAuth(request) {
  const h = (request.headers.get("x-agri-secret") || "").trim();
  const url = new URL(request.url);
  const q = (url.searchParams.get("auth") || "").trim();
  return h || q;
}
__name(readAuth, "readAuth");

function equalSafe(a, b) {
  if (typeof a !== "string" || typeof b !== "string") return false;
  const aT = a.trim();
  const bT = b.trim();
  if (aT.length !== bT.length) return false;
  let out = 0;
  for (let i = 0; i < aT.length; i++) out |= aT.charCodeAt(i) ^ bT.charCodeAt(i);
  return out === 0;
}
__name(equalSafe, "equalSafe");

// Unified verifier secret reader (supports old/new names)
function getVerificationSecret(env) {
  const candidates = [
    env.VERIFICATION_SECRET, // canonical going forward
    env.WEBHOOK_SECRET,      // legacy
    env.VERIFIER_TOKEN,      // legacy var name
    env.WORKER_WEBHOOK,      // alias
    env.CF_WEBHOOK_SECRET,   // alias
  ];
  for (const v of candidates) {
    if (typeof v === "string" && v.trim()) return v.trim();
  }
  return "";
}
__name(getVerificationSecret, "getVerificationSecret");

// -------------------------------------------------------------
// NEW: R2 logging + status helpers (no-ops if bucket missing)
// -------------------------------------------------------------
function nowISO() {
  return new Date().toISOString();
}
__name(nowISO, "nowISO");

async function r2PutJSON(env, key, obj) {
  try {
    if (!env.PRIVATE_BUCKET || !env.PRIVATE_BUCKET.put) return false; // no-op if not bound
    const body = JSON.stringify(obj, null, 2);
    await env.PRIVATE_BUCKET.put(key, body, {
      httpMetadata: { contentType: "application/json" },
    });
    return true;
  } catch (e) {
    console.log("[R2 put failed]", key, String(e?.message || e));
    return false;
  }
}
__name(r2PutJSON, "r2PutJSON");

async function logEvent(env, kind, details) {
  const ts = nowISO();
  const day = ts.slice(0, 10); // YYYY-MM-DD
  const id = crypto.randomUUID();
  const key = `logs/${day}/${ts}_${kind}_${id}.json`;
  const payload = {
    ts,
    kind,
    mock_mode: boolFromEnv(env.MOCK_MODE, true),
    circle_env: env.CIRCLE_ENV || "sandbox",
    details,
  };
  await r2PutJSON(env, key, payload);
  return key;
}
__name(logEvent, "logEvent");

async function statusSnapshot(env) {
  let arc = { ok: false };
  try {
    const p = new JsonRpcProvider(env.ARC_RPC_URL, { name: "arc-testnet", chainId: Number(env.ARC_CHAIN_ID || 5042002) });
    const [net, height] = await Promise.all([p.getNetwork(), p.getBlockNumber()]);
    arc = {
      ok: Number(net.chainId) === Number(env.ARC_CHAIN_ID || 5042002),
      chainId: Number(net.chainId),
      block: height,
      rpc: env.ARC_RPC_URL,
    };
  } catch (e) {
    arc = { ok: false, error: String(e?.message || e) };
  }

  return {
    service: "AgriConnect Worker",
    time: nowISO(),
    mock_mode: boolFromEnv(env.MOCK_MODE, true),
    hasAIML: !!(env.AIMLAPI_BASE && env.AIMLAPI_KEY),
    hasEleven: !!env.ELEVEN_API_KEY,
    arc,
  };
}
__name(statusSnapshot, "statusSnapshot");

function statusHTML(s) {
  const badge = (ok) => `<span style="padding:.15rem .4rem;border-radius:.4rem;background:${ok ? '#c7f5d9' : '#ffd7d7'};color:${ok ? '#0b6b2b' : '#7a1111'}">${ok ? "OK" : "ISSUE"}</span>`;
  return `<!doctype html>
<html><head><meta charset="utf-8"><title>AgriConnect Status</title>
<style>
 body{font-family:system-ui,Segoe UI,Roboto,Helvetica,Arial,sans-serif;margin:24px}
 code{background:#f5f5f5;padding:.1rem .3rem;border-radius:.25rem}
 .k{color:#555}
</style></head>
<body>
  <h2>AgriConnect Worker Status</h2>
  <p class="k">Updated: <code>${s.time}</code></p>
  <ul>
    <li>Mock mode: ${s.mock_mode ? badge(true) : badge(false)} <code>${String(s.mock_mode)}</code></li>
    <li>AIML API configured: ${badge(s.hasAIML)}</li>
    <li>ElevenLabs configured: ${badge(s.hasEleven)}</li>
    <li>Arc RPC: ${badge(!!s.arc && s.arc.ok)} ${s.arc && s.arc.rpc ? `<code>${s.arc.rpc}</code>` : ""} ${s.arc && s.arc.block ? `(block ${s.arc.block})` : ""}</li>
  </ul>
  <p><a href="/admin/status.json">View JSON</a></p>
</body></html>`;
}
__name(statusHTML, "statusHTML");

// -------------------------------------------------------------
// GLOBAL / MODE
// -------------------------------------------------------------
let MOCK_MODE = true; // default; can be overridden by env at runtime

// -------------------------------------------------------------
// ARC provider / signer
// -------------------------------------------------------------
function arcProvider(env) {
  if (!env.ARC_RPC_URL) throw new Error("Missing ARC_RPC_URL");
  return new JsonRpcProvider(env.ARC_RPC_URL, {
    name: "arc-testnet",
    chainId: Number(env.ARC_CHAIN_ID || 5042002),
  });
}
__name(arcProvider, "arcProvider");

function arcSigner(env) {
  const pk = env.ARC_PRIVATE_KEY;
  if (!pk) throw new Error("Missing ARC_PRIVATE_KEY");
  return new Wallet(pk, arcProvider(env));
}
__name(arcSigner, "arcSigner");

// -------------------------------------------------------------
// ARC native send (USDC-as-gas); amountUsdc is a Number or string
// -------------------------------------------------------------
async function sendUsdcOnArc(env, toAddress, amountUsdc) {
  try {
    if (MOCK_MODE) {
      console.log("[MOCK][Arc] Simulating native USDC send", { toAddress, amountUsdc });
      return { ok: true, tx: "mock-arc-tx-hash", mode: "mock" };
    }

    if (!toAddress) return { ok: false, reason: "missing toAddress" };

    const signer = arcSigner(env);
    const decimals = Number(env.ARC_DECIMALS || 18); // native currency units on Arc
    const value = parseUnits(String(amountUsdc), decimals);

    const tx = await signer.sendTransaction({ to: toAddress, value });
    const receipt = await tx.wait();

    return {
      ok: receipt.status === 1 || receipt.status === undefined,
      tx: receipt.hash,
      blockNumber: receipt.blockNumber,
      mode: "real",
      explorer: env.ARC_EXPLORER ? `${env.ARC_EXPLORER}/tx/${receipt.hash}` : undefined,
    };
  } catch (err) {
    console.log("[Arc] send error:", err);
    await logEvent(env, "arc_send_error", { to: toAddress, amountUsdc, error: String(err?.message || err) });
    return { ok: false, reason: String(err?.message || err) };
  }
}
__name(sendUsdcOnArc, "sendUsdcOnArc");

// -------------------------------------------------------------
// x402 micro-payments
// -------------------------------------------------------------
async function handleX402Payment(request, env, routeCfg) {
  try {
    const body = await request.json();
    requireFields(body, ["content_id", "payer_id", "amount_usdc"]);
    const amount = asNumber(body.amount_usdc);

    const min = Number(routeCfg?.price ?? 0);
    if (min && amount < min) {
      return json(
        { error: `Minimum amount is ${min} ${routeCfg?.currency || "USDC"}` },
        400,
      );
    }

    const micropayment_tx = {
      tx_id: `x402_${crypto.randomUUID()}`,
      content_id: body.content_id,
      payer_id: body.payer_id,
      amount_usdc: amount,
      protocol: "x402",
      route: "/api/payments/content",
      network: routeCfg?.network,
      pay_to: routeCfg?.pay_to,
      currency: routeCfg?.currency,
      timestamp: new Date().toISOString(),
      status: "paid",
      mock: MOCK_MODE,
    };

    console.log("[x402:pay]", micropayment_tx);
    await logEvent(env, "x402_pay_ok", micropayment_tx);

    return json(
      {
        ok: true,
        html:
          routeCfg?.html ||
          `<h3>${body.content_id} unlocked</h3><p>Payment: ${amount} USDC</p>`,
        tx: micropayment_tx,
      },
      200,
      corsHeaders(env),
    );
  } catch (e) {
    await logEvent(env, "x402_pay_error", { error: String(e?.message || e) });
    return json({ error: String(e.message || e) }, 400, corsHeaders(env));
  }
}
__name(handleX402Payment, "handleX402Payment");

// -------------------------------------------------------------
// Private doc + upload + verification-queue
// -------------------------------------------------------------
async function handlePrivateDoc(request, env) {
  const url = new URL(request.url);
  const key = url.searchParams.get("key");
  const provided = readAuth(request);
  const expected = getVerificationSecret(env);

  if (!equalSafe(provided, expected)) {
    await logEvent(env, "private_doc_unauthorized", { provided_len: (provided || "").length });
    return new Response("Unauthorized", { status: 401, headers: corsHeaders(env) });
  }

  if (!key) {
    return new Response("Missing ?key=", { status: 400, headers: corsHeaders(env) });
  }

  const body = `AgriConnect mock file\nRequested key: ${key}\n`;
  return new Response(body, {
    status: 200,
    headers: { "Content-Type": "text/plain", ...corsHeaders(env) },
  });
}

async function handlePrivateUpload(request, env) {
  const provided = readAuth(request);
  const expected = getVerificationSecret(env);
  if (!equalSafe(provided, expected)) {
    await logEvent(env, "private_upload_unauthorized", { provided_len: (provided || "").length });
    return new Response("Unauthorized upload", { status: 401, headers: corsHeaders(env) });
  }

  const data = await request.json().catch(() => null);
  if (!data || !data.key || !data.content) {
    return new Response("Bad payload", { status: 400, headers: corsHeaders(env) });
  }

  return new Response(JSON.stringify({ ok: true, key: data.key }), {
    status: 200,
    headers: { "Content-Type": "application/json", ...corsHeaders(env) },
  });
}

// Verification queue (now returns empty list; same shape)
async function handleVerificationQueue(request, env) {
  const provided = readAuth(request);
  const expected = getVerificationSecret(env);
  if (!equalSafe(provided, expected)) {
    await logEvent(env, "verification_queue_unauthorized", { provided_len: (provided || "").length });
    return new Response("Unauthorized", { status: 401, headers: corsHeaders(env) });
  }

  const rows = []; // intentionally empty – no sample people included
  return new Response(JSON.stringify({ rows }), {
    status: 200,
    headers: { "Content-Type": "application/json", ...corsHeaders(env) },
  });
}

// -------------------------------------------------------------
// Translation proxy -> AIML API via Chat Completions
// -------------------------------------------------------------
async function handleTranslate(request, env) {
  if (!env.AIMLAPI_BASE || !env.AIMLAPI_KEY) {
    return json({ error: "AIML API not configured" }, 500, corsHeaders(env));
  }

  let body = {};
  try {
    body = await request.json();
  } catch {
    return json({ error: "Invalid JSON" }, 400, corsHeaders(env));
  }

  const text        = (body.text ?? "").toString();
  const source_lang = (body.source_lang ?? "English").toString();
  const target_lang = (body.target_lang ?? "Bemba").toString();
  const model       = (body.model ?? env.AIMLAPI_MODEL ?? "gpt-4o-mini").toString();
  if (!text) return json({ error: "Missing text" }, 400, corsHeaders(env));

  const base = env.AIMLAPI_BASE.replace(/\/+$/, "");
  const endpoint = /\/v1$/.test(base) ? `${base}/chat/completions` : `${base}/v1/chat/completions`;

  const upstream = await fetch(endpoint, {
    method: "POST",
    headers: {
      "Authorization": `Bearer ${env.AIMLAPI_KEY}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      model,
      temperature: 0.3,
      messages: [
        {
          role: "system",
          content: `You are a translator. Translate the user's message from ${source_lang} to ${target_lang}. 
Return ONLY the translated text with no extra words.`,
        },
        { role: "user", content: text },
      ],
    }),
  });

  if (!upstream.ok) {
    const err = await upstream.text().catch(() => "");
    await logEvent(env, "translate_error", { target_lang, source_lang, error: err });
    return json({ error: "AIML upstream error", details: err }, upstream.status, corsHeaders(env));
  }

  const data = await upstream.json().catch(() => ({}));
  const translation =
    data?.choices?.[0]?.message?.content?.trim?.() ??
    data?.message?.content?.trim?.() ??
    null;

  const out = { translation: translation ?? text };
  await logEvent(env, "translate_ok", { source_lang, target_lang, len_in: text.length, len_out: (out.translation || "").length });
  return json(out, 200, corsHeaders(env));
}
__name(handleTranslate, "handleTranslate");

// -------------------------------------------------------------
// ElevenLabs TTS proxy
// -------------------------------------------------------------
async function handleTTS(request, env) {
  if (!env.ELEVEN_API_KEY) return json({ error: "ELEVEN_API_KEY missing" }, 500, corsHeaders(env));

  let body = {};
  try { body = await request.json(); } catch {}
  const text = (body.text ?? "").toString();
  const voice_id = (body.voice_id ?? env.ELEVEN_VOICE_ID ?? "21m00Tcm4TlvDq8ikWAM").toString();
  const model_id = (body.model_id ?? "eleven_multilingual_v2").toString();
  if (!text) return json({ error: "Missing text" }, 400, corsHeaders(env));

  const url = `https://api.elevenlabs.io/v1/text-to-speech/${voice_id}?optimize_streaming_latency=0&output_format=mp3_44100_128`;
  const r = await fetch(url, {
    method: "POST",
    headers: {
      "xi-api-key": env.ELEVEN_API_KEY,
      "accept": "audio/mpeg",
      "content-type": "application/json",
    },
    body: JSON.stringify({ text, model_id }),
  });

  if (!r.ok) {
    const err = await r.text().catch(() => "");
    await logEvent(env, "tts_error", { voice_id, model_id, error: err });
    return json({ error: "elevenlabs error", details: err }, r.status, corsHeaders(env));
  }

  await logEvent(env, "tts_ok", { voice_id, model_id, len: text.length });
  return new Response(r.body, {
    status: 200,
    headers: { "Content-Type": "audio/mpeg", ...corsHeaders(env) },
  });
}
__name(handleTTS, "handleTTS");

// -------------------------------------------------------------
// Escrow handlers
// -------------------------------------------------------------
async function handleEscrowInitiation(request, env, routeCfg) {
  try {
    const body = await request.json();
    requireFields(body, ["investor_id", "farmer_id", "amount_usdc"]);

    const amount = asNumber(body.amount_usdc);
    const min = Number(routeCfg?.price ?? 0);
    if (min && amount < min) {
      return json(
        { error: `Minimum amount is ${min} ${routeCfg?.currency || "USDC"}` },
        400,
        corsHeaders(env),
      );
    }

    const escrow_id = `escrow_${crypto.randomUUID()}`;

    const tx = {
      escrow_id,
      investor_id: body.investor_id,
      farmer_id: body.farmer_id,
      amount_usdc: amount,
      milestone: body.milestone ?? "unspecified",
      status: "locked",
      price_cfg: {
        network: routeCfg?.network,
        pay_to: routeCfg?.pay_to,
        currency: routeCfg?.currency,
        min_price: routeCfg?.price,
      },
      created_at: new Date().toISOString(),
      mock: MOCK_MODE,
    };

    console.log("[Escrow:initiate]", tx);
    await logEvent(env, "escrow_init_ok", tx);
    return json(tx, 200, corsHeaders(env));
  } catch (e) {
    await logEvent(env, "escrow_init_error", { error: String(e?.message || e) });
    return json({ error: String(e.message || e) }, 400, corsHeaders(env));
  }
}
__name(handleEscrowInitiation, "handleEscrowInitiation");

async function handleEscrowRelease(request, env, routeCfg) {
  try {
    const body = await request.json();
    requireFields(body, ["escrow_id", "verified_by", "verification_token"]);

    // Accept body token OR header/query via readAuth, and compare against any configured secret name.
    const provided = (body?.verification_token || readAuth(request) || "").trim();
    const expected = getVerificationSecret(env);
    if (!equalSafe(provided, expected)) {
      console.log("[Escrow:release] invalid verifier token");
      await logEvent(env, "escrow_release_unauthorized", { escrow_id: body.escrow_id, verified_by: body.verified_by, provided_len: provided.length });
      return json({ error: "unauthorized" }, 401, corsHeaders(env));
    }

    const payTo = body.pay_to || routeCfg?.pay_to || body.farmer_wallet || null;
    const amount = body.amount_usdc ? asNumber(body.amount_usdc) : 0;

    let arcResult = null;
    if (payTo && amount > 0) {
      arcResult = await sendUsdcOnArc(env, payTo, amount);
    }

    const tx = {
      escrow_id: body.escrow_id,
      verified_by: body.verified_by,
      status: arcResult?.ok ? "released" : "released-but-not-sent",
      network: routeCfg?.network || "arc-testnet",
      pay_to: payTo,
      released_at: new Date().toISOString(),
      arc_result: arcResult,
      mock: MOCK_MODE,
    };

    console.log("[Escrow:release]", tx);
    await logEvent(env, "escrow_release_ok", tx);
    return json(tx, 200, corsHeaders(env));
  } catch (e) {
    await logEvent(env, "escrow_release_error", { error: String(e?.message || e) });
    return json({ error: String(e.message || e) }, 400, corsHeaders(env));
  }
}
__name(handleEscrowRelease, "handleEscrowRelease");

// -------------------------------------------------------------
// MAIN WORKER
// -------------------------------------------------------------
var payments_worker_default = {
  async fetch(request, env, ctx) {
    // Set MOCK_MODE from env on each request (hot-reload friendly)
    MOCK_MODE = boolFromEnv(env.MOCK_MODE, true);

    const url = new URL(request.url);
    const routes = getRoutes(env).routes || {};
    const method = request.method.toUpperCase();

    // CORS preflight
    if (method === "OPTIONS") {
      return new Response(null, { status: 204, headers: corsHeaders(env) });
    }

    // Simple root message (handy for quick checks)
    if (url.pathname === "/" && method === "GET") {
      return new Response(
        "AgriConnect Payments Worker is live. Try /health or /arc/health.",
        { status: 200, headers: { "Content-Type": "text/plain", ...corsHeaders(env) } }
      );
    }

    // ----------------------------
    // Arc test routes
    // ----------------------------
    if (url.pathname === "/arc/health" && method === "GET") {
      try {
        const p = arcProvider(env);
        const [net, height] = await Promise.all([p.getNetwork(), p.getBlockNumber()]);
        const arcConnected = Number(net.chainId) === Number(env.ARC_CHAIN_ID || 5042002);
        return json(
          {
            chainId: Number(net.chainId),
            block: height,
            rpc: env.ARC_RPC_URL,
            arc_connected: arcConnected,
            mock_mode: MOCK_MODE,
          },
          200,
          corsHeaders(env),
        );
      } catch (e) {
        await logEvent(env, "arc_health_error", { error: String(e?.message || e) });
        return json({ error: String(e.message || e) }, 500, corsHeaders(env));
      }
    }

    if (url.pathname === "/arc/send" && method === "POST") {
      try {
        const body = await request.json();
        requireFields(body, ["to", "amount_usdc"]);
        const res = await sendUsdcOnArc(env, body.to, asNumber(body.amount_usdc));
        return json(res, res.ok ? 200 : 400, corsHeaders(env));
      } catch (e) {
        await logEvent(env, "arc_send_bad_request", { error: String(e?.message || e) });
        return json({ error: String(e.message || e) }, 400, corsHeaders(env));
      }
    }

    // ---------------------------------------------------------
    // Examples
    // ---------------------------------------------------------
    if (url.pathname === "/api/translate/example" && method === "GET") {
      const translateUrl = new URL("/api/translate", url.origin).toString();
      return json(
        {
          example_body: {
            text: "How are you today?",
            source_lang: "English",
            target_lang: "Bemba",
            model: env.AIMLAPI_MODEL ?? "gpt-4o-mini"
          },
          curl: [
            "curl -X POST",
            `"${translateUrl}"`,
            '-H "Content-Type: application/json"',
            `-d '{"text":"How are you today?","source_lang":"English","target_lang":"Bemba"}'`
          ].join(" ")
        },
        200,
        corsHeaders(env),
      );
    }

    if (url.pathname === "/api/voice/tts/example" && method === "GET") {
      const ttsUrl = new URL("/api/voice/tts", url.origin).toString();
      return json(
        {
          example_body: {
            text: "Mwapoleni! Welcome to AgriConnect.",
            voice_id: env.ELEVEN_VOICE_ID ?? "21m00Tcm4TlvDq8ikWAM",
            model_id: "eleven_multilingual_v2"
          },
          curl: [
            "curl -X POST",
            `"${ttsUrl}"`,
            '-H "Content-Type: application/json"',
            `-d '{"text":"Mwapoleni! Welcome to AgriConnect."}'`
          ].join(" ")
        },
        200,
        corsHeaders(env),
      );
    }

    // New routes
    if (url.pathname === "/api/translate" && method === "POST") {
      return handleTranslate(request, env);
    }

    if (url.pathname === "/api/voice/tts" && method === "POST") {
      return handleTTS(request, env);
    }

    if (url.pathname === "/private-doc") {
      return handlePrivateDoc(request, env);
    }

    if (url.pathname === "/private-upload" && method === "POST") {
      return handlePrivateUpload(request, env);
    }

    if (url.pathname === "/verification-queue") {
      return handleVerificationQueue(request, env);
    }

    // Admin status
    if (url.pathname === "/admin/status" && method === "GET") {
      const s = await statusSnapshot(env);
      return new Response(statusHTML(s), { status: 200, headers: { "Content-Type": "text/html", ...corsHeaders(env) } });
    }
    if (url.pathname === "/admin/status.json" && method === "GET") {
      const s = await statusSnapshot(env);
      return json(s, 200, corsHeaders(env));
    }

    // JSON gateway
    if (method === "POST" && url.pathname === "/") {
      try {
        const body = await request.json();
        const action = body.action;

        if (action === "x402_pay") {
          const adaptedReq = new Request("https://dummy/x402/pay", {
            method: "POST",
            headers: { "content-type": "application/json" },
            body: JSON.stringify({
              content_id: body.content_id,
              payer_id: body.user || "demo-user",
              amount_usdc: body.amount || 1,
            }),
          });
          return handleX402Payment(adaptedReq, env, routes["/api/payments/content"]);
        }

        if (action === "escrow_init") {
          const adaptedReq = new Request("https://dummy/escrow/initiate", {
            method: "POST",
            headers: { "content-type": "application/json" },
            body: JSON.stringify(body),
          });
          return handleEscrowInitiation(adaptedReq, env, routes["/api/payments/escrow"]);
        }

        return json({ error: "unknown action" }, 400, corsHeaders(env));
      } catch (err) {
        return json({ error: String(err) }, 400, corsHeaders(env));
      }
    }

    // Health
    if (url.pathname === "/health") {
      return json(
        {
          status: "ok",
          service: "AgriConnect Worker",
          mock_mode: MOCK_MODE,
          time: new Date().toISOString(),
          hasAIML: !!(env.AIMLAPI_BASE && env.AIMLAPI_KEY),
          routes: [
            "GET  /",
            "GET  /health",
            "GET  /arc/health",
            "POST /arc/send",
            "GET  /api/translate/example",
            "POST /api/translate",
            "GET  /api/voice/tts/example",
            "POST /api/voice/tts",
            "GET  /private-doc?auth=&key=",
            "POST /private-upload",
            "GET  /verification-queue?auth=",
            "POST /escrow/initiate",
            "POST /escrow/release",
            "POST /x402/pay",
            "POST / (action=x402_pay|escrow_init)",
            "GET  /admin/status",
            "GET  /admin/status.json",
          ],
        },
        200,
        corsHeaders(env),
      );
    }

    // Explicit routes
    if (url.pathname === "/escrow/initiate" && method === "POST") {
      return handleEscrowInitiation(request, env, routes["/api/payments/escrow"]);
    }

    if (url.pathname === "/escrow/release" && method === "POST") {
      return handleEscrowRelease(request, env, routes["/api/payments/verify"]);
    }

    if (url.pathname === "/x402/pay" && method === "POST") {
      return handleX402Payment(request, env, routes["/api/payments/content"]);
    }

    return new Response("Route not found", { status: 404, headers: corsHeaders(env) });
  },
};

// final export (only ONE!)
export { payments_worker_default as default };
