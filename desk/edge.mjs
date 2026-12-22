// Isolated Cloudflare alarm. Only the verified public supplement can be read via HTTP.
import { DurableObject } from "cloudflare:workers";
import { runAlarm } from "./records.mjs";

const path = "/newsroom-live.json";
const origin = "https://the-punjab-index.cg1.workers.dev";
const clock = env => env.NEWS_CLOCK.getByName("punjab-index-v1");

export class NewsClock extends DurableObject {
  async ensure() {
    const due = await this.ctx.storage.getAlarm();
    if (!due || due < Date.now() - 60000 || !(await this.ctx.storage.get("reader-v3"))) {
      await this.ctx.storage.setAlarm(Date.now()+15000);
      await this.ctx.storage.put("reader-v3",true);
    }
  }
  async alarm() {
    await runAlarm(this.ctx.storage, () => this.env.ASSETS.fetch(origin + "/newsroom-feed.js"));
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
