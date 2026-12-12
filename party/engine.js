const DIRS = [[1,0],[-1,0],[0,1],[0,-1]];
const rnd = n => Math.floor(Math.random() * n);
function shuffle(a) { for (let i = a.length - 1; i > 0; i--) { const j = rnd(i + 1); [a[i], a[j]] = [a[j], a[i]]; } return a; }

// Grid topology: edges are indexed; H edges first (top side of row y), then V edges (left side of col x)
function makeTopo(N) {
  const HC = (N + 1) * N, E = 2 * N * (N + 1), VN = N + 1;
  const h = (x, y) => y * N + x, v = (x, y) => HC + y * VN + x;
  const cellE = [], vertE = [], edgeV = [], between = new Map();
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) cellE.push([h(x, y), h(x, y + 1), v(x, y), v(x + 1, y)]);
  for (let y = 0; y <= N; y++) for (let x = 0; x <= N; x++) {
    const a = [];
    if (x > 0) a.push(h(x - 1, y)); if (x < N) a.push(h(x, y));
    if (y > 0) a.push(v(x, y - 1)); if (y < N) a.push(v(x, y));
    vertE.push(a);
  }
  for (let y = 0; y <= N; y++) for (let x = 0; x < N; x++) edgeV[h(x, y)] = [y * VN + x, y * VN + x + 1];
  for (let y = 0; y < N; y++) for (let x = 0; x <= N; x++) edgeV[v(x, y)] = [y * VN + x, (y + 1) * VN + x];
  edgeV.forEach(([a, b], e) => { between.set(a * 4096 + b, e); between.set(b * 4096 + a, e); });
  return { N, HC, E, VN, h, v, cellE, vertE, edgeV, between };
}

// Random simply-connected region whose boundary is a single non-self-touching loop
function makeRegion(N) {
  const R = Array.from({length: N}, () => Array(N).fill(false));
  const inR = (x, y) => x >= 0 && y >= 0 && x < N && y < N && R[y][x];
  const valid = () => {
    const M = N + 2, seen = new Uint8Array(M * M), stack = [0];
    seen[0] = 1; let reach = 0, rc = 0;
    while (stack.length) {
      const k = stack.pop(); reach++;
      const x = k % M - 1, y = Math.floor(k / M) - 1;
      for (const [dx, dy] of DIRS) {
        const nx = x + dx, ny = y + dy;
        if (nx < -1 || ny < -1 || nx > N || ny > N || inR(nx, ny)) continue;
        const nk = (ny + 1) * M + nx + 1;
        if (!seen[nk]) { seen[nk] = 1; stack.push(nk); }
      }
    }
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) if (R[y][x]) rc++;
    if (reach !== M * M - rc) return false;             // no holes
    for (let y = 0; y <= N; y++) for (let x = 0; x <= N; x++) {   // no corner-touching
      const a = inR(x-1, y-1), b = inR(x, y-1), c = inR(x-1, y), d = inR(x, y);
      if (a === d && b === c && a !== b) return false;
    }
    return true;
  };
  const target = Math.floor(N * N * (0.42 + Math.random() * 0.14));
  R[1 + rnd(N - 2)][1 + rnd(N - 2)] = true;
  let size = 1, tries = 0;
  while (size < target && tries++ < 4000) {
    const frontier = [];
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
      if (R[y][x]) continue;
      let nb = 0;
      for (const [dx, dy] of DIRS) if (inR(x + dx, y + dy)) nb++;
      if (nb) for (let w = 0; w < (nb === 1 ? 3 : 1); w++) frontier.push([x, y]); // bias toward twisty loops
    }
    if (!frontier.length) break;
    const [x, y] = frontier[rnd(frontier.length)];
    R[y][x] = true;
    if (valid()) size++; else R[y][x] = false;
  }
  return R;
}

// ---- Solver: constraint propagation + backtracking; counts solutions up to `limit` ----
// state: Int8Array, -1 unknown, 0 off, 1 on. Returns false on contradiction.
function propagate(s, T, clueCells, clues) {
  const { cellE, vertE } = T;
  for (;;) {
    let changed = false;
    for (const c of clueCells) {
      const k = clues[c], es = cellE[c]; let on = 0, unk = 0;
      for (const e of es) { if (s[e] === 1) on++; else if (s[e] < 0) unk++; }
      if (on > k || on + unk < k) return false;
      if (unk && (on === k || on + unk === k)) {
        const val = on === k ? 0 : 1;
        for (const e of es) if (s[e] < 0) s[e] = val;
        changed = true;
      }
    }
    for (const es of vertE) {
      let on = 0, unk = 0;
      for (const e of es) { if (s[e] === 1) on++; else if (s[e] < 0) unk++; }
      if (on > 2 || (on === 1 && unk === 0)) return false;
      if (!unk) continue;
      const val = on === 2 ? 0 : (unk === 1 ? (on === 1 ? 1 : 0) : -1);
      if (val >= 0) { for (const e of es) if (s[e] < 0) s[e] = val; changed = true; }
    }
    if (changed) continue;
    const r = loopStep(s, T, clueCells, clues);
    if (r === 0) return false;
    if (r === 1) return true;
  }
}

// Loop-structure reasoning. 0 = contradiction, 1 = no change, 2 = changed
function loopStep(s, T, clueCells, clues) {
  const { E, edgeV, vertE, between, cellE } = T;
  let totalOn = 0;
  for (let e = 0; e < E; e++) if (s[e] === 1) totalOn++;
  if (!totalOn) return 1;
  const seen = new Uint8Array(E), ends = [];
  const nextEdge = (vtx, from) => { for (const f of vertE[vtx]) if (s[f] === 1 && f !== from) return f; return -1; };
  let pathEdges = 0;
  for (let vtx = 0; vtx < vertE.length; vtx++) {
    const first = nextEdge(vtx, -1);
    if (first < 0 || seen[first] || nextEdge(vtx, first) >= 0) continue; // only start at degree-1 vertices
    let cur = vtx, e = first;
    for (;;) {
      seen[e] = 1; pathEdges++;
      const [a, b] = edgeV[e], nxt = a === cur ? b : a, ne = nextEdge(nxt, e);
      if (ne < 0) { ends.push([vtx, nxt]); break; }
      cur = nxt; e = ne;
    }
  }
  if (pathEdges < totalOn) {
    // a closed loop exists: it must be the only fence and satisfy every clue
    if (ends.length) return 0;
    let e0 = 0; while (s[e0] !== 1) e0++;
    let len = 0, cur = edgeV[e0][0], e = e0;
    do { len++; const [a, b] = edgeV[e], nxt = a === cur ? b : a; cur = nxt; e = nextEdge(nxt, e); } while (e !== e0);
    if (len < totalOn) return 0;
    for (const c of clueCells) { let on = 0; for (const f of cellE[c]) if (s[f] === 1) on++; if (on !== clues[c]) return 0; }
    let ch = false;
    for (let f = 0; f < E; f++) if (s[f] < 0) { s[f] = 0; ch = true; }
    return ch ? 2 : 1;
  }
  if (ends.length > 1) { // closing any one path would make a premature small loop
    let ch = false;
    for (const [a, b] of ends) { const e = between.get(a * 4096 + b); if (e !== undefined && s[e] < 0) { s[e] = 0; ch = true; } }
    if (ch) return 2;
  }
  return 1;
}

function pickEdge(s, T) {
  for (const es of T.vertE) {           // extend a loose end first
    let on = 0, u = -1;
    for (const e of es) { if (s[e] === 1) on++; else if (s[e] < 0) u = e; }
    if (on === 1 && u >= 0) return u;
  }
  for (let e = 0; e < T.E; e++) if (s[e] < 0) return e;
  return -1;
}

// returns number of solutions (capped at limit), or -1 if search gave up
function countSolutions(T, clues, limit = 2, nodeLimit = 30000) {
  const clueCells = [];
  clues.forEach((k, i) => { if (k >= 0) clueCells.push(i); });
  let sols = 0, nodes = 0, aborted = false;
  const rec = s => {
    if (sols >= limit || aborted) return;
    if (++nodes > nodeLimit) { aborted = true; return; }
    if (!propagate(s, T, clueCells, clues)) return;
    const e = pickEdge(s, T);
    if (e < 0) { if (s.indexOf(1) >= 0) sols++; return; }
    for (const val of [1, 0]) { const t = s.slice(); t[e] = val; rec(t); }
  };
  rec(new Int8Array(T.E).fill(-1));
  return aborted ? -1 : sols;
}

function makePuzzle(N, diff) {
  const T = makeTopo(N);
  for (;;) {
    const R = makeRegion(N);
    const inR = (x, y) => x >= 0 && y >= 0 && x < N && y < N && R[y][x];
    const sol = new Int8Array(T.E);
    for (let y = 0; y <= N; y++) for (let x = 0; x < N; x++) sol[T.h(x, y)] = +(inR(x, y - 1) !== inR(x, y));
    for (let y = 0; y < N; y++) for (let x = 0; x <= N; x++) sol[T.v(x, y)] = +(inR(x - 1, y) !== inR(x, y));
    const clues = T.cellE.map(es => es.reduce((a, e) => a + sol[e], 0));
    if (countSolutions(T, clues) !== 1) continue;
    const keepFrac = { easy: 0.55, normal: 0.42, hard: 0 }[diff];
    const minClues = Math.ceil(N * N * keepFrac);
    // Remove clues one at a time while the solution stays unique. Checks that are too
    // expensive count as "not unique" (clue kept), and a time budget keeps generation snappy.
    let n = N * N;
    const deadline = Date.now() + 2500;
    for (const c of shuffle([...clues.keys()])) {
      if (n <= minClues || Date.now() > deadline) break;
      const k = clues[c]; clues[c] = -1;
      if (countSolutions(T, clues, 2, 4000) === 1) n--; else clues[c] = k;
    }
    return { T, N, sol, clues, region: R };
  }
}
