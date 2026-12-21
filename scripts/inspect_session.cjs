const fs = require('fs'), zlib = require('zlib');
const p = process.argv[2];
const txt = zlib.zstdDecompressSync(fs.readFileSync(p)).toString('utf8');
const ev = txt.split('\n').filter(Boolean).map(l => { try { return JSON.parse(l); } catch (e) { return null; } }).filter(Boolean);
const types = {};
for (const o of ev) types[o.type] = (types[o.type] || 0) + 1;
console.log('events', ev.length, JSON.stringify(types));
console.log('--- last 12 events ---');
for (const o of ev.slice(-12)) console.log(o.type, o.seq, o.time || '', JSON.stringify(o.data || o).slice(0, 300));
console.log('--- strata/8111 hits ---');
let n = 0;
for (const o of ev) { const s = JSON.stringify(o); if (s.includes('strata') || s.includes('8111')) { n++; if (n <= 6) console.log('HIT', o.type, o.seq, s.slice(0, 500)); } }
console.log('total hits', n);
console.log('--- error/retry hits (last 12) ---');
let m = [];
for (const o of ev) { const s = JSON.stringify(o); if (/error|retry|retrying|failed|failure|timed out|timeout/i.test(s)) m.push(o); }
for (const o of m.slice(-12)) console.log(o.type, o.seq, JSON.stringify(o.data || o).slice(0, 600));
console.log('total err/retry hits', m.length);
