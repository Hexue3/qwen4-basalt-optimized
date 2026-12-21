const fs = require("fs"), zlib = require("zlib"), path = require("path");
const root = "C:\\Users\\hhh\\.dsh\\sessions\\--C-Users-hhh-Documents-deepseek-harness-default-workspace--";
const ids = ["session-f3b6e15a-ddb7-46e9-baec-d503a685f2b1", "session-4b10b1cb-66fe-44e3-a0c3-6ef16fcfaa64", "session-779ba829-2364-4d26-95a3-486d54bd5088"];
for (const id of ids) {
  const p = path.join(root, id, "session.v4.jsonl.zstd");
  const txt = zlib.zstdDecompressSync(fs.readFileSync(p)).toString("utf8");
  const lines = txt.split("\n").filter(Boolean);
  const events = lines.map(l => { try { return JSON.parse(l); } catch (e) { return null; } }).filter(Boolean);
  // collect step timing
  const stepStart = new Map(); // key turn.step -> time
  const rows = [];
  let compactions = 0, prunes = 0;
  for (const o of events) {
    if (o.type === "step/start") stepStart.set(o.data.turn + ":" + o.data.step, o.time);
    if (o.type === "assistant/message") {
      const d = o.data; const u = d.usage || {};
      const st = stepStart.get(d.turn + ":" + d.step);
      rows.push({ i: rows.length + 1, turn: d.turn, step: d.step, t: o.time, ctx: (u.inputTokens || 0) + (u.cacheReadTokens || 0), inNew: u.inputTokens || 0, cache: u.cacheReadTokens || 0, out: u.outputTokens || 0, ms: st ? (o.time - st) : null });
    }
    if (o.type === "compaction/start") compactions++;
    if (o.type === "compaction/summary") prunes++;
  }
  console.log("\n===== " + id.slice(8, 16) + "  steps=" + rows.length + " compactions=" + compactions + " summaries=" + prunes);
  console.log("  #  turn.step    ctx      out     ms    tps   ctx/out");
  let prevT = null;
  for (const r of rows) {
    const tps = r.ms ? (r.out / (r.ms / 1000)).toFixed(1) : "-";
    console.log(String(r.i).padStart(3) + "  " + r.turn + "." + r.step + "  " + String(r.ctx).padStart(7) + "  " + String(r.out).padStart(7) + "  " + String(r.ms).padStart(7) + "  " + String(tps).padStart(6) + "  " + (r.out ? (r.ctx / r.out).toFixed(1) : ""));
  }
  // bucket by context
  const buckets = [[0, 16000], [16000, 32000], [32000, 64000], [64000, 96000], [96000, 128000], [128000, 262144]];
  for (const [a, b] of buckets) {
    const rs = rows.filter(r => r.ctx >= a && r.ctx < b && r.ms && r.out);
    if (!rs.length) continue;
    const sumOut = rs.reduce((s, r) => s + r.out, 0), sumMs = rs.reduce((s, r) => s + r.ms, 0);
    console.log("  bucket ctx " + a + "-" + b + ": n=" + rs.length + " outTok=" + sumOut + " wallSec=" + (sumMs / 1000).toFixed(0) + " avgTps=" + (sumOut / (sumMs / 1000)).toFixed(1));
  }
}
