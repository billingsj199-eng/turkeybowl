# Adds the EPA section to the player card. Written against the live (Mac) index.html, 12-02.
# Usage: python -I patch_card_live.py <path to index.html>
import io, sys
p = sys.argv[1]
s = io.open(p, encoding='utf-8').read()

def rep(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:80])
    s = s.replace(a, b)

# 1. load the model after film.js
rep('<script src="film.js"></script>\n', '<script src="film.js"></script>\n<script src="epa.js"></script>\n')

# 1b. game-log EPA column style (own class: the site has a global .fp{display:flex})
i = s.index('</style>')
s = s[:i] + '  .glog th.epc{color:var(--accent)} .glog td.epc{font-weight:700;color:var(--ink)}\n' + s[i:]

# 2. helper that builds the EPA section
rep('''// Make any element open the card for a player''', '''// ===== Play grades (EPA) on the player card (Jack 12-02) — model + notes in epa.js / EPA_NOTES.md =====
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
    return `<span title="${ok ? `${R[k].label} grade vs. the other ${x.peers} ${R[k].label === "QB" ? "QBs" : R[k].label === "Defense" ? "defenders" : "receivers"} (60 = average) · ${sgnE(x.perPlay)} EPA/play · ${x.n} plays · ${Math.round(x.succ)}% success` : `Needs ${R[k].min} plays to get a ${R[k].label} grade (${x.n} so far)`}" style="display:inline-flex;align-items:center;gap:6px;padding:4px 9px;border:1px solid var(--line);border-radius:999px;font:700 12px Inter,sans-serif">${R[k].label} <b style="color:${col};font-size:14px">${ok ? Math.round(x.grade) : "—"}</b><span style="color:var(--muted);font-weight:600">${x.n} pl</span></span>`;
  }).join("");
  return `
    <div class="pc-row"><span class="sec-t">Play grades (EPA) · ${season} · ${r.plays} plays · ${Math.round(r.success)}% success</span></div>
    <div class="tiles">
      ${tile("OFF EPA / PLAY", r.perPlay.off, "Expected Points Added per offensive play (passing, catching, running), matchup-adjusted")}
      ${tile("DEF EPA / PLAY", r.perPlay.def, "Expected Points taken away per defensive play, matchup-adjusted")}
      ${tile("TOTAL EPA / PLAY", r.perPlay.tot, "Offense + defense, per play")}
    </div>
    <div class="tiles">
      ${tile(avg ? "OFF EPA / GM" : "OFF EPA", row2.off, avg ? "Offensive EPA per game played" : "Season total offensive EPA", d2)}
      ${tile(avg ? "DEF EPA / GM" : "DEF EPA", row2.def, avg ? "Defensive EPA per game played" : "Season total defensive EPA", d2)}
      ${tile(avg ? "TOTAL EPA / GM" : "TOTAL EPA", row2.tot, avg ? `Total EPA per game played (${r.games} games)` : "Season total EPA, offense + defense", d2)}
    </div>
    ${chips ? `<div style="display:flex;flex-wrap:wrap;gap:6px;margin:2px 0 6px">${chips}</div>` : ""}
    <div class="foot-note" style="margin-top:0">EPA = points added vs. what the down, distance and field spot were worth, so first downs, TDs and big plays count more than empty yards, and turnovers cost a lot. Graded against the matchup (who was covering / who was targeted). Grades: each position on its own scale, 60 = average. Use the game log's Total / Avg switch for season totals or per game.</div>`;
}

// Make any element open the card for a player''')

# 3. put it under the Rankings tiles
rep('''      <div class="tile"><div class="k">Best GM</div><div class="v">${n ? fmt(best) : "—"}</div></div>
    </div>
    <div class="pc-row">''', '''      <div class="tile"><div class="k">Best GM</div><div class="v">${n ? fmt(best) : "—"}</div></div>
    </div>
    ${epaSectionHTML(p.name, PC.season)}
    <div class="pc-row">''')

# 4. EPA column in the game log (this side: offense or defense), with Total / Avg in the footer
rep('''<th class="fp">FPTS</th>`;''', '''<th class="fp">FPTS</th><th class="epc" title="Expected Points Added in this game (${side === "off" ? "offense" : "defense"}), matchup-adjusted">EPA</th>`;''')
rep('''  const hasFilm = games.some(g => g.film || g.gameId);''', '''  const hasFilm = games.some(g => g.film || g.gameId);
  // a game's row includes its overtime (charted as its own game, folded in like the other stats)
  const epaG = games.map(g => { if (typeof EPA === "undefined" || !g.gameId) return null;
    const gids = [g.gameId, ...FD.games.filter(x => typeof otHost === "function" && otHost(x.id) === g.gameId).map(x => x.id)];
    let v = 0, any = false; gids.forEach(id => { const e = EPA.playerGame(p.name, id)[side]; if (e.n || e.epa) { v += e.epa; any = true; } });
    return any ? v : null; });
  const epaN = epaG.filter(v => v != null).length, epaSum = epaG.reduce((a, v) => a + (v || 0), 0);''')
rep('''>${fmt(pts[i])}</span></td>`;''', '''>${fmt(pts[i])}</span></td><td class="epc" style="${epaTone(epaG[i])}">${sgnE(epaG[i], 1)}</td>`;''')
rep('''>${fmt(totalPts/n)}</span></td>`;
  } else html += `<td class="fp">${fmt(totalPts)}</td>`;''', '''>${fmt(totalPts/n)}</span></td><td class="epc">${epaN ? sgnE(epaSum / epaN, 1) : "—"}</td>`;
  } else html += `<td class="fp">${fmt(totalPts)}</td><td class="epc">${epaN ? sgnE(epaSum, 1) : "—"}</td>`;''')

io.open(p, 'w', encoding='utf-8').write(s)
print('patched', p)
