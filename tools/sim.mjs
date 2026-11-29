// Headless playtest bot for Mosswing: runs the real game simulation (game.js +
// Matter) in Node, steers the flock with a simple look-ahead "decent player"
// policy, and records deaths by position.
//
//   node tools/sim.mjs <level 1-5> [runs=10] [--seed n] [--json]
//
// Output: completion rate, retries, saved, stars and a death heatmap per 500 px.
import { createRequire } from 'module';
const require = createRequire(import.meta.url);
globalThis.window = globalThis;
globalThis.Matter = require('../game/lib/matter.min.js');

const { LEVELS } = await import('../game/js/levels.js');
const { Game } = await import('../game/js/game.js');
const { yAt } = await import('../game/js/geom.js');
const M = globalThis.Matter;

const args = process.argv.slice(2);
const lvIdx = +args[0] - 1;
const runs = +(args[1] && !args[1].startsWith('--') ? args[1] : 10);
const asJson = args.includes('--json');
const DEBUG_DEATH = args.includes('--deaths');
const TRACE = args.includes('--trace') ? args[args.indexOf('--trace') + 1].split(',').map(Number) : null;
let seed = +(args[args.indexOf('--seed') + 1] || 1) || 1;
const rand = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
Math.random = rand; // deterministic per run seed

// ---------------------------------------------------------------- planner
// Static occupancy grid of the level (terrain only), 10 px cells, built once.
const CELL = 10, ROWS = 72;
function buildGrid(g) {
  const L = g.level, cols = Math.ceil(L.length / CELL) + 2;
  const occ = new Uint8Array(cols * ROWS);
  for (let c = 0; c < cols; c++) {
    const x = c * CELL + CELL / 2;
    for (let r = 0; r < ROWS; r++) {
      const y = r * CELL + CELL / 2;
      if (M.Query.point(g.staticBodies, { x, y }).length) occ[c * ROWS + r] = 1;
    }
  }
  // distance (in cells) to the nearest blocked cell, chessboard metric, capped at 8
  const dist = new Uint8Array(cols * ROWS).fill(8);
  for (let c = 0; c < cols; c++) for (let r = 0; r < ROWS; r++) {
    if (occ[c * ROWS + r]) { dist[c * ROWS + r] = 0; continue; }
    let d = 8;
    for (let k = 1; k < 8 && d === 8; k++) {
      for (let dc = -k; dc <= k && d === 8; dc++) for (const dr of [-k, k]) {
        const cc = c + dc, rr = r + dr;
        if (rr < 0 || rr >= ROWS || (cc >= 0 && cc < cols && occ[cc * ROWS + rr])) d = k;
      }
      for (let dr = -k + 1; dr <= k - 1 && d === 8; dr++) for (const dc of [-k, k]) {
        const cc = c + dc, rr = r + dr;
        if (cc >= 0 && cc < cols && occ[cc * ROWS + rr]) d = k;
      }
    }
    dist[c * ROWS + r] = d;
  }
  return { cols, occ, dist };
}

function plan(g, grid, x0, y0, rad) {
  const H = 52;                      // columns ahead (520 px)
  const c0 = Math.max(0, Math.floor(x0 / CELL));
  let need = Math.ceil((rad + 4) / CELL);
  const needSmall = Math.ceil((22 * 0.46 + 3) / CELL);
  const INF = 1e9;
  let cost = new Float64Array(ROWS).fill(INF);
  const r0 = Math.max(0, Math.min(ROWS - 1, Math.floor(y0 / CELL)));
  cost[r0] = 0;
  const back = [];
  const hz = [];
  for (const w of g.wheels) if (w.x > x0 - 100 && w.x < x0 + H * CELL + 100) hz.push([w.x, w.y, w.r + rad + 18]);
  for (const rk of g.rocks || []) if (!rk.body.plugin.spent) hz.push([rk.body.position.x, rk.body.position.y + 40, rk.r + rad + 30]);
  for (const rf of g.rockfalls || []) if (rf.warn > 0 && rf.next != null) hz.push([rf.next, 300, rad + 60]);
  // flytraps: bait them (approach while open), wait out the snap, slip past while they cool
  for (const t of g.traps) {
    if (t.mx < x0 - 100 || t.mx > x0 + H * CELL + 100) continue;
    if (t.state === 'cool') continue;
    hz.push([t.mx, t.my, t.kr + rad + (t.state === 'open' ? 4 : 26)]);
  }
  // size changes ahead: plan with the radius we'll have after the orb
  const shrinkOrb = g.orbs.find((o) => !o.taken && o.kind === 'shrink' && o.x > x0 && o.x < x0 + 700);
  // stones/crushers: predict where each will be when we reach its column (deterministic motion)
  const stones = g.stones.filter((s) => s.body && s.body.position.x > x0 - 150 && s.body.position.x < x0 + H * CELL + 150).map((s) => {
    const b = s.body, hw = (b.bounds.max.x - b.bounds.min.x) / 2, hh = (b.bounds.max.y - b.bounds.min.y) / 2;
    if (!s.b) return { x: b.position.x, hw, hh, yAt: () => b.position.y };
    const e0 = g.stoneE(s, g.time), y0 = b.position.y - (s.b[1] - s.a[1]) * e0;
    return { x: b.position.x, hw, hh, yAt: (t) => y0 + (s.b[1] - s.a[1]) * g.stoneE(s, t) };
  });
  const vx = Math.max(60, g.camV || 100);
  // loose props (crates, boulders, logs) are solid-ish: plan around them unless pushing is needed
  const props = g.props.filter((p) => p.kind !== 'stone' && p.body && p.body.position.x > x0 - 150 && p.body.position.x < x0 + H * CELL + 150).map((p) => p.body.bounds);
  const orbs = g.orbs.filter((o) => !o.taken && o.x > x0 && o.x < x0 + H * CELL);
  const glim = g.glimmers.filter((o) => o.x > x0 && o.x < x0 + H * CELL);
  const water = (g.water || []).filter((w) => w.x1 > x0 && w.x0 < x0 + H * CELL);
  for (let k = 1; k <= H; k++) {
    const c = c0 + k, x = c * CELL + CELL / 2;
    const nc = new Float64Array(ROWS).fill(INF), bk = new Int8Array(ROWS);
    const colCost = new Float64Array(ROWS);
    for (let r = 0; r < ROWS; r++) {
      const d = c < grid.cols ? grid.dist[c * ROWS + r] : 8;
      const nd = shrinkOrb && x > shrinkOrb.x ? needSmall : need;
      if (d < nd) { colCost[r] = INF; continue; }
      const y = r * CELL + CELL / 2;
      let cc = (8 - d) * 1.2;
      for (const [hx, hy, hr] of hz) { const dd = Math.hypot(hx - x, hy - y); if (dd < hr + 70) cc += dd < hr ? 500 : (hr + 70 - dd) * 2.2; }
      for (const b of stones) {
        if (x < b.x - b.hw - rad - 20 || x > b.x + b.hw + rad + 20) continue;
        const tArr = g.time + Math.max(0, (x - x0) / vx);
        let hit = false;
        for (const dt of [-0.35, 0, 0.35, 0.7]) { const by = b.yAt(tArr + dt); if (y > by - b.hh - rad - 24 && y < by + b.hh + rad + 24) { hit = true; break; } }
        if (hit) cc += 600;
      }
      for (const bb of props) if (x > bb.min.x - rad && x < bb.max.x + rad && y > bb.min.y - rad && y < bb.max.y + rad) cc += 140;
      for (const o of orbs) if (Math.abs(o.x - x) < 20 && Math.abs(o.y - y) < 30) cc -= o.kind === 'clone' ? 80 : 500;
      for (const o of glim) if (Math.abs(o.x - x) < 15 && Math.abs(o.y - y) < 20) cc -= 8;
      for (const w of water) if (x > w.x0 && x < w.x1 && y > w.y - rad - 30) cc += 60;
      colCost[r] = cc;
    }
    for (let r = 0; r < ROWS; r++) {
      if (colCost[r] >= INF) continue;
      let bestv = INF, bestd = 0;
      for (let dr = -2; dr <= 2; dr++) {
        const pr = r - dr;
        if (pr < 0 || pr >= ROWS) continue;
        const v = cost[pr] + Math.abs(dr) * 0.6;
        if (v < bestv) { bestv = v; bestd = dr; }
      }
      if (bestv < INF) { nc[r] = bestv + colCost[r]; bk[r] = bestd; }
    }
    back.push(bk); cost = nc;
  }
  // best end row, then walk back to the row at ~70 px ahead
  let er = -1, ev = INF;
  for (let r = 0; r < ROWS; r++) if (cost[r] < ev) { ev = cost[r]; er = r; }
  if (er < 0) return null;
  const rows = new Array(H);
  let r = er;
  for (let k = H - 1; k >= 0; k--) { rows[k] = r; r -= back[k][r]; }
  const at = Math.min(H - 1, 6);
  return rows[at] * CELL + CELL / 2;
}

function decide(g, st) {
  const al = g.moss.filter((m) => m.alive);
  if (!al.length) return { pressed: false, holding: false };
  let cx = 0, cy = 0, vy = 0;
  for (const m of al) { cx += m.body.position.x; cy += m.body.position.y; vy += m.body.velocity.y; }
  cx /= al.length; cy /= al.length; vy /= al.length;
  const rad = al[0].r;
  if (!st.grid) st.grid = buildGrid(g);
  if (st.lastT != null && g.time < st.lastT) { st.lastFlap = -1; st.nextPlan = 0; } // respawn resets the clock
  st.lastT = g.time;
  if (!st.nextPlan || g.time >= st.nextPlan || Math.abs(rad - (st.rad || rad)) > 4) {
    const t = plan(g, st.grid, cx, cy, rad);
    if (t != null) st.target = t;
    st.nextPlan = g.time + 0.1; st.rad = rad;
  }
  let target = st.target ?? cy;
  // gate in view: head for the portal (the camera stops at the end, so keep flying)
  if (g.gate && g.gate.x - cx < 500 && g.gate.x > cx - 40) target = g.gate.portalY;
  // one flap lifts the flock ~50 px (less when shrunk); keep within a band around the target
  const rise = rad < 14 ? 36 : rad > 30 ? 40 : 50;
  const err = cy - target;
  const want = (err > rise * 0.5 && vy > -1.2) || (vy > 3 && err > -rise * 0.2) || (err > rise * 1.4 && vy > -3);
  let pressed = false;
  if (want && g.time - (st.lastFlap || 0) > 0.14) { pressed = true; st.lastFlap = g.time; }
  return { pressed, holding: false };
}

function runOnce(L, runSeed) {
  seed = runSeed;
  let completed = null, overs = 0;
  const hooks = { complete: (res) => { completed = res; }, gameover: () => { overs++; } };
  const g = new Game(L, hooks);
  const deaths = [];
  const kill0 = g.kill.bind(g);
  g.kill = (m, cause) => {
    if (m.alive) {
      deaths.push({ x: Math.round(m.body.position.x), cause });
      if (DEBUG_DEATH) { const { x, y } = m.body.position; const w = g.wheels.map((w) => [Math.round(Math.hypot(w.x - x, w.y - y)), Math.round(w.x), Math.round(w.y)]).sort((a, b) => a[0] - b[0])[0]; console.log('death', cause, Math.round(x), Math.round(y), 'r', m.r.toFixed(0), 'nearest wheel', w); }
    }
    return kill0(m, cause);
  };
  const st = {};
  let steps = 0, retries = 0;
  const maxSteps = 60 * 60 * 6;
  while (!completed && steps < maxSteps) {
    g.snapshot && g.snapshot();
    g.step(decide(g, st));
    steps++;
    if (process.env.FREEZE) { const al2 = g.moss.filter((q) => q.alive); const mv = al2.reduce((a, q) => Math.max(a, Math.abs(q.body.velocity.x)), 0); st.fz = mv === 0 ? (st.fz || 0) + 1 : 0; if (st.fz === 30) { console.log('FREEZE at step', steps, 't', g.time.toFixed(2), 'cam', Math.round(g.camX), 'alive', al2.length, 'completing', g.completing, 'engine t', g.engine.timing.timestamp.toFixed(0), 'timeScale', g.engine.timing.timeScale, 'bodies', Matter.Composite.allBodies(g.world).length); } }
    if (TRACE && steps % 30 === 0) {
      const al = g.moss.filter((m) => m.alive);
      const cx = al.length ? al.reduce((a, m) => a + m.body.position.x, 0) / al.length : 0;
      if (cx > TRACE[0] && cx < TRACE[1]) {
        const cy = al.reduce((a, m) => a + m.body.position.y, 0) / al.length;
        const pr = g.props.map((p) => `${p.kind}@${Math.round(p.body.position.x)},${Math.round(p.body.position.y)}`).filter((t) => { const x = +t.split('@')[1].split(',')[0]; return x > TRACE[0] - 400 && x < TRACE[1] + 400; }).join(' ');
        console.log(`t=${g.time.toFixed(1)} cam=${Math.round(g.camX)} n=${al.length} c=${Math.round(cx)},${Math.round(cy)} r=${al[0].r.toFixed(0)} tgt=${Math.round(st.target)} fx=${JSON.stringify(g.fx)} ${pr}`);
      }
    }
    if (overs > retries) { retries = overs; if (retries > 25) break; g.respawn(); }
  }
  if (!completed && process.env.DUMP) { const m = g.moss.find((mm) => mm.alive); const mm2 = g.moss.filter((q) => q.alive).map((q) => ({ x: Math.round(q.body.position.x), y: Math.round(q.body.position.y), vx: +q.body.velocity.x.toFixed(2), inWorld: Matter.Composite.get(g.world, q.body.id, 'body') != null, isStatic: q.body.isStatic, keys: Object.keys(q).filter((k) => !['body'].includes(k)).slice(0, 30) }));
 console.log('MOSS', JSON.stringify(mm2.slice(0, 3)));
 console.log('DUMP', JSON.stringify({ cam: g.camX, camV: g.camV, completing: g.completing, v: m && m.body.velocity, pos: m && m.body.position, wind: g.wind, n: g.aliveCount(), sleeping: m && m.body.isSleeping, stuck: m && m.crush })); }
  const al = g.moss.filter((m) => m.alive);
  const endX = al.length ? Math.round(al[0].body.position.x) : -1;
  return { endX, completed: !!completed, saved: completed ? completed.saved : 0, stars: completed ? completed.stars : 0, max: completed ? completed.max : 0, retries, deaths, time: steps / 60 };
}

const L = LEVELS[lvIdx];
const results = [];
const ONLY = args.includes('--run') ? +args[args.indexOf('--run') + 1] : null;
for (let i = 0; i < runs; i++) if (ONLY == null || ONLY === i) results.push(runOnce(L, 1000 + i * 7919));
const bins = {};
for (const r of results) for (const d of r.deaths) { const b = Math.floor(d.x / 500) * 500; bins[b] = bins[b] || { n: 0, causes: {} }; bins[b].n++; bins[b].causes[d.cause] = (bins[b].causes[d.cause] || 0) + 1; }
const summary = {
  level: L.name, runs: results.length, completed: results.filter((r) => r.completed).length,
  avgRetries: +(results.reduce((a, r) => a + r.retries, 0) / results.length).toFixed(2),
  saved: results.map((r) => r.saved), stars: results.map((r) => r.stars), possible: L.entities.reduce((a, e) => a + (e.type === 'orb' && e.kind === 'clone' ? (e.n ?? 3) : e.type === 'sleeper' ? 1 : 0), 1),
  avgTime: +(results.reduce((a, r) => a + r.time, 0) / results.length).toFixed(1),
  heat: Object.keys(bins).map(Number).sort((a, b) => a - b).map((b) => ({ x: b, n: bins[b].n, causes: bins[b].causes })),
};
if (asJson) console.log(JSON.stringify(summary));
else {
  console.log(`${summary.level}: completed ${summary.completed}/${results.length}, avg retries ${summary.avgRetries}, avg time ${summary.avgTime}s, possible ${summary.possible}`);
  console.log(`  saved ${summary.saved.join(' ')}   stars ${summary.stars.join(' ')}   end x ${results.map((r) => r.completed ? 'done' : r.endX).join(' ')}`);
  for (const h of summary.heat) console.log(`  x ${String(h.x).padStart(5)}  ${'#'.repeat(Math.min(60, h.n))} ${h.n}  ${JSON.stringify(h.causes)}`);
}
