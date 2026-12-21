const fs = require("fs"), zlib = require("zlib"), path = require("path");
const root = "C:\\Users\\hhh\\.dsh\\sessions\\--C-Users-hhh-Documents-deepseek-harness-default-workspace--";
const id = "session-4b10b1cb-66fe-44e3-a0c3-6ef16fcfaa64";
const txt = zlib.zstdDecompressSync(fs.readFileSync(path.join(root, id, "session.v4.jsonl.zstd"))).toString("utf8");
const events = txt.split("\n").filter(Boolean).map(l => { try { return JSON.parse(l); } catch (e) { return null; } }).filter(Boolean);
let ai = 0;
for (const o of events) {
  if (o.type !== "assistant/message") continue;
  ai++;
  const m = o.data.message;
  if (ai === 2 || ai === 3) {
    console.log("\n=== ASST#" + ai + " message keys=" + Object.keys(m).join(","));
    console.log("stopReason=", m.stopReason, "finish=", m.finishReason, "data keys=", Object.keys(o.data).join(","));
    const rs = m.content.filter(b => b.type === "reasoning").map(b => b.text).join("\n");
    console.log("reasoning len=" + rs.length);
    // line repetition stats
    const lines = rs.split("\n").map(s => s.trim()).filter(s => s.length > 8);
    const counts = new Map(); for (const l of lines) counts.set(l, (counts.get(l) || 0) + 1);
    const top = [...counts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 6);
    console.log("lines=" + lines.length + " unique=" + counts.size + " top repeats:");
    for (const [l, c] of top) console.log("   x" + c + " :: " + l.slice(0, 130));
    console.log("--- first 500 chars ---\n" + rs.slice(0, 500));
    console.log("--- last 700 chars ---\n" + rs.slice(-700));
    const tc = m.content.filter(b => b.type === "tool-call");
    for (const t of tc) console.log("tool-call:", JSON.stringify(t).slice(0, 300));
    const tx = m.content.filter(b => b.type === "text").map(b => b.text).join("\n");
    console.log("text:", tx.slice(0, 300));
  }
}
