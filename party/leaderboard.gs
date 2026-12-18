// K & K's Fence Loop Puzzle: leaderboard backend.
//
// Setup (once, on your PERSONAL Google account):
//   1. Create a new Google Sheet.
//   2. Extensions → Apps Script. Delete what's there, paste this whole file, and save.
//   3. Deploy → New deployment → type "Web app".
//      Execute as: Me.  Who has access: Anyone.  → Deploy, then authorize.
//   4. Copy the Web app URL (ends in /exec) into LB_URL in party/template.html.
//
// Each posted time becomes one row in the "Scores" tab. Delete a row to remove that entry.
// If you edit this script later, use Deploy → Manage deployments → Edit → New version
// so the URL stays the same.

const SHEET = 'Scores';
const BOARD_RE = /^(p([1-9]|1[0-9]|20)|ph([1-9]|10)|free-(5|7|10)-(easy|normal|hard))$/;
const DAY = 86400000;

function sheet_() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  let sh = ss.getSheetByName(SHEET);
  if (!sh) {
    sh = ss.insertSheet(SHEET);
    sh.appendRow(['Board', 'Name', 'Time (ms)', 'Time', 'Solved at', 'Received at']);
    sh.setFrozenRows(1);
  }
  return sh;
}

function json_(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}

function fmt_(ms) {
  const s = Math.floor(ms / 1000), h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60;
  return (h ? h + ':' + String(m).padStart(2, '0') : String(m)) + ':' + String(s % 60).padStart(2, '0');
}

// GET ?board=p15 → { ok, scores: [{ name, ms, at }] }
function doGet(e) {
  const board = String((e.parameter || {}).board || '');
  if (!BOARD_RE.test(board)) return json_({ ok: false, error: 'bad board' });
  const rows = sheet_().getDataRange().getValues().slice(1);
  const scores = [];
  for (const r of rows) {
    if (r[0] !== board || r[1] === '' || !(Number(r[2]) > 0)) continue;
    const at = r[4] instanceof Date ? r[4].getTime() : Date.parse(r[4]);
    scores.push({ name: String(r[1]), ms: Number(r[2]), at: at || 0 });
  }
  return json_({ ok: true, scores: scores });
}

// POST {"board":"p15","name":"Ana","ms":123456,"at":1766620800000}
function doPost(e) {
  let d;
  try { d = JSON.parse(e.postData.contents); } catch (_) { return json_({ ok: false, error: 'bad json' }); }
  const board = String(d.board || '');
  const name = String(d.name || '').replace(/\s+/g, ' ').trim().slice(0, 20);
  const ms = Math.round(Number(d.ms));
  if (!BOARD_RE.test(board) || !name || !(ms >= 1000 && ms <= DAY)) return json_({ ok: false, error: 'bad entry' });
  const now = Date.now(), at = Number(d.at);
  const solvedAt = new Date(at > now - 2 * DAY && at <= now + 60000 ? at : now);
  const lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    // the leading ' stores text as typed (so "=SUM(…)", "1/2" or "1:23" don't turn into formulas, dates or times)
    sheet_().appendRow([board, "'" + name, ms, "'" + fmt_(ms), solvedAt, new Date(now)]);
  } finally {
    lock.releaseLock();
  }
  return json_({ ok: true });
}
