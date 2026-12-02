# Adds EPA play grades to the Turkey Bowl site (Jack 12-02). Written against the live site of 12-02 (the Mac's code).
#   * player card: OFF / DEF / TOTAL EPA per play, season totals or per game (follows Total / Avg), grade chips,
#     and an EPA column in the game log                                                   -> index.html
#   * Stats page: an EPA column group (players) and EPA + Success% for and against (teams)       -> film.js
#   * Film Room: down & distance + EPA on every play (and the filtered player's share)            -> film.js
#   EPA for people is per game / season total, never per play (Jack 12-02: who is on the field isn't charted).
#   * Stats page tables fit the screen (sideways scrollbar always visible, header + names stay put) and get
#     jump buttons for each column group (Jack 12-02: "move the stats page left to right without scrolling down")
#                                                                                         -> film.js + film.css
# Usage (in the site folder):  python3 tools/epa_site_patch.py [site folder]
# Every edit checks that the code it hooks into is exactly where it expects; if not it stops and changes nothing.
import io, os, sys

root = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
raw = {n: io.open(os.path.join(root, n), encoding='utf-8', newline='').read() for n in ('index.html', 'film.js', 'film.css')}
CR, LF = chr(13), chr(10)
crlf = {n: CR + LF in t for n, t in raw.items()}   # keep each file's own line endings
files = {n: t.replace(CR + LF, LF) for n, t in raw.items()}
if 'epa.js' in files['index.html'] or 'seasonTable(' in files['film.js']:
    sys.exit('Already patched - nothing to do.')

def rep(name, a, b):
    s = files[name]
    if s.count(a) != 1:
        sys.exit(f'STOPPED, nothing written: {name} has changed where this patch hooks in ({s.count(a)} matches for: {a[:70]!r})')
    files[name] = s.replace(a, b)

# ======================= index.html: player card =======================
H = 'index.html'
rep(H, '<script src="film.js"></script>\n', '<script src="film.js"></script>\n<script src="epa.js"></script>\n')
i = files[H].index('</style>')
files[H] = files[H][:i] + '  .glog th.epc{color:var(--accent)} .glog td.epc{font-weight:700;color:var(--ink)}\n' + files[H][i:]

rep(H, '''// Make any element open the card for a player''', '''// ===== Play grades (EPA) on the player card (Jack 12-02) — model + notes in epa.js / EPA_NOTES.md =====
// Per play: offense, defense, total. The game log's Total / Avg switch also flips the second row between
// season totals and per-game averages. Position grades: QB (as passer), Receiver and Defense, each on its own scale.
const sgnE = (v, d = 2) => v == null ? "—" : (v > 0 ? "+" : "") + v.toFixed(d);
const epaTone = v => v == null ? "" : v > 0.005 ? "color:#5fd68f" : v < -0.005 ? "color:#ef6b5f" : "";
function epaSectionHTML(name, season){
  if (typeof EPA === "undefined" || typeof FD === "undefined") return "";
  const ids = FD.games.filter(g => g.season === season).map(g => g.id);
  const r = EPA.playerSeason(name, ids, typeof otHost === "function" ? otHost : null);   // OT counts with its game
  if (!r.plays) return "";
  const avg = PC.mode === "avg", row2 = avg ? r.perGame : r.total, d2 = avg ? 2 : 1;
  const tile = (k, v, tip, d = 2) => `<div class="tile" title="${tip}"><div class="k">${k}</div><div class="v" style="${epaTone(v)}">${sgnE(v, d)}</div></div>`;
  const R = EPA_CFG.ROLES, gr = r.grades;
  const chips = ["pass", "recv", "def"].filter(k => gr[k] && gr[k].n).map(k => {
    const x = gr[k], ok = x.qualified && x.grade != null;
    const col = !ok ? "var(--muted)" : x.grade >= 75 ? "#5fd68f" : x.grade >= 60 ? "#9be37a" : x.grade >= 45 ? "var(--ink)" : "#ef6b5f";
    return `<span title="${ok ? `${R[k].label} grade vs. the other ${x.peers} ${R[k].label === "QB" ? "QBs" : R[k].label === "Defense" ? "defenders" : "receivers"} (60 = average) · ${sgnE(x.perGame)} EPA per game · ${x.games} games · ${Math.round(x.succ)}% success` : `Needs ${R[k].minGames}+ games and ${R[k].min}+ plays to get a ${R[k].label} grade (${x.games} games, ${x.n} plays so far)`}" style="display:inline-flex;align-items:center;gap:6px;padding:4px 9px;border:1px solid var(--line);border-radius:999px;font:700 12px Inter,sans-serif">${R[k].label} <b style="color:${col};font-size:14px">${ok ? Math.round(x.grade) : "—"}</b><span style="color:var(--muted);font-weight:600">${x.games} gm</span></span>`;
  }).join("");
  const ov = gr.overall, ovOk = ov && ov.qualified && ov.grade != null;
  const ovCol = !ovOk ? "var(--muted)" : ov.grade >= 75 ? "#5fd68f" : ov.grade >= 60 ? "#9be37a" : ov.grade >= 45 ? "var(--ink)" : "#ef6b5f";
  const roleName = {pass: "QB", recv: "receiver", def: "defense"};
  const ovChip = ov ? `<span title="${ovOk ? `Overall grade: his position grades blended by how many plays he had at each (${ov.mix.map(([k, pc]) => pc + "% " + roleName[k]).join(", ")})` : "Needs a graded position (2+ games and enough plays) first"}" style="display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border:1px solid ${ovOk ? ovCol : "var(--line)"};border-radius:999px;font:800 12px Inter,sans-serif">Overall <b style="color:${ovCol};font-size:15px">${ovOk ? Math.round(ov.grade) : "—"}</b></span>` : "";
  return `
    <div class="pc-row"><span class="sec-t">Play grades (EPA) · ${season} · ${r.games} games · ${avg ? "per game" : "season total"}</span></div>
    <div class="tiles">
      ${tile(avg ? "OFF EPA / GM" : "OFF EPA", row2.off, avg ? "Offensive EPA per game played" : "Season total offensive EPA", d2)}
      ${tile(avg ? "DEF EPA / GM" : "DEF EPA", row2.def, avg ? "Defensive EPA per game played" : "Season total defensive EPA", d2)}
      ${tile(avg ? "TOTAL EPA / GM" : "TOTAL EPA", row2.tot, avg ? `Total EPA per game played (${r.games} games)` : "Season total EPA, offense + defense", d2)}
    </div>
    ${chips ? `<div style="display:flex;flex-wrap:wrap;gap:6px;margin:2px 0 6px">${ovChip}${chips}</div>` : ""}
    <div class="foot-note" style="margin-top:0">EPA = points added vs. what the down, distance and field spot were worth, so first downs, TDs and big plays count more than empty yards, and turnovers cost a lot. Graded against the matchup (who was covering / who was targeted). Grades: EPA per game at each position, each on its own scale, 60 = average; Overall blends them by plays at each. Use the game log's Total / Avg switch for season totals or per game.</div>`;
}

// Make any element open the card for a player''')

rep(H, '''      <div class="tile"><div class="k">Best GM</div><div class="v">${n ? fmt(best) : "—"}</div></div>
    </div>
    <div class="pc-row">''', '''      <div class="tile"><div class="k">Best GM</div><div class="v">${n ? fmt(best) : "—"}</div></div>
    </div>
    ${epaSectionHTML(p.name, PC.season)}
    <div class="pc-row">''')

rep(H, '''<th class="fp">FPTS</th>`;''', '''<th class="fp">FPTS</th><th class="epc" title="Expected Points Added in this game (${side === "off" ? "offense" : "defense"}), matchup-adjusted">EPA</th>`;''')
rep(H, '''  const hasFilm = games.some(g => g.film || g.gameId);''', '''  const hasFilm = games.some(g => g.film || g.gameId);
  // a game's row includes its overtime (charted as its own game, folded in like the other stats)
  const epaG = games.map(g => { if (typeof EPA === "undefined" || !g.gameId) return null;
    const gids = [g.gameId, ...FD.games.filter(x => typeof otHost === "function" && otHost(x.id) === g.gameId).map(x => x.id)];
    let v = 0, any = false; gids.forEach(id => { const e = EPA.playerGame(p.name, id)[side]; if (e.n || e.epa) { v += e.epa; any = true; } });
    return any ? v : null; });
  const epaN = epaG.filter(v => v != null).length, epaSum = epaG.reduce((a, v) => a + (v || 0), 0);''')
rep(H, '''>${fmt(pts[i])}</span></td>`;''', '''>${fmt(pts[i])}</span></td><td class="epc" style="${epaTone(epaG[i])}">${sgnE(epaG[i], 1)}</td>`;''')
rep(H, '''>${fmt(totalPts/n)}</span></td>`;
  } else html += `<td class="fp">${fmt(totalPts)}</td>`;''', '''>${fmt(totalPts/n)}</span></td><td class="epc">${epaN ? sgnE(epaSum / epaN, 1) : "—"}</td>`;
  } else html += `<td class="fp">${fmt(totalPts)}</td><td class="epc">${epaN ? sgnE(epaSum, 1) : "—"}</td>`;''')

# ======================= film.js: Stats page =======================
F = 'film.js'
# player table: EPA column group right after Fantasy
rep(F, '''["dfpts","Def FPTS","Fantasy",1],''', '''["dfpts","Def FPTS","Fantasy",1],
  ["epa","EPA","EPA",1],["oepa","Off EPA","EPA",1],["depa","Def EPA","EPA",1],["esucc","Success%","EPA",0],["ovg","Overall","EPA",0],["qbg","QB grade","EPA",0],["recg","Rec grade","EPA",0],["defg","Def grade","EPA",0],''')
rep(F, '''const ST_PART = [''', '''// EPA columns (Jack 12-02, model in epa.js): EPA / Off EPA / Def EPA follow Per game / Totals (never per play:
// who is on the field isn't charted); Success% and grades are the same in both views. Grades: each position on its own scale, 60 = average, "–" = not enough plays.
ST_RATE.push("esucc", "ovg", "qbg", "recg", "defg"); ST_PCT.push("esucc");
const ST_EPA = ["epa", "oepa", "depa"], ST_GRADE = ["ovg", "qbg", "recg", "defg"];
const ST_PART = [''')
rep(F, '''  const avg = SSF.mode === "avg";
  const P = [...by.values()]''', '''  if (typeof EPA !== "undefined") {   // EPA play grades for everyone in the table (recomputed whenever a play changes)
    const E = EPA.seasonTable(ids, typeof otHost === "function" ? otHost : null);
    by.forEach(a => { const r = E[a.name]; if (!r) return;
      a.epa = r.total.tot; a.oepa = r.total.off; a.depa = r.total.def;
      a.esucc = r.success || 0;
      const G = k => r.grades[k] && r.grades[k].qualified && r.grades[k].grade != null ? r.grades[k].grade : 0;
      a.qbg = G("pass"); a.recg = G("recv"); a.defg = G("def");
      a.ovg = r.grades.overall && r.grades.overall.qualified ? r.grades.overall.grade : 0; });
  }
  const avg = SSF.mode === "avg";
  const P = [...by.values()]''')
rep(F, '''  const fmt = (k, v, dec) => ST_PCT.includes(k) ?''', '''  const fmt = (k, v, dec) => ST_GRADE.includes(k) ? (v ? String(Math.round(v)) : "–") : ST_EPA.includes(k) ? (v ? (v > 0 ? "+" : "") + v.toFixed(ST_RATE.includes(k) ? 2 : 1) : "–") : ST_PCT.includes(k) ?''')
rep(F, '''<td class="${SSF.sort===k?"on":""}${p[k] ? "" : " z"}">''', '''<td class="${SSF.sort===k?"on":""}${p[k] ? "" : " z"}${ST_EPA.includes(k) && p[k] ? (p[k] > 0 ? " ep-pos" : " ep-neg") : ""}">''')
rep(F, '''"Allowed" (closest defender) is the roughest stat.</p>''', '''"Allowed" (closest defender) is the roughest stat. EPA = points added vs. what the down, distance and field spot were worth (first downs, TDs and big plays count more than empty yards; turnovers cost a lot), graded against the matchup; Success% = plays that gained enough for the down; grades = EPA per game at each position, each on its own scale (60 = average); Overall blends a player's position grades by how many plays he had at each.</p>''')
# EPA Leaders (Jack 12-02): top 5 cards above the players table; follow the page's filters and Per game / Totals
rep(F, '''  const byFpts = P.slice().sort((x, y) => y.fpts - x.fpts);
  box.innerHTML = `
    <div class="ss-wrap"><table class="ss-t st-sort"><thead>''', '''  const byFpts = P.slice().sort((x, y) => y.fpts - x.fpts);
  box.innerHTML = `${epaLeadersHTML(P, avg)}
    <div class="ss-wrap"><table class="ss-t st-sort"><thead>''')
rep(F, '''// "at least N of a stat" filter''', '''// EPA Leaders (Jack 12-02): top 5 per board. EPA boards follow Per game / Totals; grade boards only list
// players with a grade (enough games and plays). Uses the same filtered players as the table below.
function epaLeadersHTML(P, avg){
  if (typeof EPA === "undefined" || !P.some(p => p.epa || p.oepa || p.depa)) return "";
  const sg = v => (v > 0 ? "+" : "") + v.toFixed(1);
  const boards = [
    ["epa", avg ? "Total EPA / game" : "Total EPA", sg], ["oepa", avg ? "Offense EPA / game" : "Offense EPA", sg], ["depa", avg ? "Defense EPA / game" : "Defense EPA", sg],
    ["ovg", "Overall grade", v => String(Math.round(v))], ["qbg", "QB grade", v => String(Math.round(v))],
    ["recg", "Receiver grade", v => String(Math.round(v))], ["defg", "Defense grade", v => String(Math.round(v))]];
  const card = ([k, title, f]) => { const top = P.filter(p => ST_GRADE.includes(k) ? p[k] > 0 : p[k] != null && (p.epa || p.oepa || p.depa)).sort((a, b) => b[k] - a[k]).slice(0, 5);
    return `<div class="epa-lb"><h3>${esc(title)}</h3>${top.length ? top.map((p, i) => `<div class="lb-r"><span class="rk">${i + 1}</span><span class="nm"><a class="pcard" data-n="${esc(p.name)}">${esc(p.name)}</a> <small>${esc(p.team)}</small></span><b class="${ST_GRADE.includes(k) ? "" : p[k] > 0 ? "ep-pos" : p[k] < 0 ? "ep-neg" : ""}">${f(p[k])}</b></div>`).join("") : `<div class="na">Nobody qualifies yet</div>`}</div>`; };
  return `<h2 class="round-h">EPA Leaders</h2><div class="epa-lbs">${boards.map(card).join("")}</div>
    <p class="ss-note" style="margin:6px 0 14px">${avg ? "Per game" : "Season totals"} · follows the filters above · grades: 60 = average for that position, Overall blends a player's position grades by plays at each.</p>
    <h2 class="round-h">All stats</h2>`;
}
// "at least N of a stat" filter''')

# teams: EPA (per game / total) and Success% for and against
rep(F, '''["ptd","Pass TD","Offense",1,"g"],''', '''["epag","EPA","Offense",1,"g"],["succ","Success%","Offense",0,"p"],["ptd","Pass TD","Offense",1,"g"],''')
rep(F, '''["cmppa","Cmp% alw","Defense",0,"p"],''', '''["cmppa","Cmp% alw","Defense",0,"p"],["epaga","EPA alw","Defense",1,"g"],["succa","Success% alw","Defense",0,"p"],''')
rep(F, '''      cur.n++; A.drvPlays++; A.plays++; D.playsA++;''', '''      cur.n++; A.drvPlays++; A.plays++; D.playsA++;
      const ge = typeof EPA !== "undefined" ? EPA.grade(p) : null;   // raw play EPA for team offense / defense (per game / total)
      if (ge) { A.eS = (A.eS || 0) + ge.epa; A.eN = (A.eN || 0) + 1; A.eOk = (A.eOk || 0) + (ge.success ? 1 : 0);
        D.eSa = (D.eSa || 0) + ge.epa; D.eNa = (D.eNa || 0) + 1; D.eOka = (D.eOka || 0) + (ge.success ? 1 : 0); }''')
rep(F, '''      tdda: t.drvA ? 100 * t.tdDrvA / t.drvA : 0, to: t.dint - t.ints}; });''', '''      tdda: t.drvA ? 100 * t.tdDrvA / t.drvA : 0, to: t.dint - t.ints,
      epag: t.eS || 0, epaga: t.eSa || 0, succ: t.eN ? 100 * t.eOk / t.eN : 0, succa: t.eNa ? 100 * t.eOka / t.eNa : 0}; });''')
rep(F, '''(c[0] === "diff" || c[0] === "to") && v > 0''', '''(c[0] === "diff" || c[0] === "to" || c[0] === "epag" || c[0] === "epaga") && v > 0''')
rep(F, '''/^(opp|yda|pyda|ryda|ypa_|cmppa|tda|tdda|ints|drop|l)$/''', '''/^(opp|yda|pyda|ryda|ypa_|cmppa|tda|tdda|ints|drop|l|epaga|succa)$/''')
# scrolling: tables fit the screen + jump buttons
rep(F, '''// "at least N of a stat" filter''', '''// Stats tables (Jack 12-02): each table scrolls inside the screen, so the sideways scrollbar is always in view
// (header row + player names stay put), and a row of buttons jumps to each column group or one screen left/right.
function ssScrollable(box){
  box.querySelectorAll(".ss-wrap").forEach(wrap => {
    const grp = wrap.querySelector("thead tr.grp"), last = wrap.querySelector("thead tr:last-child");
    if (grp && last && grp !== last) last.querySelectorAll("th").forEach(th => th.style.top = grp.offsetHeight + "px");
    if (!grp || wrap.previousElementSibling?.classList.contains("ss-jump")) return;
    const heads = [...last.children], stops = []; let col = 0;
    [...grp.children].forEach(th => { const n = +th.getAttribute("colspan") || 1, label = th.textContent.trim(); if (label) stops.push([label, heads[col]]); col += n; });
    const nav = document.createElement("div"); nav.className = "ss-jump";
    nav.innerHTML = `<button data-d="-1" title="Scroll left">◀</button>${stops.map(([l], i) => `<button data-i="${i}">${esc(l)}</button>`).join("")}<button data-d="1" title="Scroll right">▶</button>`;
    const pinned = () => [...last.children].filter(th => getComputedStyle(th).position === "sticky" && getComputedStyle(th).left !== "auto").reduce((w, th) => w + th.offsetWidth, 0);
    nav.onclick = e => { const b = e.target.closest("button"); if (!b) return;
      if (b.dataset.d) wrap.scrollBy({left: +b.dataset.d * wrap.clientWidth * 0.7, behavior: "smooth"});
      else { const th = stops[+b.dataset.i][1], dx = th.getBoundingClientRect().left - wrap.getBoundingClientRect().left - pinned() - 4;
        wrap.scrollTo({left: Math.max(0, wrap.scrollLeft + dx), behavior: "smooth"}); } };
    wrap.before(nav);
  });
}
// "at least N of a stat" filter''')
rep(F, '''  box.querySelectorAll("a.pcard").forEach(el => el.onclick = () => { if (typeof openCard === "function") openCard(el.dataset.n); });''', '''  ssScrollable(box);
  box.querySelectorAll("a.pcard").forEach(el => el.onclick = () => { if (typeof openCard === "function") openCard(el.dataset.n); });''')
rep(F, '''  box.querySelectorAll("thead tr:last-child th").forEach(th => th.onclick = () => {
    const k = th.dataset.k; if (SSF.tsort === k)''', '''  ssScrollable(box);
  box.querySelectorAll("thead tr:last-child th").forEach(th => th.onclick = () => {
    const k = th.dataset.k; if (SSF.tsort === k)''')

# Film Room (Jack 12-02: "add epa to the film room plays too"): every play shows its down & distance and EPA;
# when watching one player's plays, that player's own share of it too.
rep(F, '''const descOf = p => p.desc || autoDesc(p);''', '''const descOf = p => p.desc || autoDesc(p);
// "3rd & 4 at the 29 · −1.16 EPA" chip for a play (+ the filtered player's own share). Green = good for the offense.
function epaChip(p, small){
  if (typeof EPA === "undefined") return "";
  const c = EPA.credits(p); if (!c) return "";
  const v = c.grade.epa, sg = x => (x > 0 ? "+" : x < 0 ? "−" : "") + Math.abs(x).toFixed(2);
  const tone = x => x > 0.05 ? "pos" : x < -0.05 ? "neg" : "";
  const me = FS.player && c.by[FS.player], mine = me ? me.off + me.def : null;
  const who = me ? `<span class="epa-me ${tone(mine)}" title="${esc(FS.player)}'s share of this play, graded against the matchup">${esc(initialName(FS.player))} ${sg(mine)}</span>` : "";
  return `<span class="epa-chip ${tone(v)}${small ? " sm" : ""}" title="Expected Points Added for the offense: how much this play changed the points the drive was expected to score${c.grade.success ? " · a successful play" : ""}">${esc(EPA.situation(p))} · ${sg(v)} EPA</span>${who}`;
}''')
rep(F, '''${cur ? `<div class="pdesc">${esc(descOf(cur))}</div>''', '''${cur ? `<div class="pdesc">${esc(descOf(cur))} ${epaChip(cur)}</div>''')
rep(F, '''<div>${esc(descOf(p))} ${isHL(p) ? '<span class="hlb">HL</span>' : ""}</div>''', '''<div>${esc(descOf(p))} ${isHL(p) ? '<span class="hlb">HL</span>' : ""}</div><div>${epaChip(p, true)}</div>''')

# ======================= film.css =======================
files['film.css'] += '''
/* Stats tables (Jack 12-02): scroll inside the screen so the sideways scrollbar is always visible; header row and
   player names stay put; jump buttons above each table; EPA colors */
.ss-wrap{overflow:auto;max-height:calc(100vh - 150px);max-height:calc(100dvh - 150px)}
.ss-t thead th{z-index:2}
.ss-t thead th.nm{z-index:3}
.ss-t td.nm{z-index:1}
.ss-jump{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:0 0 8px}
.ss-jump button{background:var(--panel);border:1px solid var(--line);color:var(--ink);border-radius:999px;padding:5px 11px;font:700 12px Inter,sans-serif;cursor:pointer}
.ss-jump button:hover{border-color:var(--gold);color:var(--gold)}
.ss-jump button[data-d]{padding:5px 10px}
.ss-t td.ep-pos{color:#5fd68f}
.ss-t td.ep-neg{color:#ef6b5f}
/* Film Room EPA chips */
.epa-chip,.epa-me{display:inline-block;font:700 11px Inter,sans-serif;padding:2px 7px;border-radius:6px;margin:3px 4px 0 0;white-space:nowrap;background:rgba(255,255,255,.07);color:var(--muted);vertical-align:middle}
.epa-chip.sm,.epa-me.sm{font-size:10.5px;padding:1px 6px}
.epa-chip.pos,.epa-me.pos{background:rgba(63,191,117,.16);color:#5fd68f}
.epa-chip.neg,.epa-me.neg{background:rgba(239,90,76,.16);color:#ef6b5f}
.epa-me{border:1px solid currentColor;background:transparent}
/* EPA Leaders boards on the Stats page */
.epa-lbs{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:10px}
.epa-lb{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:10px 12px}
.epa-lb h3{margin:0 0 6px;font:700 11px Inter,sans-serif;letter-spacing:.08em;text-transform:uppercase;color:var(--gold)}
.epa-lb .lb-r b{font:700 13px Inter,sans-serif;font-variant-numeric:tabular-nums}
.epa-lb .lb-r b.ep-pos{color:#5fd68f}
.epa-lb .lb-r b.ep-neg{color:#ef6b5f}
.epa-lb .lb-r a{cursor:pointer}
'''

for n, s in files.items():
    io.open(os.path.join(root, n), 'w', encoding='utf-8', newline='').write(s.replace(LF, CR + LF) if crlf[n] else s)
print('patched', ', '.join(files), 'in', root)
