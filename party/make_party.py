#!/usr/bin/env python3
"""Christmas-party kit for K & K’s Fence Loop Puzzle.

  python3 make_party.py build                 # assemble ../index.html from template + engine + codec
  python3 make_party.py generate [--force]    # create the 20 fixed puzzles -> puzzles.json
  python3 make_party.py sheet --base URL      # printable how-to page + QR sheet -> qr-sheet.html (needs .venv with segno)

Add --set ph to generate/sheet for the Philippines set (10 boards, peso prizes) -> puzzles-ph.json,
qr-sheet-ph.html, links-ph.txt. `build` always includes every set that has been generated.

The how-to page uses its own example boards (examples.json, created on first run), never the party puzzles.

Puzzles are generated once and kept in puzzles.json, so the printed QR codes never change
unless you run `generate --force`.
"""
import argparse, html, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
P = lambda *a: os.path.join(HERE, *a)
LINEUP = ([(5, 'easy')] * 3 + [(7, 'easy')] * 6 + [(7, 'normal')] * 5 +
          [(7, 'hard')] * 5 + [(10, 'normal')] * 1)
# Each set has its own puzzles file, sheet and links; its tag goes into the link (&e=ph) so the
# game shows that set's prizes (prizeFor() in template.html) and keeps a separate leaderboard.
SETS = {
    '': dict(lineup=LINEUP, puzzles='puzzles.json', sheet='qr-sheet.html', links='links.txt', title=''),
    'ph': dict(lineup=[(7, 'hard')] * 5 + [(10, 'hard')] * 5, puzzles='puzzles-ph.json',
               sheet='qr-sheet-ph.html', links='links-ph.txt', title=''),
}
DIFF = {'easy': 'Easy', 'normal': 'Normal', 'hard': 'Hard'}


def prize_tag(size, diff, kit=''):  # keep in sync with prizeFor() in template.html
    if kit == 'ph':
        return 'Prize: ₱500' if size == 10 else 'Prize: ₱100'
    if size == 5:
        return 'Practice board (no prize)'
    if size == 7 and diff == 'easy':
        return 'Prize: $5.00'
    if size == 7 and diff == 'normal':
        return 'Prize: a chance to win $50.00'
    if size == 7:
        return 'Prize: $10.00, plus a chance at $50.00'
    return 'Prize: $30.00, plus a chance at $50.00'


def read(name):
    with open(P(name), encoding='utf-8') as f:
        return f.read()


def engine_js():
    return read('engine.js') + read('codec.js')


def build():
    out = read('template.html').replace('/*@@ENGINE@@*/', engine_js())
    boards = [[q['num'], q['size'], q['diff']] + ([k] if k else [])
              for k, cfg in SETS.items() if os.path.exists(P(cfg['puzzles']))
              for q in json.loads(read(cfg['puzzles']))]
    out = out.replace('/*@@BOARDS@@*/[]', json.dumps(boards, separators=(',', ':')))
    with open(P('..', 'index.html'), 'w', encoding='utf-8') as f:
        f.write(out)
    print('wrote index.html')


def run_jxa(script):
    """Run JavaScript with macOS's built-in engine (no Node needed) and return its result."""
    with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False) as f:
        f.write(script)
    try:
        res = subprocess.run(['osascript', '-l', 'JavaScript', f.name], capture_output=True, text=True, timeout=900)
    finally:
        os.unlink(f.name)
    if res.returncode:
        sys.exit(res.stderr)
    return res.stdout


def ensure_examples():
    """Two teaching boards for the how-to page, kept separate from the party puzzles."""
    if os.path.exists(P('examples.json')):
        return json.load(open(P('examples.json')))
    party = {p['code'].split('&c=')[1].split('&')[0]
             for cfg in SETS.values() if os.path.exists(P(cfg['puzzles'])) for p in json.load(open(P(cfg['puzzles'])))}
    script = '(function(){' + engine_js() + '''
      const party = new Set(%s), out = [];
      for (const [N, diff] of [[4, 'easy'], [5, 'normal']]) {
        for (;;) {
          const P = makePuzzle(N, diff);
          const c = P.clues.map(k => k < 0 ? '.' : k).join('');
          if (party.has(c) || countSolutions(P.T, P.clues, 2, 1e7) !== 1) continue;
          out.push({ N, clues: P.clues, sol: Array.from(P.sol), region: P.region });
          break;
        }
      }
      return JSON.stringify(out);
    })()''' % json.dumps(sorted(party))
    ex = json.loads(run_jxa(script))
    with open(P('examples.json'), 'w') as f:
        json.dump(ex, f)
    return ex


def board_svg(ex, solved, cell=34):
    """Draw an example board (clues, and optionally the solved fence) as SVG."""
    N, clues, sol, region = ex['N'], ex['clues'], ex['sol'], ex['region']
    pad, HC = 9, (ex['N'] + 1) * ex['N']
    W = N * cell + 2 * pad
    h = lambda x, y: y * N + x
    v = lambda x, y: HC + y * (N + 1) + x
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {W}">',
         f'<rect width="{W}" height="{W}" rx="6" fill="#fff"/>']
    for y in range(N):
        for x in range(N):
            fill = '#cfe6b8' if solved and region[y][x] else '#f7f3e6'
            o.append(f'<rect x="{pad + x*cell}" y="{pad + y*cell}" width="{cell}" height="{cell}" fill="{fill}" stroke="#e4ddc6" stroke-width="0.6"/>')
            k = clues[y * N + x]
            if k >= 0:
                o.append(f'<text x="{pad + x*cell + cell/2}" y="{pad + y*cell + cell/2}" font-size="{cell*0.52:.0f}" font-weight="700" '
                         f'text-anchor="middle" dominant-baseline="central" fill="#2b2a22" font-family="system-ui, sans-serif">{k}</text>')
    if solved:
        segs = [(x, y, x + 1, y) for y in range(N + 1) for x in range(N) if sol[h(x, y)]]
        segs += [(x, y, x, y + 1) for y in range(N) for x in range(N + 1) if sol[v(x, y)]]
        for x1, y1, x2, y2 in segs:
            o.append(f'<line x1="{pad + x1*cell}" y1="{pad + y1*cell}" x2="{pad + x2*cell}" y2="{pad + y2*cell}" '
                     f'stroke="#8b5a2b" stroke-width="{cell*0.13:.1f}" stroke-linecap="round"/>')
    for y in range(N + 1):
        for x in range(N + 1):
            o.append(f'<circle cx="{pad + x*cell}" cy="{pad + y*cell}" r="2.2" fill="#3a3a30"/>')
    o.append('</svg>')
    return ''.join(o)


def mini_svg(paths, bad_points=(), ok=True, w=3, hgt=2, cell=26):
    """Tiny rule diagram on a dot grid. paths: list of point lists (polylines)."""
    pad = 8
    W, H = w * cell + 2 * pad, hgt * cell + 2 * pad
    color = '#2e7d32' if ok else '#8b5a2b'
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">']
    for pts in paths:
        d = ' '.join(f'{pad + x*cell},{pad + y*cell}' for x, y in pts)
        o.append(f'<polyline points="{d}" fill="none" stroke="{color}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>')
    for y in range(hgt + 1):
        for x in range(w + 1):
            o.append(f'<circle cx="{pad + x*cell}" cy="{pad + y*cell}" r="2" fill="#3a3a30"/>')
    for x, y in bad_points:
        o.append(f'<circle cx="{pad + x*cell}" cy="{pad + y*cell}" r="7" fill="none" stroke="#d32f2f" stroke-width="2.5"/>')
    o.append('</svg>')
    return ''.join(o)


PRIZE_ROWS = {
    '': '''
        <tr><th>#1–3<br><small>5×5 Easy</small></th><td>Practice boards, no prize.</td></tr>
        <tr><th>#4–9<br><small>7×7 Easy</small></th><td>$5.00 to the first player to solve each board.</td></tr>
        <tr><th>#10–14<br><small>7×7 Normal</small></th><td>The first four players to solve any board from #10 to #20 compete for $50.00. They must be four different people.</td></tr>
        <tr><th>#15–19<br><small>7×7 Hard</small></th><td>$10.00 to the first player to solve each board. Also counts toward the $50.00 prize.</td></tr>
        <tr><th>#20<br><small>10×10 Normal</small></th><td>$30.00 to the first player to solve it. Also counts toward the $50.00 prize.</td></tr>''',
    'ph': '''
        <tr><th>#1–5<br><small>7×7 Hard</small></th><td>₱100 to the first player to solve each board.</td></tr>
        <tr><th>#6–10<br><small>10×10 Hard</small></th><td>₱500 to the first player to solve each board.</td></tr>''',
}


def howto_page(kit=''):
    ex = ensure_examples()
    examples = ''.join(f'''
        <figure><div class="board">{board_svg(e, False)}</div><figcaption>Example {i+1}: the puzzle</figcaption></figure>
        <figure><div class="board">{board_svg(e, True)}</div><figcaption>Example {i+1}: solved</figcaption></figure>'''
                       for i, e in enumerate(ex))
    diagrams = [
        (True, 'One closed loop', mini_svg([[(0, 0), (2, 0), (2, 1), (3, 1), (3, 2), (0, 2), (0, 0)]])),
        (False, 'Two separate loops', mini_svg([[(0, 0), (1, 0), (1, 1), (0, 1), (0, 0)], [(2, 1), (3, 1), (3, 2), (2, 2), (2, 1)]], ok=False)),
        (False, 'Branches', mini_svg([[(0, 0), (3, 0), (3, 2), (0, 2), (0, 0)], [(1, 0), (1, 2)]], [(1, 0), (1, 2)], ok=False)),
        (False, 'Loose ends', mini_svg([[(0, 0), (3, 0), (3, 2), (1, 2)]], [(0, 0), (1, 2)], ok=False)),
        (False, 'Touching at a corner', mini_svg([[(0, 0), (1, 0), (1, 1), (0, 1), (0, 0)], [(1, 1), (2, 1), (2, 2), (1, 2), (1, 1)]], [(1, 1)], ok=False)),
    ]
    dia = ''.join(f'<figure class="mini"><div>{svg}</div><figcaption class="{"ok" if ok else "no"}">{"✓" if ok else "✗"} {label}</figcaption></figure>'
                  for ok, label, svg in diagrams)
    return f'''<section class="page howto">
  <h1>🎄 How to play K &amp; K’s Fence Loop Puzzle</h1>
  <p class="goal">Draw <b>one closed loop</b> of fence along the dotted lines so that <b>every number is correct</b>.</p>
  <div class="cols">
    <div class="box">
      <h2>The rules</h2>
      <ol>
        <li>Draw a single loop that closes back on itself.</li>
        <li><b>Every number must be correct:</b> it shows exactly how many of its square’s 4 sides are fence. Blank squares can have any number.</li>
        <li>The loop can't cross itself, branch, or touch itself, even at a corner.</li>
        <li>Every puzzle has exactly one solution, and you can find it with logic alone.</li>
        <li class="honor"><b>🧠 Honor system:</b> We trust your integrity, so please use RI (Real Intelligence), not AI. No AI chatbots or puzzle-solving apps.</li>
      </ol>
    </div>
    <div class="box">
      <h2>On your phone</h2>
      <ul>
        <li>Scan a QR code, read the prize, then tap <b>Start puzzle</b>.</li>
        <li>Tap a line to draw fence. Tap it again for ✕ (no fence), and a third time to clear it.</li>
        <li>Drag your finger to draw several lines at once.</li>
        <li>Tap the middle of a square to shade it as inside or outside.</li>
        <li>You get <b>3 hints</b> and <b>3 mistake checks</b> per board.</li>
        <li>When your loop is correct, show the win screen to the host.</li>
      </ul>
    </div>
  </div>
  <h2 class="center">Examples</h2>
  <div class="examples">{examples}</div>
  <h2 class="center">What counts as one loop</h2>
  <div class="minis">{dia}</div>
  <div class="cols">
    <div class="box">
      <h2>Tips to get started</h2>
      <ul>
        <li>Every dot has either 0 or 2 fence lines touching it, never 1, 3 or 4.</li>
        <li>A <b>0</b> means none of its sides are fence, so mark all four with ✕.</li>
        <li>A <b>3</b> in a corner of the grid always has both of its outer sides fenced.</li>
        <li>Two squares that share a fence line are on opposite sides of the loop: one is inside, the other is outside.</li>
      </ul>
    </div>
    <div class="box prizes">
      <h2>🎁 Prizes</h2>
      <table>{PRIZE_ROWS[kit]}
      </table>
      <p class="note">Only one player can win each board: the first to show the host a correct solution.</p>
    </div>
  </div>
</section>'''


def generate(force, kit=''):
    cfg = SETS[kit]
    if os.path.exists(P(cfg['puzzles'])) and not force:
        sys.exit(f"{cfg['puzzles']} already exists (printed QR codes depend on it). Use --force to replace.")
    # never repeat a board from another set (or a how-to example)
    taken = {p['code'].split('&c=')[1].split('&')[0]
             for k, c in SETS.items() if k != kit and os.path.exists(P(c['puzzles'])) for p in json.load(open(P(c['puzzles'])))}
    if os.path.exists(P('examples.json')):
        taken |= {''.join('.' if k < 0 else str(k) for k in e['clues']) for e in json.load(open(P('examples.json')))}
    script = '(function(){' + engine_js() + '''
      const lineup = %s, kit = %s, taken = new Set(%s), out = [], seen = new Set();
      lineup.forEach(([N, diff], i) => {
        for (;;) {
          const P = makePuzzle(N, diff);
          const key = P.clues.join(',') + '|' + Array.from(P.sol).join('');
          if (seen.has(key) || taken.has(P.clues.map(k => k < 0 ? '.' : k).join(''))) continue;
          if (countSolutions(P.T, P.clues, 2, 1e7) !== 1) continue;   // full, uncapped uniqueness proof
          seen.add(key);
          const code = encodePuzzle(i + 1, diff, P, kit);
          const back = decodePuzzle(code);                             // round-trip check
          if (!back || back.clues.join() !== P.clues.join() || Array.from(back.sol).join('') !== Array.from(P.sol).join(''))
            throw new Error('codec round-trip failed for #' + (i + 1));
          out.push({ num: i + 1, size: N, diff, clues: P.clues.filter(k => k >= 0).length, code });
          break;
        }
      });
      return JSON.stringify(out, null, 1);
    })()''' % (json.dumps(cfg['lineup']), json.dumps(kit), json.dumps(sorted(taken)))
    puzzles = json.loads(run_jxa(script))
    with open(P(cfg['puzzles']), 'w') as f:
        json.dump(puzzles, f, indent=1)
    for p in puzzles:
        print(f"#{p['num']:>2}  {p['size']}x{p['size']} {p['diff']:<6}  {p['clues']} clues")


def sheet(base, kit=''):
    import segno
    cfg = SETS[kit]
    base = base.split('#')[0]
    puzzles = json.load(open(P(cfg['puzzles'])))
    cards = []
    for p in puzzles:
        url = f"{base}#{p['code']}"
        qr = segno.make(url, error='m')
        svg = qr.svg_data_uri(scale=6, border=2, dark='#14201a')
        cards.append(f'''
      <div class="card">
        <img src="{svg}" alt="QR code for puzzle {p['num']}">
        <div class="info">
          <div class="num">#{p['num']}</div>
          <div class="kind">{p['size']}×{p['size']} · {DIFF[p['diff']]}</div>
          <div class="prize">🎁 {html.escape(prize_tag(p['size'], p['diff'], kit))}</div>
          <div class="scan">📱 Scan to play</div>
        </div>
      </div>''')
    pages = [cards[i:i + 10] for i in range(0, len(cards), 10)]
    title = cfg['title']
    body = ''.join(f'<section class="page"><h1>🎄 K &amp; K’s Fence Loop Puzzle <small>{title}· puzzles {i*10+1}–{i*10+len(pg)}</small></h1>'
                   f'<div class="grid">{"".join(pg)}</div>'
                   f'<p class="rules">Draw one closed loop along the dotted lines so that every number is correct: each number tells you exactly how many of its square’s 4 sides are fence. '
                   f'Only the first player to solve each board wins it, so show your phone to the host as soon as you finish!</p></section>' for i, pg in enumerate(pages))
    body = howto_page(kit) + body
    doc = f'''<!DOCTYPE html><html><head><meta charset="utf-8"><title>K &amp; K’s Fence Loop Puzzle — party QR codes</title>
<style>
  @page {{ size: letter; margin: 0.45in; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: system-ui, -apple-system, sans-serif; color: #14201a; background: #eee; }}
  .page {{ background: #fff; width: 7.6in; margin: 20px auto; padding: 0.1in; page-break-after: always; }}
  .page:last-child {{ page-break-after: auto; }}
  h1 {{ font-size: 22px; margin: 0 0 10px; text-align: center; }}
  h1 small {{ font-weight: 400; color: #666; font-size: 15px; }}
  .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 0; }}
  .card {{ display: flex; align-items: center; gap: 14px; padding: 10px 14px; border: 1.5px dashed #b9b9b9; height: 1.74in; }}
  .card img {{ width: 1.5in; height: 1.5in; image-rendering: pixelated; }}
  .num {{ font-size: 46px; font-weight: 800; color: #b3261e; line-height: 1; }}
  .kind {{ font-size: 17px; font-weight: 600; margin-top: 6px; }}
  .prize {{ font-size: 14px; font-weight: 600; color: #8a5a00; margin-top: 6px; }}
  .scan {{ font-size: 13px; color: #555; margin-top: 6px; }}
  .rules {{ text-align: center; font-size: 13px; color: #444; margin: 10px 0 0; }}
  .howto h1 {{ font-size: 24px; margin-bottom: 4px; }}
  .howto h2 {{ font-size: 15px; margin: 0 0 4px; color: #b3261e; }}
  .howto h2.center {{ text-align: center; margin: 7px 0 3px; }}
  .goal {{ text-align: center; font-size: 14px; margin: 0 0 8px; }}
  .cols {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }}
  .box {{ border: 1.5px solid #d8d0b8; border-radius: 10px; padding: 8px 12px; font-size: 12.5px; line-height: 1.4; }}
  .box ol, .box ul {{ margin: 0; padding-left: 18px; }}
  .box li {{ margin-bottom: 2px; }}
  .examples {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; align-items: end; }}
  figure {{ margin: 0; text-align: center; }}
  figcaption {{ font-size: 11.5px; color: #444; margin-top: 3px; }}
  .board svg {{ width: 1.28in; height: auto; display: block; margin: 0 auto; }}
  .minis {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 6px; margin-bottom: 8px; }}
  .mini svg {{ width: 0.92in; height: auto; display: block; margin: 0 auto; }}
  .mini .ok {{ color: #2e7d32; font-weight: 700; }}
  .mini .no {{ color: #c62828; font-weight: 700; }}
  .prizes table {{ border-collapse: collapse; width: 100%; }}
  .prizes th {{ text-align: left; vertical-align: top; padding: 3px 8px 3px 0; white-space: nowrap; font-size: 12.5px; }}
  .prizes th small {{ font-weight: 400; color: #666; }}
  .prizes td {{ padding: 3px 0; border-bottom: 1px solid #eee; }}
  .prizes .note {{ margin: 5px 0 0; font-weight: 600; color: #8a5a00; }}
  .honor {{ background: #fff4d6; border-radius: 6px; padding: 3px 6px; margin-left: -6px; }}
  @media print {{ body {{ background: #fff; }} .page {{ margin: 0; width: auto; }} }}
</style></head><body>{body}</body></html>'''
    with open(P(cfg['sheet']), 'w', encoding='utf-8') as f:
        f.write(doc)
    with open(P(cfg['links']), 'w') as f:
        f.writelines(f"#{p['num']}  {base}#{p['code']}\n" for p in puzzles)
    print(f"wrote {cfg['sheet']} and {cfg['links']} for base {base}")


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('build')
    g = sub.add_parser('generate'); g.add_argument('--force', action='store_true')
    s = sub.add_parser('sheet'); s.add_argument('--base', required=True)
    for x in (g, s):
        x.add_argument('--set', default='', choices=[k for k in SETS if k], help='puzzle set (default: the original party set)')
    a = ap.parse_args()
    {'build': build, 'generate': lambda: generate(a.force, a.set), 'sheet': lambda: sheet(a.base, a.set)}[a.cmd]()
