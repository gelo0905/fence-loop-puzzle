#!/usr/bin/env python3
"""Christmas-party Fence Loop Puzzle kit.

  python3 make_party.py build                 # assemble ../index.html from template + engine + codec
  python3 make_party.py generate [--force]    # create the 20 fixed puzzles -> puzzles.json
  python3 make_party.py sheet --base URL      # printable QR sheet -> qr-sheet.html (needs .venv with segno)

Puzzles are generated once and kept in puzzles.json, so the printed QR codes never change
unless you run `generate --force`.
"""
import argparse, html, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
P = lambda *a: os.path.join(HERE, *a)
LINEUP = ([(5, 'easy')] * 3 + [(7, 'easy')] * 6 + [(7, 'normal')] * 5 +
          [(7, 'hard')] * 5 + [(10, 'normal')] * 1)
DIFF = {'easy': 'Easy', 'normal': 'Normal', 'hard': 'Hard'}


def prize_tag(size, diff):  # keep in sync with prizeFor() in template.html
    if size == 5:
        return 'Practice board (no prize)'
    if size == 7 and diff == 'easy':
        return 'Prize: $5.00'
    if size == 7:
        return 'Prize: a chance to win $50.00'
    return 'Prize: $20.00, plus a chance at $50.00'


def read(name):
    with open(P(name), encoding='utf-8') as f:
        return f.read()


def engine_js():
    return read('engine.js') + read('codec.js')


def build():
    out = read('template.html').replace('/*@@ENGINE@@*/', engine_js())
    with open(P('..', 'index.html'), 'w', encoding='utf-8') as f:
        f.write(out)
    print('wrote index.html')


def generate(force):
    if os.path.exists(P('puzzles.json')) and not force:
        sys.exit('puzzles.json already exists (printed QR codes depend on it). Use --force to replace.')
    script = '(function(){' + engine_js() + '''
      const lineup = %s, out = [], seen = new Set();
      lineup.forEach(([N, diff], i) => {
        for (;;) {
          const P = makePuzzle(N, diff);
          const key = P.clues.join(',') + '|' + Array.from(P.sol).join('');
          if (seen.has(key)) continue;
          if (countSolutions(P.T, P.clues, 2, 1e7) !== 1) continue;   // full, uncapped uniqueness proof
          seen.add(key);
          const code = encodePuzzle(i + 1, diff, P);
          const back = decodePuzzle(code);                             // round-trip check
          if (!back || back.clues.join() !== P.clues.join() || Array.from(back.sol).join('') !== Array.from(P.sol).join(''))
            throw new Error('codec round-trip failed for #' + (i + 1));
          out.push({ num: i + 1, size: N, diff, clues: P.clues.filter(k => k >= 0).length, code });
          break;
        }
      });
      return JSON.stringify(out, null, 1);
    })()''' % json.dumps(LINEUP)
    with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False) as f:
        f.write(script)
    try:
        res = subprocess.run(['osascript', '-l', 'JavaScript', f.name], capture_output=True, text=True, timeout=900)
    finally:
        os.unlink(f.name)
    if res.returncode:
        sys.exit(res.stderr)
    puzzles = json.loads(res.stdout)
    with open(P('puzzles.json'), 'w') as f:
        json.dump(puzzles, f, indent=1)
    for p in puzzles:
        print(f"#{p['num']:>2}  {p['size']}x{p['size']} {p['diff']:<6}  {p['clues']} clues")


def sheet(base):
    import segno
    base = base.split('#')[0]
    puzzles = json.load(open(P('puzzles.json')))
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
          <div class="prize">🎁 {html.escape(prize_tag(p['size'], p['diff']))}</div>
          <div class="scan">📱 Scan to play</div>
        </div>
      </div>''')
    pages = [cards[i:i + 10] for i in range(0, len(cards), 10)]
    body = ''.join(f'<section class="page"><h1>🎄 Fence Loop Puzzle <small>· puzzles {i*10+1}–{i*10+len(pg)}</small></h1>'
                   f'<div class="grid">{"".join(pg)}</div>'
                   f'<p class="rules">Draw one closed loop along the dotted grid. Each number = how many of its 4 sides are fence. '
                   f'Only the first player to solve each board wins it, so show your phone to the host as soon as you finish!</p></section>' for i, pg in enumerate(pages))
    doc = f'''<!DOCTYPE html><html><head><meta charset="utf-8"><title>Fence Loop Puzzle — party QR codes</title>
<style>
  @page {{ size: letter; margin: 0.45in; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: system-ui, -apple-system, sans-serif; color: #14201a; background: #eee; }}
  .page {{ background: #fff; width: 7.6in; margin: 20px auto; padding: 0.1in; page-break-after: always; }}
  .page:last-child {{ page-break-after: auto; }}
  h1 {{ font-size: 22px; margin: 0 0 10px; text-align: center; }}
  h1 small {{ font-weight: 400; color: #666; font-size: 15px; }}
  .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 0; }}
  .card {{ display: flex; align-items: center; gap: 14px; padding: 10px 14px; border: 1.5px dashed #b9b9b9; height: 1.82in; }}
  .card img {{ width: 1.55in; height: 1.55in; image-rendering: pixelated; }}
  .num {{ font-size: 46px; font-weight: 800; color: #b3261e; line-height: 1; }}
  .kind {{ font-size: 17px; font-weight: 600; margin-top: 6px; }}
  .prize {{ font-size: 14px; font-weight: 600; color: #8a5a00; margin-top: 6px; }}
  .scan {{ font-size: 13px; color: #555; margin-top: 6px; }}
  .rules {{ text-align: center; font-size: 13px; color: #444; margin: 10px 0 0; }}
  @media print {{ body {{ background: #fff; }} .page {{ margin: 0; width: auto; }} }}
</style></head><body>{body}</body></html>'''
    with open(P('qr-sheet.html'), 'w', encoding='utf-8') as f:
        f.write(doc)
    with open(P('links.txt'), 'w') as f:
        f.writelines(f"#{p['num']}  {base}#{p['code']}\n" for p in puzzles)
    print(f'wrote qr-sheet.html and links.txt for base {base}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('build')
    g = sub.add_parser('generate'); g.add_argument('--force', action='store_true')
    s = sub.add_parser('sheet'); s.add_argument('--base', required=True)
    a = ap.parse_args()
    {'build': build, 'generate': lambda: generate(a.force), 'sheet': lambda: sheet(a.base)}[a.cmd]()
