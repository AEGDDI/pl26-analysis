"""Build a single self-contained HTML report from out/dash/*.json.

Run after analysis.py:   python build_report.py
Writes out/report.html, which needs no internet connection or Claude account:
send it by email or chat, and it opens in any browser.
"""
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DASH = ROOT / "out" / "dash"
OUT = ROOT / "out" / "report.html"
NAMES = ["players", "next5", "fixtures", "luck", "teams", "tests", "minutes", "checks", "info"]


def main() -> None:
    missing = [n for n in NAMES if not (DASH / f"{n}.json").exists()]
    if missing:
        sys.exit(f"Missing {', '.join(missing)} in {DASH}. Run analysis.py first.")
    data = {n: json.loads((DASH / f"{n}.json").read_text(encoding="utf-8"))["rows"] for n in NAMES}
    data["built"] = date.today().strftime("%d %B %Y").lstrip("0")
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    OUT.write_text(TEMPLATE.replace("__DATA__", payload), encoding="utf-8")
    print(f"Wrote {OUT} ({OUT.stat().st_size / 1024:.0f} KB)")


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PL 26/27 Report</title>
<style>
:root{--bg:#f7f7f4;--card:#fff;--ink:#1c1c1a;--muted:#6b6b66;--line:#e4e3de;--accent:#3b5bdb;
--pos:#2f9e44;--neg:#e03131;--bar:#4c6ef5;--bar2:#adb5bd;--heat:59,91,219}
@media (prefers-color-scheme:dark){:root{--bg:#141413;--card:#1e1e1c;--ink:#ecebe6;--muted:#a3a29c;
--line:#33332f;--accent:#91a7ff;--pos:#69db7c;--neg:#ff8787;--bar:#748ffc;--bar2:#5c5f66;--heat:145,167,255}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1100px;margin:0 auto;padding:24px 16px 64px}
h1{font-size:28px;margin:0 0 4px;letter-spacing:-.01em}
h2{font-size:20px;margin:0 0 4px}
.sub{color:var(--muted);margin:0 0 20px}
nav{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 24px}
nav a{color:var(--accent);text-decoration:none;border:1px solid var(--line);border-radius:999px;padding:3px 12px;font-size:13px;background:var(--card)}
section{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:20px;margin:0 0 20px}
.note{color:var(--muted);font-size:13px;margin:0 0 14px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin:0 0 20px}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
.kpi .l{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.04em}
.kpi .v{font-size:22px;font-weight:650;margin:2px 0}
.kpi .d{color:var(--muted);font-size:13px}
.scroll{overflow-x:auto;-webkit-overflow-scrolling:touch}
table{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums}
th,td{padding:6px 8px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}
th{font-size:12px;color:var(--muted);font-weight:600;position:sticky;top:0;background:var(--card)}
th.s{cursor:pointer;user-select:none}th.s:hover{color:var(--ink)}
td.n,th.n{text-align:right}
td.wrap{white-space:normal;min-width:220px}
.controls{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 12px;align-items:center}
.controls input,.controls select,.seg button{font:inherit;font-size:14px;color:var(--ink);background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:5px 10px}
.seg{display:inline-flex}.seg button{border-radius:0;cursor:pointer}
.seg button:first-child{border-radius:8px 0 0 8px}.seg button:last-child{border-radius:0 8px 8px 0}
.seg button.on{background:var(--accent);color:var(--card);border-color:var(--accent)}
.grid td{text-align:center;font-size:12px;padding:5px 4px;min-width:72px;border:2px solid var(--card)}
.grid td.club{text-align:left;font-size:14px;font-weight:600}
.pill{display:inline-block;font-size:11px;border-radius:999px;padding:0 8px;font-weight:600}
.pass{background:rgba(47,158,68,.15);color:var(--pos)}.fail{background:rgba(224,49,49,.15);color:var(--neg)}
.pos{color:var(--pos)}.neg{color:var(--neg)}
svg text{fill:var(--ink);font-size:12px}svg .m{fill:var(--muted)}
.two{display:grid;grid-template-columns:1fr 1fr;gap:20px}
@media (max-width:760px){.two{grid-template-columns:1fr}h1{font-size:23px}section{padding:14px}}
footer{color:var(--muted);font-size:13px}
svg{max-width:100%;height:auto}
.print-only{display:none}
@page{size:A4 landscape;margin:12mm}
@media print{
:root{--bg:#fff;--card:#fff;--ink:#1c1c1a;--muted:#5f5f5a;--line:#dcdbd5;--accent:#3b5bdb;
--pos:#2f9e44;--neg:#e03131;--bar:#4c6ef5;--bar2:#adb5bd;--heat:59,91,219}
*{-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{font-size:12px}main{max-width:none;padding:0}
nav,.controls,#pcount,.hint{display:none}
.print-only{display:block}
section{border:none;padding:0;margin:0 0 18px}
section+section{break-before:page}
.scroll{overflow:visible!important;max-height:none!important}
th{position:static}
tr,.kpi,svg{break-inside:avoid}
thead{display:table-header-group}
th,td{padding:3px 6px}
.grid td{padding:2px 4px;font-size:11px}
#ptable tbody tr:nth-child(n+61){display:none}
#next5,.two>div{break-inside:avoid}
h2,h3,.note{break-after:avoid}
}
</style>
</head>
<body>
<main>
<h1>Premier League 2026/27 analysis</h1>
<p class="sub" id="sub"></p>
<nav>
<a href="#fixtures">Fixtures</a><a href="#players">FPL players</a><a href="#luck">Luck</a>
<a href="#strength">Team strength</a><a href="#stats">Statistics</a><a href="#checks">Data checks</a>
</nav>
<div class="kpis" id="kpis"></div>

<section id="fixtures">
<h2>Next five gameweeks</h2>
<p class="note">Each club's upcoming fixtures, from an opponent-adjusted team model. <span class="hint">Hover a cell for details.</span><span class="print-only">Cells show clean-sheet chance; darker is better.</span></p>
<div class="controls"><span class="seg" id="fxMode">
<button data-m="cs" class="on">Clean-sheet chance</button><button data-m="xGF">Expected goals</button><button data-m="win">Win chance</button>
</span></div>
<div class="scroll"><table class="grid" id="fxGrid"></table></div>
<h2 style="margin-top:20px">Totals over the five gameweeks</h2>
<p class="note hint">Click a column to sort.</p>
<div class="scroll"><table id="next5"></table></div>
</section>

<section id="players">
<h2>FPL player projections</h2>
<p class="note">Projected FPL points for the next gameweek and the next five. Players with 180+ minutes. Value = projected points (5 GWs) per £m.<span class="print-only">Top 60 shown; the full list of every player is in report.html.</span></p>
<div class="controls">
<span class="seg" id="posSeg"><button data-p="" class="on">All</button><button data-p="GKP">GKP</button><button data-p="DEF">DEF</button><button data-p="MID">MID</button><button data-p="FWD">FWD</button></span>
<input id="q" type="search" placeholder="Search player or club" aria-label="Search player or club">
<select id="maxPrice" aria-label="Maximum price"></select>
</div>
<div class="scroll" style="max-height:560px;overflow-y:auto"><table id="ptable"></table></div>
<p class="note" id="pcount" style="margin-top:8px"></p>
</section>

<section id="luck">
<h2>Luck: points against expected points</h2>
<p class="note">Bars show actual league points minus expected points from xG. Clubs far to the right are likely to slow down, clubs to the left to pick up.</p>
<div id="luckChart"></div>
</section>

<section id="strength">
<h2>Team strength</h2>
<p class="note">Opponent-adjusted and pulled towards average. Attack above 1 = scores more than average; defence below 1 = concedes less.</p>
<div id="strengthChart"></div>
</section>

<section id="stats">
<h2>Statistical findings</h2>
<div class="two">
<div><div class="scroll"><table id="tests"></table></div></div>
<div id="minBlock"><h3 style="margin:0 0 4px;font-size:15px">When goals are scored</h3>
<p class="note">Goals per 15-minute window against the number expected if goals were spread evenly (stoppage time included).</p>
<div id="minChart"></div></div>
</div>
</section>

<section id="checks">
<h2>Data checks</h2>
<div class="scroll"><table id="ctable"></table></div>
</section>

<footer>Sources: the official Fantasy Premier League API (results and every player's match history, with Opta xG); Understat and the GoalSoon workbook when available. Updated automatically after each gameweek. Early-season samples are small, so every estimate here is noisy.</footer>
</main>

<script id="data" type="application/json">__DATA__</script>
<script>
(function(){
const D = JSON.parse(document.getElementById('data').textContent);
const $ = s => document.querySelector(s);
const NS = 'http://www.w3.org/2000/svg';
function el(tag, attrs, kids){
  const e = document.createElement(tag);
  for (const k in (attrs||{})) { if (k === 'text') e.textContent = attrs[k]; else if (k === 'cls') e.className = attrs[k]; else e.setAttribute(k, attrs[k]); }
  (kids||[]).forEach(c => e.appendChild(c));
  return e;
}
function sv(tag, attrs, text){
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (text != null) e.textContent = text;
  return e;
}
const f1 = v => v == null ? '—' : (+v).toFixed(1);
const f2 = v => v == null ? '—' : (+v).toFixed(2);
const pct = v => v == null ? '—' : Math.round(v * 100) + '%';
const sgn = v => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(1);

/* header + key numbers */
const evs = [...new Set(D.fixtures.map(r => r.event))].sort((a,b) => a-b);
const {last_gw: lastGw, matches: nMatches} = D.info[0];
$('#sub').textContent = `Data to gameweek ${lastGw} (${nMatches} matches) · projections for gameweeks ${evs[0]}–${evs[evs.length-1]} · built ${D.built}`;
const top = [...D.players].sort((a,b) => b.proj_next5 - a.proj_next5)[0];
const cs = [...D.next5].sort((a,b) => b.exp_clean_sheets - a.exp_clean_sheets)[0];
const luckSorted = [...D.luck].sort((a,b) => b.pts_minus_xpts - a.pts_minus_xpts);
const lucky = luckSorted[0], unlucky = luckSorted[luckSorted.length-1];
const valuePool = D.players.filter(p => p.minutes >= 450);
const val = [...valuePool].sort((a,b) => b.value - a.value)[0];
[
  ['Top projected player', top.name, `${top.club} · ${f1(top.proj_next5)} pts over 5 GWs`],
  ['Best clean-sheet outlook', cs.club, `${f2(cs.exp_clean_sheets)} expected clean sheets`],
  ['Best value', val.name, `${val.club} · £${f1(val.price)}m · ${f1(val.value)} pts per £m`],
  ['Luckiest / unluckiest', `${lucky.club} / ${unlucky.club}`, `${sgn(lucky.pts_minus_xpts)} and ${sgn(unlucky.pts_minus_xpts)} points vs expected`]
].forEach(([l,v,d]) => $('#kpis').appendChild(el('div',{cls:'kpi'},[el('div',{cls:'l',text:l}),el('div',{cls:'v',text:v}),el('div',{cls:'d',text:d})])));

/* sortable table helper */
function table(target, cols, rows, sortKey, desc){
  let key = sortKey, dir = desc ? -1 : 1;
  function render(){
    const sorted = [...rows].sort((a,b) => {
      const x = a[key], y = b[key];
      if (typeof x === 'string') return dir * x.localeCompare(y);
      return dir * ((x ?? -Infinity) - (y ?? -Infinity));
    });
    target.replaceChildren();
    const hr = el('tr');
    cols.forEach(c => {
      const th = el('th',{cls:(c.num?'n ':'') + (c.sort===false?'':'s'), text:c.label + (c.k===key ? (dir<0?' ▼':' ▲') : '')});
      if (c.title) th.title = c.title;
      if (c.sort !== false) th.onclick = () => { if (key === c.k) dir = -dir; else { key = c.k; dir = c.num ? -1 : 1; } render(); };
      hr.appendChild(th);
    });
    target.appendChild(el('thead',{},[hr]));
    const tb = el('tbody');
    sorted.forEach(r => {
      const tr = el('tr');
      cols.forEach(c => {
        const td = el('td',{cls:(c.num?'n ':'') + (c.cls ? c.cls(r) : ''), text: c.fmt ? c.fmt(r[c.k], r) : (r[c.k] ?? '')});
        tr.appendChild(td);
      });
      tb.appendChild(tr);
    });
    target.appendChild(tb);
  }
  render();
  return {set(newRows){ rows = newRows; render(); }};
}

/* fixture grid */
const clubs = [...new Set(D.fixtures.map(r => r.club))].sort();
const fxByClub = {};
D.fixtures.forEach(r => { (fxByClub[r.club] ||= {})[r.event] ||= []; fxByClub[r.club][r.event].push(r); });
let fxMode = 'cs';
function drawGrid(){
  const g = $('#fxGrid'); g.replaceChildren();
  const vals = D.fixtures.map(r => r[fxMode]);
  const lo = Math.min(...vals), hi = Math.max(...vals);
  const head = el('tr',{},[el('th',{text:'Club'})]);
  evs.forEach(e => head.appendChild(el('th',{text:'GW ' + e, style:'text-align:center'})));
  head.appendChild(el('th',{cls:'n', text:'Total'}));
  g.appendChild(el('thead',{},[head]));
  const tb = el('tbody');
  const totals = clubs.map(c => ({c, t: D.fixtures.filter(r => r.club === c).reduce((s,r) => s + r[fxMode], 0)}));
  totals.sort((a,b) => b.t - a.t).forEach(({c,t}) => {
    const tr = el('tr',{},[el('td',{cls:'club',text:c})]);
    evs.forEach(e => {
      const list = (fxByClub[c]||{})[e] || [];
      if (!list.length) { tr.appendChild(el('td',{text:'—', title:'No fixture'})); return; }
      const td = el('td');
      const v = list.reduce((s,r) => s + r[fxMode], 0) / list.length;
      const a = 0.08 + 0.72 * (hi > lo ? (v - lo) / (hi - lo) : .5);
      td.style.background = `rgba(var(--heat),${a.toFixed(2)})`;
      if (a > .62) td.style.color = '#fff';
      list.forEach((r,i) => {
        if (i) td.appendChild(el('br'));
        td.appendChild(el('div',{text:`${r.opp} (${r.ha})`, style:'font-weight:600'}));
        td.appendChild(el('div',{text: fxMode === 'xGF' ? f2(r.xGF) : pct(r[fxMode])}));
      });
      td.title = list.map(r => `${c} v ${r.opp} (${r.ha === 'H' ? 'home' : 'away'})\nExpected goals ${f2(r.xGF)} – ${f2(r.xGA)}\nWin ${pct(r.win)} · Draw ${pct(r.draw)} · Clean sheet ${pct(r.cs)}`).join('\n\n');
      tr.appendChild(td);
    });
    tr.appendChild(el('td',{cls:'n', text: fxMode === 'xGF' ? f1(t) : f2(t)}));
    tb.appendChild(tr);
  });
  g.appendChild(tb);
}
$('#fxMode').addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  fxMode = b.dataset.m;
  $('#fxMode').querySelectorAll('button').forEach(x => x.classList.toggle('on', x === b));
  drawGrid();
});
drawGrid();
table($('#next5'), [
  {k:'club', label:'Club'},
  {k:'exp_goals_for', label:'Exp. goals for', num:true, fmt:f1},
  {k:'exp_goals_against', label:'Exp. goals against', num:true, fmt:f1},
  {k:'exp_clean_sheets', label:'Exp. clean sheets', num:true, fmt:f2},
  {k:'exp_wins', label:'Exp. wins', num:true, fmt:f2}
], D.next5, 'exp_clean_sheets', true);

/* players */
const STATUS = {a:'', d:'Doubtful', i:'Injured', s:'Suspended', u:'Unavailable', n:'Not in squad'};
const prices = [...new Set(D.players.map(p => Math.ceil(p.price)))].sort((a,b) => a-b);
const mp = $('#maxPrice');
mp.appendChild(el('option',{value:'', text:'Any price'}));
prices.forEach(p => mp.appendChild(el('option',{value:p, text:'Up to £' + p + 'm'})));
const pt = table($('#ptable'), [
  {k:'name', label:'Player'},
  {k:'pos', label:'Pos'},
  {k:'club', label:'Club'},
  {k:'price', label:'Price', num:true, fmt:v => '£' + f1(v) + 'm'},
  {k:'selected_by_percent', label:'Owned', num:true, fmt:v => f1(v) + '%'},
  {k:'minutes', label:'Mins', num:true},
  {k:'goals_scored', label:'G', num:true, title:'Goals'},
  {k:'expected_goals', label:'xG', num:true, fmt:f2},
  {k:'assists', label:'A', num:true, title:'Assists'},
  {k:'expected_assists', label:'xA', num:true, fmt:f2},
  {k:'proj_next_gw', label:'Next GW', num:true, fmt:f1},
  {k:'proj_next5', label:'Next 5', num:true, fmt:f1},
  {k:'value', label:'Value', num:true, fmt:f2, title:'Projected points over 5 GWs per £m'},
  {k:'status', label:'Status', fmt:(v,r) => STATUS[v] ?? v, cls:r => r.status === 'a' ? '' : 'neg'}
], D.players, 'proj_next5', true);
let pos = '';
function filterPlayers(){
  const q = $('#q').value.trim().toLowerCase(), max = +mp.value || Infinity;
  const rows = D.players.filter(p => (!pos || p.pos === pos) && p.price <= max && (!q || (p.name + ' ' + p.club).toLowerCase().includes(q)));
  pt.set(rows);
  $('#pcount').textContent = `${rows.length} of ${D.players.length} players`;
}
$('#posSeg').addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  pos = b.dataset.p;
  $('#posSeg').querySelectorAll('button').forEach(x => x.classList.toggle('on', x === b));
  filterPlayers();
});
$('#q').addEventListener('input', filterPlayers);
mp.addEventListener('change', filterPlayers);
filterPlayers();

/* horizontal bar chart (diverging) */
function hbar(target, rows, labelKey, valueKey, opts){
  const draw = () => {
    const W = Math.max(300, target.clientWidth), rowH = 22, labW = Math.min(130, W * .32), pad = 44;
    const H = rows.length * rowH + 24;
    const vals = rows.map(r => r[valueKey]);
    const base = opts.base ?? 0;
    const lo = Math.min(base, ...vals), hi = Math.max(base, ...vals);
    const left = labW + 6 + (lo < base ? pad : 0);
    const x = v => left + (v - lo) / (hi - lo || 1) * (W - left - pad);
    const s = sv('svg',{width:W, height:H, viewBox:`0 0 ${W} ${H}`, role:'img', 'aria-label':opts.aria});
    s.appendChild(sv('line',{x1:x(base), x2:x(base), y1:0, y2:H-18, stroke:'var(--muted)', 'stroke-width':1}));
    rows.forEach((r,i) => {
      const y = i * rowH, v = r[valueKey];
      s.appendChild(sv('text',{x:labW, y:y+15, 'text-anchor':'end'}, r[labelKey]));
      const bar = sv('rect',{x:Math.min(x(v), x(base)), y:y+4, width:Math.max(1, Math.abs(x(v)-x(base))), height:rowH-8, rx:2,
        fill: v >= base ? opts.posColor : opts.negColor});
      bar.appendChild(sv('title',{}, opts.tip(r)));
      s.appendChild(bar);
      s.appendChild(sv('text',{x: v >= base ? x(v)+4 : x(v)-4, y:y+15, 'text-anchor': v >= base ? 'start' : 'end', class:'m'}, opts.fmt(v)));
    });
    s.appendChild(sv('text',{x:x(base), y:H-4, 'text-anchor':'middle', class:'m'}, opts.baseLabel));
    target.replaceChildren(s);
  };
  draw();
  let t; addEventListener('resize', () => { clearTimeout(t); t = setTimeout(draw, 120); });
}
hbar($('#luckChart'), luckSorted, 'club', 'pts_minus_xpts', {
  aria:'Points minus expected points by club', base:0, baseLabel:'as expected',
  posColor:'var(--pos)', negColor:'var(--neg)', fmt:sgn,
  tip:r => `${r.club}: ${r.pts} points, ${f1(r.xpts)} expected (${sgn(r.pts_minus_xpts)})\nGoal difference ${sgn(r.gd)} · xG difference ${sgn(r.xgd)}\nShooting % + save %: ${f1(r.pdo)}`
});
hbar($('#strengthChart'), [...D.teams].sort((a,b) => b.net - a.net), 'club', 'net', {
  aria:'Net team strength', base:0, baseLabel:'average',
  posColor:'var(--bar)', negColor:'var(--bar2)', fmt:v => (v>0?'+':'') + v.toFixed(2),
  tip:r => `${r.club}: net strength ${r.net.toFixed(2)}\nAttack ${r.attack.toFixed(2)} · Defence ${r.defence.toFixed(2)}`
});

/* tests */
table($('#tests'), [
  {k:'test', label:'Finding', cls:() => 'wrap', sort:false},
  {k:'estimate', label:'Estimate', num:true, sort:false, fmt:v => v == null ? '—' : (Math.abs(v) >= 10 ? Math.round(v) : (+v).toFixed(2))},
  {k:'p', label:'p-value', num:true, sort:false, fmt:v => v == null ? '—' : (+v).toFixed(3)}
], D.tests, 'id', false);

/* goal timing (needs the optional workbook's event data) */
(function(){
  const t = $('#minChart');
  if (!D.minutes.length) { $('#minBlock').remove(); return; }
  const draw = () => {
    const W = Math.max(280, t.clientWidth), H = 220, padL = 30, padB = 26;
    const max = Math.max(...D.minutes.flatMap(r => [r.goals, r.expected])) * 1.1;
    const bw = (W - padL) / D.minutes.length;
    const y = v => (H - padB) - v / max * (H - padB - 10);
    const s = sv('svg',{width:W, height:H, viewBox:`0 0 ${W} ${H}`, role:'img', 'aria-label':'Goals by match period against expected'});
    [0, 20, 40, 60].filter(v => v < max).forEach(v => {
      s.appendChild(sv('line',{x1:padL, x2:W, y1:y(v), y2:y(v), stroke:'var(--line)'}));
      s.appendChild(sv('text',{x:padL-4, y:y(v)+4, 'text-anchor':'end', class:'m'}, v));
    });
    D.minutes.forEach((r,i) => {
      const x0 = padL + i * bw;
      const b = sv('rect',{x:x0 + bw*.15, y:y(r.goals), width:bw*.7, height:(H-padB) - y(r.goals), rx:2, fill:'var(--bar)'});
      b.appendChild(sv('title',{}, `${r.bin} min: ${r.goals} goals (${f1(r.expected)} expected)`));
      s.appendChild(b);
      s.appendChild(sv('line',{x1:x0 + bw*.08, x2:x0 + bw*.92, y1:y(r.expected), y2:y(r.expected), stroke:'var(--ink)', 'stroke-width':2, 'stroke-dasharray':'4 3'}));
      s.appendChild(sv('text',{x:x0 + bw/2, y:H-8, 'text-anchor':'middle', class:'m'}, r.bin));
    });
    t.replaceChildren(s);
    t.appendChild(el('p',{cls:'note', text:'Bars: actual goals. Dashed line: expected if spread evenly.', style:'margin:4px 0 0'}));
  };
  draw();
  let tm; addEventListener('resize', () => { clearTimeout(tm); tm = setTimeout(draw, 120); });
})();

/* checks */
const ct = $('#ctable');
ct.appendChild(el('thead',{},[el('tr',{},['Area','Check','Result','Detail'].map(h => el('th',{text:h})))]));
const cb = el('tbody');
D.checks.forEach(r => cb.appendChild(el('tr',{},[
  el('td',{text:r.area}), el('td',{cls:'wrap', text:r.check}),
  el('td',{},[el('span',{cls:'pill ' + (r.status === 'pass' ? 'pass' : 'fail'), text:r.status})]),
  el('td',{cls:'wrap', text:r.detail})
])));
ct.appendChild(cb);
})();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
