
// ---- Puzzle links: everything a puzzle needs lives in the URL hash ----
const B64 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_';
function encodePuzzle(num, diff, P, set) {   // set: optional puzzle-set tag, e.g. 'ph'
  const c = P.clues.map(k => k < 0 ? '.' : k).join('');
  let s = '';
  for (let i = 0; i < P.T.E; i += 6) {
    let v = 0;
    for (let j = 0; j < 6 && i + j < P.T.E; j++) v |= (P.sol[i + j] ? 1 : 0) << j;
    s += B64[v];
  }
  return `n=${num}&d=${diff}&g=${P.N}&c=${c}&s=${s}` + (set ? `&e=${set}` : '');
}

function regionFromSol(T, sol) {
  // cells reachable from outside the grid without crossing fence are outside
  const N = T.N, out = new Uint8Array(N * N), st = [];
  const push = (x, y) => { if (!out[y * N + x]) { out[y * N + x] = 1; st.push([x, y]); } };
  for (let i = 0; i < N; i++) {
    if (!sol[T.h(i, 0)]) push(i, 0);
    if (!sol[T.h(i, N)]) push(i, N - 1);
    if (!sol[T.v(0, i)]) push(0, i);
    if (!sol[T.v(N, i)]) push(N - 1, i);
  }
  while (st.length) {
    const [x, y] = st.pop();
    if (x + 1 < N && !sol[T.v(x + 1, y)]) push(x + 1, y);
    if (x > 0 && !sol[T.v(x, y)]) push(x - 1, y);
    if (y + 1 < N && !sol[T.h(x, y + 1)]) push(x, y + 1);
    if (y > 0 && !sol[T.h(x, y)]) push(x, y - 1);
  }
  return Array.from({length: N}, (_, y) => Array.from({length: N}, (_, x) => !out[y * N + x]));
}

function decodePuzzle(str) {
  const q = {};
  String(str).replace(/^#/, '').split('&').forEach(kv => { const i = kv.indexOf('='); if (i > 0) q[kv.slice(0, i)] = decodeURIComponent(kv.slice(i + 1)); });
  const N = +q.g;
  if (!(N >= 3 && N <= 15) || !q.c || q.c.length !== N * N || !q.s) return null;
  const T = makeTopo(N);
  const clues = q.c.split('').map(ch => ch === '.' ? -1 : +ch);
  if (clues.some(k => !(k >= -1 && k <= 4))) return null;
  const sol = new Int8Array(T.E);
  for (let i = 0; i < T.E; i++) {
    const v = B64.indexOf(q.s[Math.floor(i / 6)]);
    if (v < 0) return null;
    sol[i] = (v >> (i % 6)) & 1;
  }
  for (let c = 0; c < N * N; c++)
    if (clues[c] >= 0 && T.cellE[c].reduce((a, e) => a + sol[e], 0) !== clues[c]) return null;
  return { T, N, sol, clues, region: regionFromSol(T, sol), num: q.n || '?', diff: q.d || '', set: /^[a-z]{1,8}$/.test(q.e || '') ? q.e : '' };
}
