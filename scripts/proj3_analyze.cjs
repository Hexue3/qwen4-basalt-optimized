const fs = require("fs"), zlib = require("zlib"), path = require("path");
const root = "C:\\Users\\hhh\\.dsh\\sessions\\--C-Users-hhh-Documents-deepseek-harness-default-workspace--";
const ids = ["session-f3b6e15a-ddb7-46e9-baec-d503a685f2b1", "session-4b10b1cb-66fe-44e3-a0c3-6ef16fcfaa64", "session-779ba829-2364-4d26-95a3-486d54bd5088", "session-c7a43591-a618-48fc-b324-ee3a8146b63e"];
const outDir = "C:\\Users\\hhh\\Desktop\\本地部署\\qwen4-bench\\proj3-analysis";
fs.mkdirSync(outDir, { recursive: true });
for (const id of ids) {
  const p = path.join(root, id, "session.v4.jsonl.zstd");
  if (!fs.existsSync(p)) { console.log("missing", id); continue; }
  const txt = zlib.zstdDecompressSync(fs.readFileSync(p)).toString("utf8");
  const lines = txt.split("\n").filter(Boolean);
  let title = "", model = "", t0 = null, t1 = null;
  let nAsst = 0, nUser = 0, nTool = 0, nToolErr = 0;
  let sumIn = 0, sumOut = 0, sumCache = 0, sumThink = 0;
  const toolCounts = {};
  const steps = [];
  let turnStart = null, userText = "", turnNo = 0;
  const turns = [];
  let cur = null;
  let pendingToolCalls = 0;
  for (const l of lines) {
    let o; try { o = JSON.parse(l); } catch (e) { continue; }
    const tm = o.time || null;
    if (tm && (!t0 || tm < t0)) t0 = tm;
    if (tm && (!t1 || tm > t1)) t1 = tm;
    if (o.type === "session/title") title = o.data.title;
    if (o.type === "turn/start") { cur = { s: tm, e: null, asst: 0, tokIn: 0, tokOut: 0, tokCache: 0, tools: 0, user: "", msgs: [] }; }
    if (o.type === "turn/end") { if (cur) { cur.e = tm; turns.push(cur); cur = null; } }
    if (o.type === "user/message") {
      const c = o.data.content; let t = typeof c === "string" ? c : (Array.isArray(c) ? c.filter(b => b.type === "text").map(b => b.text).join(" ") : "");
      if (t && !t.startsWith("<system-reminder>") && !t.startsWith("（过程纪律") && !t.startsWith("[model changed") && !t.startsWith("The approval policy")) { nUser++; if (cur) cur.user = t.slice(0, 80).replace(/\n/g, " "); if (!userText) userText = t; }
    }
    if (o.type === "assistant/message") {
      nAsst++;
      const m = o.data.message; const u = o.data.usage || {};
      if (m && m.source && m.source.model) model = m.source.model;
      sumIn += u.inputTokens || 0; sumOut += u.outputTokens || 0; sumCache += u.cacheReadTokens || 0;
      let thinking = 0; if (Array.isArray(m.content)) for (const b of m.content) { if (b.type === "reasoning") thinking += (b.text || "").length; }
      sumThink += thinking;
      if (cur) { cur.asst++; cur.tokIn += u.inputTokens || 0; cur.tokOut += u.outputTokens || 0; cur.tokCache += u.cacheReadTokens || 0; }
    }
    if (o.type === "tool/call") {
      nTool++;
      const nm = o.data.name || "?";
      toolCounts[nm] = (toolCounts[nm] || 0) + 1;
      if (cur) { cur.tools++; cur.msgs.push(nm); }
    }
    if (o.type === "tool/result") {
      let err = false; const s = JSON.stringify(o.data);
      if (/error|失败|exit code|ExitCode|is_error|"isError":true/i.test(s)) err = true;
      if (o.data && o.data.isError) err = true;
      if (err) nToolErr++;
    }
  }
  const summary = { id, title, model, nAsst, nUser, nTool, nToolErr, toolCounts, first: t0 ? new Date(t0).toISOString() : null, last: t1 ? new Date(t1).toISOString() : null, durMin: t0 && t1 ? ((t1 - t0) / 60000).toFixed(1) : null, sumIn, sumOut, sumCache, turns: turns.map(t => ({ durS: t.s && t.e ? Math.round((t.e - t.s) / 1000) : null, asst: t.asst, tokIn: t.tokIn, tokOut: t.tokOut, tokCache: t.tokCache, tools: t.tools, user: t.user })) };
  fs.writeFileSync(path.join(outDir, id + ".json"), JSON.stringify(summary, null, 1));
  console.log("\n=== " + id + " | " + title + " | model=" + model);
  console.log("first=" + summary.first + " last=" + summary.last + " dur=" + summary.durMin + "min; asst=" + nAsst + " user=" + nUser + " tools=" + nTool + " toolErr~" + nToolErr);
  console.log("sum input=" + sumIn + " cacheRead=" + sumCache + " output=" + sumOut + " thinkingChars=" + sumThink);
  console.log("tools: " + JSON.stringify(toolCounts));
  console.log("turns:");
  for (const t of summary.turns) console.log("  " + JSON.stringify(t));
  fs.writeFileSync(path.join(outDir, id + ".txt"), txt);
}
