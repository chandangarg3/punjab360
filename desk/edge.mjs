// Isolated Cloudflare alarm. Only the verified public supplement can be read via HTTP.
import { DurableObject } from "cloudflare:workers";
import { scan, update } from "./records.mjs";

const path = "/newsroom-live.json";
const interval = 2 * 60 * 60 * 1000;
const origin = "https://the-punjab-index.cg1.workers.dev";
const clock = env => env.NEWS_CLOCK.getByName("punjab-index-v1");

export class NewsClock extends DurableObject {
  async ensure() {
    const due = await this.ctx.storage.getAlarm();
    if (!due || due < Date.now() - 300000) await this.ctx.storage.setAlarm(Date.now() + 15000);
  }
  async alarm() {
    const store = this.ctx.storage;
    const start = Date.now();
    // Reserve the next cycle before any network operation. Restarts need no visitors.
    // After provisioning, confirm a second alarm independently of the first read.
    await store.setAlarm(start + (last?.cycles ? interval : 120000));
    const last = await store.get("public");
    try {
      const raw = await this.env.ASSETS.fetch(origin + "/newsroom-feed.js");
      if (!raw.ok) throw Error("No baseline");
      const input = JSON.parse((await raw.text()).replace(/^window\.punjabNews\s*=\s*/, "").replace(/;\s*$/, ""));
      const result = await scan(start);
      const next = update(input, last, result, start);
      const retry = result.health.slice(0,3).every(s => !s.ok);
      if (retry) await store.setAlarm(start + 30 * 60000);
      await store.put("public", next);
      console.log("Punjab source check", JSON.stringify(result.health), "review leads", result.leads.length);
      // Short-lived private metadata only. No public route or dashboard exposes it.
      await store.put("private", result.leads.slice(0,50));
    } catch (error) {
      console.error("Check failed", error.name);
      await store.setAlarm(start + 30 * 60000);
    }
  }
  async read() {
    await this.ensure();
    return {...await this.ctx.storage.get("public"),next_check: new Date(await this.ctx.storage.getAlarm()).toISOString()};
  }
}

export default {
  async scheduled(event, env) { await clock(env).ensure(); },
  async fetch(request,env,ctx) {
    const url = new URL(request.url);
    if (url.pathname !== path) return env.ASSETS.fetch(request);
    if (!["GET","HEAD"].includes(request.method)) return new Response(null,{status:405});
    const key = new Request(origin+path);
    let response = await caches.default.match(key);
    if (!response) {
      const data = await clock(env).read();
      response = Response.json(data,{headers:{
        "Cache-Control":data.checked_at ? "public, max-age=60" : "no-store",
        "X-Robots-Tag":"noindex", "X-Content-Type-Options":"nosniff"
      }});
      if (data.checked_at) ctx.waitUntil(caches.default.put(key,response.clone()));
    }
    return request.method==="HEAD" ? new Response(null,response) : response;
  }
};
