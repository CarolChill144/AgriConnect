// webhook_listener.js — Cloudflare Worker for AgriConnect verification events
// -----------------------------------------------------------------------------
// Purpose:
//  - Listens for incoming webhook events from Arc AI agent or 3rd-party verifiers
//  - Verifies authenticity via signature / token
//  - Triggers escrow release by calling /escrow/release endpoint in payments_worker.js
// -----------------------------------------------------------------------------

export default {
  async fetch(request, env, ctx) {
    if (request.method !== "POST") {
      return new Response("Method not allowed", { status: 405 });
    }

    try {
      const body = await request.json();

      // Verify authentication header or secret token
      const token = request.headers.get("x-verification-token");
      if (token !== env.VERIFICATION_SECRET) {
        return new Response(JSON.stringify({ error: "Unauthorized source" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        });
      }

      // Extract event type
      const { event_type, escrow_id, verified_by } = body;
      console.log(`[AgriConnect] Webhook received: ${event_type}`);

      if (event_type === "milestone_verified") {
        // Trigger escrow release in payments_worker.js
        const release_payload = {
          escrow_id,
          verified_by,
          verification_token: env.VERIFICATION_SECRET,
        };

        const release_url = `${env.PAYMENTS_WORKER_URL}/escrow/release`;

        const release_res = await fetch(release_url, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(release_payload),
        });

        const result = await release_res.json();

        console.log("[AgriConnect] Escrow release result:", result);

        return new Response(JSON.stringify({ ok: true, forwarded: result }), {
          headers: { "Content-Type": "application/json" },
        });
      }

      return new Response(JSON.stringify({ status: "ignored", reason: "event not supported" }), {
        headers: { "Content-Type": "application/json" },
      });
    } catch (err) {
      console.error("[WebhookListener] Error:", err);
      return new Response(JSON.stringify({ error: "Invalid payload or internal error" }), {
        status: 500,
        headers: { "Content-Type": "application/json" },
      });
    }
  },
};
