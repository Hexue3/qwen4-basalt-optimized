const fs = require("fs"), zlib = require("zlib"), path = require("path");
const root = "C:\\Users\\hhh\\.dsh\\sessions\\--C-Users-hhh-Documents-deepseek-harness-default-workspace--";
const ids = process.argv.slice(2);
for (const id of ids) {
  const p = path.join(root, id, "session.v4.jsonl.zstd");
  if (!fs.existsSync(p)) { console.log("missing", id); continue; }
  const txt = zlib.zstdDecompressSync(fs.readFileSync(p)).toString("utf8");
  const events = txt.split("\n").filter(Boolean).map(l => { try { return JSON.parse(l); } catch (e) { return null; } }).filter(Boolean);
  let title = "", model = "", users = [], firstT = null, lastT = null;
  const stepStart = new Map(); const rows = [];
  let compactions = 0;
  for (const o of events) {
    const tm = o.time ? new Date(o.time) : null;
    if (tm) { if (!firstT) firstT = tm; lastT = tm; }
    if (o.type === "session/title") title = o.data.title;
    if (o.type === "user/message") { const c=o.data.content; let t = typeof c === "string" ? c : (Array.isArray(c) ? c.filter(b => b.type === "text").map(b => b.text).join(" ") : ""); if (t && !t.startsWith("<system-reminder>") && !t.startsWith("（过程纪律") && !t.startsWith("[model changed") && !t.startsWith("The approval policy")) users.push(t.slice(0,120).replace(/\n/g," ")); }
    if (o.type === "step/start") stepStart.set(o.data.turn + ":" + o.data.step, o.time);
    if (o.type === "assistant/message") { const d=o.data; const u=d.usage || {}; const st=stepStart.get(d.turn + ":" + d.step);
      if (d.message && d.message.source && d.message.source.model) model = d.message.source.model;
      rows.push({ i: rows.length + 1, t: new Date(o.time).toISOString().slice(11,19), ctx: (u.inputTokens||0)+(u.cacheReadTokens||0), out: u.outputTokens||0, ms: st ? (o.time - st) : null }); }
    if (o.type === "compaction/start") compactions++;
  }
  console.log("\n===== " + id.slice(8,16) + " | " + title + " | model=" + model + " | " + (firstT?firstT.toISOString():"?") + " → " + (lastT?lastT.toISOString():"?") + " | steps=" + rows.length + " compactions=" + compactions);
  console.log("users:", JSON.stringify(users.slice(0,6)));
  let totOut=0, totMs=0;
  for (const r of rows) { totOut+=r.out; if(r.ms) totMs+=r.ms; const tps = r.ms ? (r.out/(r.ms/1000)).toFixed(1) : "-"; console.log(String(r.i).padStart(3)+" "+r.t+" ctx="+String(r.ctx).padStart(7)+" out="+String(r.out).padStart(6)+" ms="+String(r.ms).padStart(7)+" tps="+String(tps).padStart(6)); }
  console.log("TOTAL out="+totOut+" ms="+totMs+" avgTps="+(totMs?(totOut/(totMs/1000)).toFixed(1):"-"));
}
