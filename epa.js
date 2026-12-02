// ===================== PLAY GRADES: EPA (Jack 12-02) =====================
// How it works (researched against the NFL models, see EPA_NOTES.md):
//  1. Situation. Every charted play's down + spot is rebuilt from the play order: a drive starts at the
//     offense's goal line (50 yards out), a first down comes at midfield (the 25), then 4 downs to score.
//     Nothing extra has to be charted. Drives that end in a TD are anchored at the TD instead (its yards =
//     how far out the ball was) and worked backwards, since the yards on earlier plays are often estimates. (A play can still carry its own `down` / `ydl` to override this.)
//  2. Expected Points. A Markov drive model (Goldner 2012, the method for leagues too small for nflfastR's
//     machine-learned model): the value of every down + spot = chance the drive ends in a TD x 7, using the
//     completion / INT / yards-gained odds measured from the Turkey Bowl's own charted plays (separately
//     for each down in each half of the field, pulled toward the overall average when it has few plays).
//     Then the table is calibrated so it matches how the charted drives really ended (nflfastR is fit
//     straight to real outcomes; this lines the drive model up the same way).
//  3. EPA = EP after the play - EP before it (+7 on a TD, 0 when the drive dies). Same as nflfastR.
//  4. Credit split like ESPN QBR: the QB gets more of a long completion, the receiver more of a short one;
//     drops go on the receiver, INTs on the QB; coverage / PD / INT / sack / flag-pull players share the stop.
//  5. Matchup adjustment: each play is compared with what that receiver / defender usually produces
//     (from their real plays, pulled toward average when they have few) - covering the best player is
//     graded against how good he actually is, not against an average receiver. Like PFF, reputation
//     (tiers) plays no part.
//  6. Position grades (0-100): QBs as passers, receivers / ball carriers and defenders are each graded only
//     against their own role (60 = average for that role), so a QB and a WR are never on one scale. Based on
//     EPA PER GAME in that role (Jack 12-02), since who is on the field for each snap isn't charted.
//     Overall grade = 50% offense (QB grade, or receiving EPA over every game played) + 50% defense grade.
//  7. Success rate (DVOA's definition): 1st down gains 45% of the yards needed, 2nd down 60%,
//     3rd/4th down converts, or a TD.

const EPA_CFG = {
  FIELD: 50, MID: 25, DOWNS: 4, TD: 7,
  START: 50,                   // drives start at the offense's own goal line
  SHRINK_ZONE: 30,             // a down + half of the field needs this many plays before its own odds count fully
  SHRINK_PLAYER: 15,           // matchup: targets before a player's own results count as much as "average"
  CALIB_SHRINK: 100,           // plays before the real-results calibration counts fully
  // Fallback odds, only used before any plays are charted (a new season)
  PRIOR: {weight: 20, comp: 0.64, inc: 0.32, int: 0.035, meanGain: 14},
  QB_SHARE: {short: 0.4, deep: 0.7, deepYds: 40},   // QB's share of a completion: 40% on a 0-yd catch -> 70% at 40+ yds
  FLAG_PULL: 0.1, MISSED_PULL: -0.6,               // small fixed values on top of the play's EPA
  // Position grades: each role has its own scale. K = plays added to the bottom of EPA/play so small samples sit
  // near average; min = plays needed to count toward that role's average/spread.
  // Jack 12-02: grades use EPA PER GAME (we don't chart who is on the field, so per-play rates aren't fair).
  // K = games added to the bottom of EPA/game so 1-2 game samples sit nearer average; minGames + min plays to count.
  ROLES: {pass: {K: 1, minGames: 2, min: 30, label: "QB"}, recv: {K: 1, minGames: 2, min: 10, label: "Receiver"}, def: {K: 1, minGames: 2, min: 8, label: "Defense"}},
};

const EPA = (() => {
  const C = EPA_CFG;
  const allPlays = () => (typeof FD !== "undefined" ? FD.plays : []);
  const gainOf = p => (p.result === "inc" || p.result === "int") ? 0 : (+p.yds || 0);
  const clampY = y => Math.max(1, Math.min(C.FIELD, Math.round(y)));
  // changes whenever any play is added, removed or edited (Film Room edits, staged film loading in later)
  const playsKey = () => allPlays().map(p => [p.id, p.game, p.half, p.start, p.off, p.type, p.result, p.yds, p.td ? 1 : 0, p.drop ? 1 : 0,
    p.qb, p.target, p.cov, p.pd, p.int, p.tkl, p.mtkl, p.sack, p.down, p.ydl].join("|")).join("~");
  const playOrder = (a, b) => ((a.half || 1) - (b.half || 1)) || ((a.start || 0) - (b.start || 0));

  // ---------- 1. situation for every play, rebuilt from play order ----------
  let sitCache = null, sitKey = "";
  function situations(){
    const ps = allPlays(), key = playsKey();
    if (sitCache && key === sitKey) return sitCache;
    const out = {}, byGame = {}, drives = [];
    ps.forEach(p => (byGame[p.game] = byGame[p.game] || []).push(p));
    Object.values(byGame).forEach(gp => {
      let cur = null;
      gp.slice().sort(playOrder).forEach(p => {
        if (p.type === "other") return;
        if (!cur || cur.off !== p.off || cur.over || cur.half !== (p.half || 1)) { cur = {off: p.off, half: p.half || 1, y: C.START, d: 1, z: 1, over: false, pts: 0, plays: []}; drives.push(cur); }
        cur.plays.push(p);
        if (p.down && p.ydl != null && p.ydl !== "") { cur.d = +p.down; cur.y = clampY(+p.ydl); cur.z = p.zone ? +p.zone : (cur.y <= C.MID ? 2 : 1); }
        out[p.id] = {y: cur.y, d: cur.d, z: cur.z, drive: cur};
        if (p.result === "int") { cur.over = true; return; }
        if (p.td) { cur.over = true; cur.pts = C.TD; cur.tdPlay = p; return; }
        const y2 = cur.y - gainOf(p);
        if (y2 <= 0) { cur.over = true; cur.pts = C.TD; return; }       // charted short of the TD it must have been
        if (cur.z === 1 && y2 <= C.MID) { cur.y = y2; cur.d = 1; cur.z = 2; return; }
        if (cur.d >= C.DOWNS) { cur.over = true; return; }
        cur.y = clampY(y2); cur.d++;
      });
    });
    // Scoring drives: anchor at the TD and work backwards. The TD play's yards = how far out the ball was
    // (someone watched it cross the goal line), so spots near the end zone, where they matter most, are right
    // even when earlier plays' yards were estimated. Downs are recounted forward from those spots.
    drives.forEach(dv => {
      if (!dv.tdPlay || dv.plays.some(p => p.down && p.ydl != null && p.ydl !== "")) return;
      let y = 0; const spots = [];
      for (let i = dv.plays.length - 1; i >= 0; i--) { y += Math.max(0, gainOf(dv.plays[i])); spots[i] = clampY(Math.max(1, y)); }
      let d = 1, z = spots[0] <= C.MID ? 2 : 1;
      dv.plays.forEach((p, i) => {
        if (i > 0) { const crossed = z === 1 && spots[i] <= C.MID; if (crossed) { z = 2; d = 1; } else d = Math.min(C.DOWNS, d + 1); }
        out[p.id] = {y: spots[i], d, z, drive: dv};
      });
    });
    sitCache = out; sitKey = key; return out;
  }
  const sitOf = p => situations()[p.id] || null;

  // ---------- 2. play odds for each down in each half of the field, from charted plays ----------
  // Turkey Bowl offenses play each down differently (4th down short of midfield = deep shots, ~23 yd per catch),
  // so each down + half gets its own odds, pulled toward the all-plays average when it has few plays.
  function odds(){
    const ps = allPlays().filter(p => p.type !== "other"), S = situations(), P = C.PRIOR;
    const mk = () => ({n: 0, inc: 0, int: 0, gains: {}, gN: 0});
    const all = mk(), st = {};
    const addGain = (o, g) => [[-2, .1], [-1, .2], [0, .4], [1, .2], [2, .1]].forEach(([k, w]) => { o.gains[g + k] = (o.gains[g + k] || 0) + w; o.gN += w; });
    ps.forEach(p => {
      const s = S[p.id]; if (!s) return;
      const o = st[s.z + "-" + s.d] = st[s.z + "-" + s.d] || mk();
      [all, o].forEach(c => { c.n++; if (p.result === "int") c.int++; else if (p.result === "inc") c.inc++; else addGain(c, +p.yds || 0); });
    });
    // fallback for an empty season: geometric gains around the prior mean
    const q = 1 / P.meanGain;
    for (let g = 1; g <= 60; g++) { const w = P.weight * P.comp * q * Math.pow(1 - q, g - 1); all.gains[g] = (all.gains[g] || 0) + w; all.gN += w; }
    const allInc = (all.inc + P.weight * P.inc) / (all.n + P.weight), allInt = (all.int + P.weight * P.int) / (all.n + P.weight);
    const k = C.SHRINK_ZONE, out = {n: all.n};
    for (const z of [1, 2]) for (let d = 1; d <= C.DOWNS; d++) {
      const o = st[z + "-" + d] || mk(), gk = k * 0.64, gains = {};
      Object.keys({...all.gains, ...o.gains}).forEach(g => { gains[g] = (o.gains[g] || 0) + gk * (all.gains[g] || 0) / all.gN; });
      const tot = o.gN + gk;
      out[z + "-" + d] = {inc: (o.inc + k * allInc) / (o.n + k), int: (o.int + k * allInt) / (o.n + k),
        gainDist: Object.entries(gains).map(([g, v]) => [+g, v / tot]), n: o.n};
    }
    return out;
  }

  function next(y, d, z, gained){
    const y2 = y - gained;
    if (y2 <= 0) return {pts: C.TD, over: true};
    const ny = clampY(y2);
    if (z === 1 && ny <= C.MID) return {y: ny, d: 1, z: 2};
    if (d >= C.DOWNS) return {pts: 0, over: true};
    return {y: ny, d: d + 1, z};
  }

  // ---------- Expected Points table V[z][y][d] ----------
  let table = null, tableKey = "", lastOdds = null;
  function build(){
    situations();
    if (table && sitKey === tableKey) return table;
    const o = lastOdds = odds(), V = {1: [], 2: []};
    for (const z of [1, 2]) for (let y = 0; y <= C.FIELD; y++) V[z][y] = [0, 0, 0, 0, 0];
    const val = s => (s.over ? s.pts : V[s.z][s.y][s.d]);
    for (let it = 0; it < 400; it++) {
      let delta = 0;
      for (const z of [1, 2]) for (let y = 1; y <= C.FIELD; y++) for (let d = 1; d <= C.DOWNS; d++) {
        const oz = o[z + "-" + d], pc = 1 - oz.inc - oz.int;
        let v = oz.inc * val(next(y, d, z, 0));
        oz.gainDist.forEach(([g, pr]) => { v += pc * pr * val(next(y, d, z, g)); });
        delta = Math.max(delta, Math.abs(v - V[z][y][d])); V[z][y][d] = v;
      }
      if (delta < 1e-6) break;
    }
    // Calibrate to real results (nflfastR is fit straight to what happened next). The drive model's scoring
    // chance p is bent to p^gamma, with gamma picked so the values best match how every charted drive really
    // ended (least squares). A curve, not a straight line, so a spot can never be worth a full TD (or nothing)
    // before the play happens. Pulled toward "no change" (gamma 1) when there are few plays.
    const pairs = Object.values(sitCache).map(t => [V[t.z][t.y][t.d] / C.TD, t.drive.pts / C.TD]);
    let best = 1, bestErr = Infinity;
    for (let gm = 0.3; gm <= 2.0001; gm += 0.01) {
      let e = 0; pairs.forEach(([x, y]) => { const d = Math.pow(Math.max(1e-6, x), gm) - y; e += d * d; });
      if (e < bestErr) { bestErr = e; best = gm; }
    }
    const w = pairs.length / (pairs.length + C.CALIB_SHRINK);
    calib = {gamma: 1 + (best - 1) * w, n: pairs.length};
    table = V; tableKey = sitKey; return V;
  }
  let calib = {gamma: 1, n: 0};
  const ep = (y, d, z) => { const v = build()[z || (y <= C.MID ? 2 : 1)][clampY(y)][d]; return C.TD * Math.pow(Math.max(0, v) / C.TD, calib.gamma); };

  // ---------- 3. one play ----------
  function grade(p){
    if (p.type === "other") return null;
    const s = sitOf(p); if (!s) return null;
    const before = ep(s.y, s.d, s.z);
    let after;
    if (p.result === "int") after = p.td ? -C.TD : 0;          // pick-six
    else if (p.td) after = C.TD;
    else { const n = next(s.y, s.d, s.z, gainOf(p)); after = n.over ? n.pts : ep(n.y, n.d, n.z); }
    const toGo = s.z === 1 ? s.y - C.MID : s.y, g = gainOf(p);
    const success = p.result !== "int" && (p.td || (s.d === 1 ? g >= 0.45 * toGo : s.d === 2 ? g >= 0.6 * toGo : g >= toGo));
    return {epa: after - before, before, after, success, ...s, toGo};
  }

  // ---------- 5. matchup: how much EPA above average a receiver gains / a defender allows per target ----------
  let qual = null, qualKey = "";
  function quality(){
    build(); if (qual && qualKey === tableKey) return qual;
    const tgt = {}, cov = {}; let sum = 0, n = 0;
    allPlays().forEach(p => {
      if (p.type === "run" || p.sack || !p.target) return;
      const g = grade(p); if (!g) return;
      sum += g.epa; n++;
      (tgt[p.target] = tgt[p.target] || [0, 0]); tgt[p.target][0] += g.epa; tgt[p.target][1]++;
      if (p.cov) { (cov[p.cov] = cov[p.cov] || [0, 0]); cov[p.cov][0] += g.epa; cov[p.cov][1]++; }
    });
    qual = {mu: n ? sum / n : 0, tgt, cov}; qualKey = tableKey; return qual;
  }
  const edge = (map, name) => { const Q = quality(), s = map(Q)[name] || [0, 0]; return (s[0] - s[1] * Q.mu) / (s[1] + C.SHRINK_PLAYER); };
  const tgtEdge = name => edge(Q => Q.tgt, name);   // + = this receiver usually beats his defender
  const covEdge = name => edge(Q => Q.cov, name);   // + = this defender usually gets beaten

  // ---------- 4. who gets credit: {name: {off, def, offPlay, defPlay, offOk, defOk}} ----------
  function credits(p){
    const g = grade(p); if (!g) return null;
    const out = {}, add = (n, side, v, ok) => { if (!n) return; const o = out[n] = out[n] || {off: 0, def: 0, offPlay: false, defPlay: false, offOk: false, defOk: false};
      o[side] += v; if (ok !== undefined) { o[side + "Play"] = true; o[side + "Ok"] = ok; } };
    const isPass = p.type !== "run", matched = isPass && !p.sack && p.target && p.cov;
    const offE = g.epa - (matched ? covEdge(p.cov) : 0);           // vs. what that defender usually allows
    const defE = -(g.epa - (matched ? tgtEdge(p.target) : 0));      // vs. what that receiver usually gets
    const offOk = g.success, defOk = !g.success;
    // offense: "pass" = credit as the passer, "recv" = credit as the receiver / ball carrier.
    // Kept apart so QBs and receivers are each graded against their own position (QBs can also run routes).
    const off = (n, role, v, ok) => { if (!n) return; add(n, "off", v, ok); const o = out[n]; o[role] = (o[role] || 0) + v; o[role + "Play"] = true; o[role + "Ok"] = ok; };
    if (!isPass) off(p.target || p.qb, "recv", offE, offOk);
    else if (p.sack) off(p.qb, "pass", offE, offOk);
    else if (p.result === "comp") {
      const S = C.QB_SHARE, qs = S.short + (S.deep - S.short) * Math.min(1, Math.max(0, +p.yds || 0) / S.deepYds);
      if (p.qb && p.target) { off(p.qb, "pass", offE * qs, offOk); off(p.target, "recv", offE * (1 - qs), offOk); }
      else if (p.qb) off(p.qb, "pass", offE, offOk); else off(p.target, "recv", offE, offOk);
    }
    else if (p.result === "int") { off(p.qb, "pass", offE, false); off(p.target, "recv", 0, false); }
    else if (p.drop) { off(p.target, "recv", offE, false); off(p.qb, "pass", 0, false); }
    else { off(p.qb, "pass", offE * (p.target ? 0.7 : 1), false); off(p.target, "recv", offE * 0.3, false); }
    // defense
    if (p.sack) add(p.sack, "def", defE, defOk);
    else if (isPass) {
      const star = p.int && p.int !== p.cov ? [p.int, 0.7] : p.pd && p.pd !== p.cov ? [p.pd, 0.6] : null;
      if (p.cov) {
        const rest = star ? 1 - star[1] : 1;
        if (p.mtkl && p.mtkl !== p.cov && defE < 0) { add(p.cov, "def", defE * rest * 0.5, defOk); add(p.mtkl, "def", defE * rest * 0.5, defOk); }
        else add(p.cov, "def", defE * rest, defOk);
        if (star) add(star[0], "def", defE * star[1], defOk);
      } else if (star) add(star[0], "def", defE, defOk);
      else if (p.mtkl && defE < 0) add(p.mtkl, "def", defE, defOk);
    } else {
      if (defE > 0 && p.tkl) add(p.tkl, "def", defE, defOk);
      if (defE < 0 && p.mtkl) add(p.mtkl, "def", defE, defOk);
    }
    if (p.tkl) add(p.tkl, "def", C.FLAG_PULL);
    if (p.mtkl) add(p.mtkl, "def", C.MISSED_PULL);
    return {grade: g, offE, defE, by: out};
  }

  // ---------- totals for one player in one game ----------
  function playerGame(name, gameId){
    const r = {off: {epa: 0, n: 0, ok: 0, est: 0}, def: {epa: 0, n: 0, ok: 0, est: 0}};
    allPlays().filter(p => p.game === gameId).forEach(p => {
      const c = credits(p); if (!c || !c.by[name]) return;
      const b = c.by[name];
      ["off", "def"].forEach(s => { if (!b[s + "Play"] && !b[s]) return;
        r[s].epa += b[s]; if (b[s + "Play"]) { r[s].n++; if (b[s + "Ok"]) r[s].ok++; } });
    });
    return r;
  }

  // ---------- position grades, 0-100, each role on its own scale (Jack 12-02) ----------
  // QBs (as passers), receivers / ball carriers and defenders are each compared only with others in that role:
  // a QB's EPA per game and a receiver's mean different things, so each role gets its own average and spread.
  // Rate = EPA per game in that role, with few-game samples pulled toward the middle (EPA / (games + K)).
  // 60 = average for that role, ~75 = top of the group, 90+ = far above everyone. gameIds = one season's games;
  // hostOf = folds an overtime game into the game it belongs to.
  function roleGrades(gameIds, hostOf){
    const ids = gameIds ? new Set(gameIds) : null, R = C.ROLES, tot = {};
    allPlays().forEach(p => {
      if (ids && !ids.has(p.game)) return;
      const c = credits(p); if (!c) return;
      Object.entries(c.by).forEach(([n, b]) => {
        const t = tot[n] = tot[n] || {};
        (t.allGames = t.allGames || new Set()).add((hostOf && hostOf(p.game)) || p.game);
        ["pass", "recv", "def"].forEach(role => {
          if (!b[role + "Play"] && !b[role]) return;
          const r = t[role] = t[role] || {epa: 0, n: 0, ok: 0, gs: new Set()};
          r.epa += b[role] || 0; if (b[role + "Play"]) { r.n++; r.gs.add((hostOf && hostOf(p.game)) || p.game); if (b[role + "Ok"]) r.ok++; }
        });
      });
    });
    Object.keys(R).forEach(role => {
      const pool = [];
      Object.values(tot).forEach(t => { const r = t[role]; if (!r || !r.n) return;
        r.games = r.gs.size; r.perGame = r.epa / r.games; r.succ = r.ok / r.n * 100;
        r.qualified = r.games >= R[role].minGames && r.n >= R[role].min; });
      // Small samples are pulled toward a starting point. Defense (Jack 12-02): toward the AVERAGE defender, so a
      // player who is rarely thrown at (sat snaps, or covered so well nobody tried him) is never pushed below
      // average just for having few plays; games with no defensive plays aren't counted at all.
      // QB / receiver: toward 0 EPA, as before.
      const q = Object.values(tot).map(t => t[role]).filter(r => r && r.n && r.qualified);
      const prior = role === "def" && q.length ? q.reduce((a, r) => a + r.perGame, 0) / q.length : 0;
      Object.values(tot).forEach(t => { const r = t[role]; if (!r || !r.n) return;
        r.adj = (r.epa + R[role].K * prior) / (r.games + R[role].K);
        if (r.qualified) pool.push(r.adj); });
      const mean = pool.length ? pool.reduce((a, b) => a + b, 0) / pool.length : 0;
      const sd = pool.length > 1 ? Math.sqrt(pool.reduce((a, b) => a + (b - mean) ** 2, 0) / (pool.length - 1)) : 0;
      Object.values(tot).forEach(t => { const r = t[role]; if (!r || !r.n) return;
        r.grade = sd > 0 ? Math.max(0, Math.min(100, 60 + 15 * (r.adj - mean) / sd)) : null;
        r.peers = pool.length; });
    });
    // Overall grade (Jack 12-02): 50% offense + 50% defense, so doing nothing on offense costs you.
    //  * Offense: a QB's QB grade. Everyone else: receiving EPA spread over EVERY game he played (a game with no
    //    targets counts as 0), graded against all the other non-QBs (60 = average).
    //  * Defense: his defense grade, as is. No defense grade yet -> overall = offense.
    //  Counts once he has played 2+ games.
    const offPool = [], offRate = t => ((t.recv && t.recv.epa) || 0) / (t.allGames.size + 1);
    const isQB = t => !!(t.pass && t.pass.qualified);
    Object.values(tot).forEach(t => { if (!isQB(t) && t.allGames.size >= 2) offPool.push(offRate(t)); });
    const om = offPool.length ? offPool.reduce((a, b) => a + b, 0) / offPool.length : 0;
    const osd = offPool.length > 1 ? Math.sqrt(offPool.reduce((a, b) => a + (b - om) ** 2, 0) / (offPool.length - 1)) : 0;
    Object.values(tot).forEach(t => {
      const games = t.allGames.size;
      const off = isQB(t) ? t.pass.grade : osd > 0 ? Math.max(0, Math.min(100, 60 + 15 * (offRate(t) - om) / osd)) : null;
      const def = t.def && t.def.grade != null ? t.def.grade : null;
      if (off == null) return;
      t.overall = {grade: def != null ? (off + def) / 2 : off, off, def, offFrom: isQB(t) ? "QB" : "receiving",
        targets: (t.recv && t.recv.n) || 0, games, qualified: games >= 2};
    });
    return tot;
  }

  // ---------- one player's season for the player card (Jack 12-02) ----------
  // per play: offense, defense, total · per game (averages view) and season totals (totals view) · position grades.
  let gradeCache = {};
  // hostOf(gameId): optional, maps an overtime game to the game it belongs to, so per-game numbers count it once.
  function playerSeason(name, gameIds, hostOf){
    const ids = new Set(gameIds), r = {off: {epa: 0, n: 0, ok: 0}, def: {epa: 0, n: 0, ok: 0}, games: new Set()};
    allPlays().forEach(p => {
      if (!ids.has(p.game)) return;
      const c = credits(p); if (!c || !c.by[name]) return;
      const b = c.by[name];
      ["off", "def"].forEach(sd => { if (!b[sd + "Play"] && !b[sd]) return;
        r[sd].epa += b[sd]; r.games.add((hostOf && hostOf(p.game)) || p.game); if (b[sd + "Play"]) { r[sd].n++; if (b[sd + "Ok"]) r[sd].ok++; } });
    });
    const gk = sitKey + "#" + [...ids].sort().join(",") + (hostOf ? "#h" : "");
    const gr = gradeCache[gk] = gradeCache[gk] || roleGrades([...ids], hostOf);
    const n = r.off.n + r.def.n, g = r.games.size, tot = r.off.epa + r.def.epa;
    return {plays: n, games: g,
      perPlay: {off: r.off.n ? r.off.epa / r.off.n : null, def: r.def.n ? r.def.epa / r.def.n : null, tot: n ? tot / n : null},
      perGame: {off: g ? r.off.epa / g : null, def: g ? r.def.epa / g : null, tot: g ? tot / g : null},
      total: {off: r.off.epa, def: r.def.epa, tot},
      success: n ? (r.off.ok + r.def.ok) / n * 100 : null,
      grades: gr[name] || {}};
  }

  // ---------- every player's season in one pass (Stats page table) ----------
  // {name: same shape as playerSeason}. Cached until any play changes.
  let tableCache = {};
  function seasonTable(gameIds, hostOf){
    build();
    const ids = new Set(gameIds), ck = sitKey + "#" + [...ids].sort().join(",");
    if (tableCache[ck]) return tableCache[ck];
    const acc = {};
    allPlays().forEach(p => {
      if (!ids.has(p.game)) return;
      const c = credits(p); if (!c) return;
      Object.entries(c.by).forEach(([n, b]) => {
        const r = acc[n] = acc[n] || {off: {epa: 0, n: 0, ok: 0}, def: {epa: 0, n: 0, ok: 0}, games: new Set()};
        ["off", "def"].forEach(sd => { if (!b[sd + "Play"] && !b[sd]) return;
          r[sd].epa += b[sd]; r.games.add((hostOf && hostOf(p.game)) || p.game); if (b[sd + "Play"]) { r[sd].n++; if (b[sd + "Ok"]) r[sd].ok++; } });
      });
    });
    const gk = sitKey + "#" + [...ids].sort().join(",") + (hostOf ? "#h" : "");
    const gr = gradeCache[gk] = gradeCache[gk] || roleGrades([...ids], hostOf);
    const out = {};
    Object.entries(acc).forEach(([name, r]) => {
      const n = r.off.n + r.def.n, g = r.games.size, tot = r.off.epa + r.def.epa;
      out[name] = {plays: n, games: g,
        perPlay: {off: r.off.n ? r.off.epa / r.off.n : null, def: r.def.n ? r.def.epa / r.def.n : null, tot: n ? tot / n : null},
        perGame: {off: g ? r.off.epa / g : null, def: g ? r.def.epa / g : null, tot: g ? tot / g : null},
        total: {off: r.off.epa, def: r.def.epa, tot}, success: n ? (r.off.ok + r.def.ok) / n * 100 : null, grades: gr[name] || {}};
    });
    tableCache = {[ck]: out};
    return out;
  }

  const ord = d => ["", "1st", "2nd", "3rd", "4th"][d] || d + "th";
  function situation(p){ const s = sitOf(p); if (!s) return ""; return `${ord(s.d)} & ${s.z === 2 ? "Goal" : s.y - C.MID} at the ${s.y}`; }
  const nextSpot = () => ({});          // situations are rebuilt automatically; nothing to pre-fill
  const info = () => { build(); return {plays: lastOdds.n, odds: lastOdds, calib, startEP: ep(C.START, 1, 1)}; };

  return {ep, grade, credits, playerGame, roleGrades, playerSeason, seasonTable, situation, nextSpot, tgtEdge, covEdge, info, situations};
})();
