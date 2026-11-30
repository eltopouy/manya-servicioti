// Property-Based Testing Suite (Node 24 built-in runner) — Frontend js/app.js v11.0
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const app = require('../js/app.js');

// Deterministic Mulberry32 PRNG for reproducible fuzzing
function mulberry32(seed) {
  let a = seed >>> 0;
  return () => {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const randInt = (rng, lo, hi) => lo + Math.floor(rng() * (hi - lo + 1));

// 1. escapeHtml XSS invariant (Bug: f8a4964)
test('prop: escapeHtml neutralizes all raw HTML metacharacters across 400 fuzzed inputs', () => {
  const rng = mulberry32(189101);
  const alphabet = 'abcXYZ0123<>&"\' \n\t/=-()';
  for (let i = 0; i < 400; i++) {
    let raw = '';
    const len = randInt(rng, 0, 80);
    for (let k = 0; k < len; k++) raw += alphabet[randInt(rng, 0, alphabet.length - 1)];
    const out = app.escapeHtml(raw);
    assert.ok(!/[<>"']/.test(out), `Unescaped char in: ${out}`);
  }
  assert.equal(app.escapeHtml(null), '');
  assert.equal(app.escapeHtml(undefined), '');
});

// 2. safeUrl / safeImgSrc adversarial sanitization (Bug: f8a4964 + Counterexample #16)
test('prop: safeUrl blocks dangerous schemes, encoded traversal, zero-width & userinfo phishing', () => {
  const attacks = [
    'javascript:alert(1)', 'JaVaScRiPt:alert(1)', '\u200Bjavascript:alert(1)', 'vbscript:msgbox(1)',
    'data:text/html,<script>alert(1)</script>', 'file:///etc/passwd', 'blob:https://evil.com/x',
    '//evil.com/phish.js', 'https://user:pass@evil.com/', 'http://admin@manya.servicioti.com.uy/',
    'assets/../secret.json', 'assets/%2e%2e/secret.json', 'assets/%2E%2E%2Fsecret.json',
    'assets\\..\\secret.json', 'assets_evil/x.webp', 'data_evil/x.json', '#bad anchor!',
    'https://ok.com/\x00null', 'https://ok.com/\r\ninject', ''
  ];
  for (const atk of attacks) {
    assert.equal(app.safeUrl(atk, '#SAFE'), '#SAFE', `Failed to block: ${JSON.stringify(atk)}`);
  }
  const safeCases = [
    'https://manya.servicioti.com.uy/', 'https://1891.uy/partidos',
    'assets/img/escudos/escudo_penarol.webp', 'data/portal_bundle.json', '#pizarra-tactica'
  ];
  for (const ok of safeCases) {
    assert.notEqual(app.safeUrl(ok, '#SAFE'), '#SAFE', `Falsely blocked: ${ok}`);
  }
});

// 3. isMatchToday exact UTC-3 calendar equivalence (Bug: 34ca04a + Counterexample #15)
test('prop: isMatchToday is timezone/DST-invariant and matches exact UTC-3 calendar across 500 trials', () => {
  const rng = mulberry32(189102);
  const UY_MS = 3 * 3600000;
  for (let i = 0; i < 500; i++) {
    const nowMs = Date.UTC(2026, 0, 1) + randInt(rng, 0, 365 * 86400) * 1000;
    const deltaSec = randInt(rng, -5 * 86400, 5 * 86400);
    const matchMs = nowMs + deltaSec * 1000;
    const iso = new Date(matchMs).toISOString();
    const nUy = new Date(nowMs - UY_MS), mUy = new Date(matchMs - UY_MS);
    const expected = nUy.getUTCFullYear() === mUy.getUTCFullYear() &&
                     nUy.getUTCMonth() === mUy.getUTCMonth() &&
                     nUy.getUTCDate() === mUy.getUTCDate();
    assert.equal(app.isMatchToday(iso, nowMs), expected);
  }
  assert.equal(app.isMatchToday('', Date.now()), false);
  assert.equal(app.isMatchToday('not-a-date', Date.now()), false);
});

// 4. Tactical board bijection & 3-formation zero-overlap mobile pitch geometry (Bugs: c12c1a3, 56424e5)
test('prop: tactical board swaps & substitutions preserve exact 11/squad bijection + 0-overlap formations', () => {
  const rng = mulberry32(189103);
  let lineup = app.DEFAULT_LINEUP.map(p => ({ ...p }));
  let bench = app.DEFAULT_BENCH.map(p => ({ ...p }));
  const initialIds = new Set([...lineup, ...bench].map(p => p.id));

  for (let step = 0; step < 150; step++) {
    if (rng() < 0.5) {
      const a = randInt(rng, 0, 10), b = randInt(rng, 0, 10);
      [lineup[a], lineup[b]] = [lineup[b], lineup[a]];
    } else {
      const s = randInt(rng, 0, 10), b = randInt(rng, 0, bench.length - 1);
      [lineup[s], bench[b]] = [bench[b], lineup[s]];
    }
    if (step % 25 === 0) lineup = app.orderLineupForPitch(lineup);
    assert.equal(lineup.length, 11);
    const lIds = new Set(lineup.map(p => p.id));
    const bIds = new Set(bench.map(p => p.id));
    assert.equal(lIds.size, 11);
    for (const id of lIds) assert.ok(!bIds.has(id), `Duplicate player in lineup & bench: ${id}`);
    assert.equal(lIds.size + bIds.size, initialIds.size);
  }

  // Geometry invariant on 360x480 mobile pitch
  const W = 360, H = 480;
  for (const [fname, coords] of Object.entries(app.FORMATIONS)) {
    assert.equal(coords.length, 11, `${fname} must have 11 slots`);
    for (const c of coords) {
      assert.ok(c.x >= 12 && c.x <= 88, `${fname} x out of bounds: ${c.x}`);
      assert.ok(c.y >= 10 && c.y <= 92, `${fname} y out of bounds: ${c.y}`);
    }
    for (let i = 0; i < 11; i++) {
      for (let j = i + 1; j < 11; j++) {
        const dx = ((coords[i].x - coords[j].x) / 100) * W;
        const dy = ((coords[i].y - coords[j].y) / 100) * H;
        assert.ok(Math.hypot(dx, dy) >= 52, `${fname} overlap between slots ${i} and ${j}`);
      }
    }
  }
});

// 5. Trivia Fisher-Yates answer preservation & pct bounds (Bug: 3753ebb + Counterexample #18)
test('prop: trivia shuffle preserves exact correct text & computeTriviaPct stays in [0, 100]', () => {
  const rng = mulberry32(189104);
  for (let trial = 0; trial < 50; trial++) {
    const pool = app.getTriviaQuestionsPool('all', rng);
    assert.equal(pool.length, app.TRIVIA_QUESTIONS.length);
    for (const q of pool) {
      const orig = app.TRIVIA_QUESTIONS.find(x => x.q === q.q);
      assert.ok(orig);
      assert.ok(q.ans >= 0 && q.ans < q.opts.length);
      assert.equal(q.opts[q.ans], orig.opts[orig.ans]);
    }
  }
  for (let total = 0; total <= 30; total++) {
    for (let correct = 0; correct <= total; correct++) {
      const pct = app.computeTriviaPct(correct, total);
      assert.ok(pct >= 0 && pct <= 100, `Out-of-bounds pct=${pct}`);
      if (total > 0 && correct === total) assert.equal(pct, 100);
      if (correct === 0) assert.equal(pct, 0);
    }
  }
});

// 6. Standings simulator exact PJ conservation & monotonic sort (Bug: da797bf + Counterexample #17)
test('prop: applyStandingsSimulation preserves exact PJ & monotonic (pts, dg, gf) order', () => {
  const rng = mulberry32(189105);
  for (let t = 0; t < 200; t++) {
    const base = [
      { equipo: 'Peñarol', es_penarol: true, pj: 34, pts: 60, dg: '+20', gf: 50 },
      { equipo: 'Nacional', es_penarol: false, pj: 35, pts: randInt(rng, 55, 70), dg: `+${randInt(rng, 5, 30)}`, gf: randInt(rng, 30, 65) },
      { equipo: 'Liverpool', es_penarol: false, pj: 35, pts: randInt(rng, 50, 68), dg: `+${randInt(rng, 0, 25)}`, gf: randInt(rng, 25, 60) }
    ];
    const results = Array.from({ length: randInt(rng, 0, 3) }, () => [0, 1, 3][randInt(rng, 0, 2)]);
    const ptsDelta = results.reduce((a, b) => a + b, 0);
    const pjDelta = results.length;

    const outAnual = app.applyStandingsSimulation(base, 'anual', ptsDelta, pjDelta);
    const pen = outAnual.find(r => r.es_penarol);
    assert.equal(pen.pj_calc, 34 + pjDelta);
    assert.equal(pen.pts_calc, 60 + ptsDelta);
    for (let i = 0; i + 1 < outAnual.length; i++) {
      const a = outAnual[i], b = outAnual[i + 1];
      const cmp = (a.pts_calc - b.pts_calc) || (app.parseDgInt(a.dg) - app.parseDgInt(b.dg)) || (a.gf - b.gf);
      assert.ok(cmp >= 0, 'Standings order violated');
    }

    // Libertadores tab must NOT apply AUF simulation deltas
    const outLib = app.applyStandingsSimulation(base, 'libertadores', ptsDelta, pjDelta);
    const penLib = outLib.find(r => r.es_penarol);
    assert.equal(penLib.pj_calc, 34);
    assert.equal(penLib.pts_calc, 60);
  }
});
