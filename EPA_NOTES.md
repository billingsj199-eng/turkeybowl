# Turkey Bowl play grades (EPA) — how they work

Code: `epa.js`. Researched 12-02 against the NFL models listed at the bottom.

## The idea
Every play is graded by how much it changed the points the offense was expected to score on that drive
(**Expected Points Added**). A 5-yard catch on 3rd & 12 is worth less than a 5-yard catch that moves the
chains, which is worth less than a 5-yard TD. A 45-yard TD beats five 5-yard catches. Turnovers cost a lot.

## Steps
1. **Situation, rebuilt from play order.** Charted plays don't have down or field position, so they're
   rebuilt: a drive starts at the offense's goal line (50 yards out), the first down is at midfield (the 25),
   then 4 downs to score. Drives that end in a TD are anchored at the TD instead and worked backwards (the TD
   play's yards = how far out the ball was). That matters: after the 266 Film Room edits, 42 of 70 TDs didn't
   line up with a forward rebuild because edited yards are estimates; anchored, all 70 do. A play can carry
   its own `down` / `ydl` to override.
2. **Expected Points table** for every down + spot. A Markov drive model (Goldner 2012), the standard method
   when there's too little data for nflfastR's machine-learned model. The odds (incompletion, INT, yards on a
   catch) come from the charted plays, separately for each down in each half of the field, pulled toward the
   all-plays average when that down/half has few plays.
3. **Calibrated to real results.** nflfastR is fit straight to what actually happened next. The drive model
   alone under-predicted scoring (49% of drives vs. ~63% real) because good offenses string good plays
   together. So the model's scoring chance p is bent to p^γ, with γ fit (least squares) to how every charted
   drive really ended (γ ≈ 0.82 on the edited 2026 film). A curve, not a straight line, so no spot is worth a
   full TD before the ball crosses (a straight-line fit made short TDs worth +0.00). Check on the 2026 film,
   model vs. real points per drive by EP range: 2.39 / 2.25, 3.41 / 3.46, 4.39 / 4.44, 5.32 / 5.97, 6.32 / 6.46.

4. **EPA = EP after − EP before** (+7 on a TD, 0 when the drive dies, −7 more on a pick-six).
5. **Credit split, ESPN QBR style.** On a completion the QB's share grows with depth (40% of a 0-yard catch,
   70% of a 40-yard one); the receiver gets the rest. Drops go on the receiver, INTs on the QB, other
   incompletions 70/30 QB/receiver. On defense: coverage player gets the stop; an INT or PD by someone else
   takes 70% / 60% of it; a missed flag pull shares the blame for the gain. Flag pull +0.1, missed pull −0.6.
6. **Matchup adjustment.** Each play is compared with what that receiver usually gains / that defender
   usually allows per target (from their real plays, pulled toward average over their first ~15 targets).
   Covering the best receiver is graded against how good he actually is. Like PFF, reputation (tiers) plays no part.
7. **Position grades, 0–100, each on its own scale, from EPA PER GAME.** A play's offensive credit is kept
   apart by role: as the passer ("QB") or as the receiver / ball carrier ("Receiver"); defense is a third role.
   Each role is graded only against others in that role (60 = that role's average, ~75 = top of the group, 90+ =
   far above). Per game, not per play (Jack 12-02): we don't chart who is on the field, so a receiver only "has" a
   play when he's targeted and per-play rates would be misleading. Rate = role EPA / (games in that role + 1), so
   1–2 game samples sit nearer average. To count toward a role's scale: 2+ games and 30 QB plays / 10 targets / 8
   defensive plays. A QB who also runs routes gets a separate receiver grade for those plays.
   **Overall grade = 50% offense + 50% defense** (Jack 12-02: doing nothing on offense should cost you).
   Offense = a QB's QB grade; everyone else, receiving EPA spread over EVERY game he played (a game with no
   targets counts as 0), graded against all the other non-QBs. Defense = his defense grade as is; with no
   defense grade yet the overall is offense only. Needs 2+ games played.
   **Defense is never hurt by not being targeted** (Jack 12-02: could be sitting snaps, or coverage so good
   nobody threw there): games with no defensive plays aren't counted, and a small defensive sample is pulled
   toward an AVERAGE defender (60), not toward 0. Few-play defenders only drop below 60 if the plays they were
   in on went badly.
8. **Success rate (DVOA's definition).** 1st down gains 45% of the yards needed, 2nd down 60%, 3rd/4th
   converts, or a TD.

## On the site (`tools/epa_site_patch.py` adds all of this)
### Player card
- **OFF / DEF / TOTAL EPA, following the game log's Total / Avg switch:** Total = season EPA; Avg = per game
  played (overtime counts with its game). No per-play EPA for people (who is on the field isn't charted).
- **Grade chips:** Overall first, then QB / Receiver / Defense, each on its own scale; "—" until the player has enough plays.
- **Game log:** an EPA column for that game (offense or defense, whichever is selected), with the season
  total or per-game average in the footer.

- **Yards allowed (Jack 12-02):** defense game log adds YDS ALW, CMP% ALW and Y/TGT ALW (the footer works the two
  rates out from season totals). Yards allowed = all yards on completions where he was the coverage player, including
  yards after someone else's missed flag pull (the NFL way; EPA splits that blame, this stat doesn't).

### Film Room
- Every play (the one playing and the play list) shows its down & distance and EPA, e.g. "3rd & 15 at the 40 ·
  −0.27 EPA" (green = good for the offense). When the Player filter is set, a second chip shows that player's own
  share of the play, graded against the matchup.

### Stats page
- **Players:** an EPA column group next to Fantasy: EPA, Off EPA, Def EPA (follow Per game / Totals), Success%,
  Overall, QB grade, Rec grade, Def grade ("–" = not enough games / plays). Sortable; the Position
  filter (QB / WR) works with them. The "Allowed" group also has Yds and Yds/Tgt alw (Jack 12-02).
- **Teams:** EPA and Success% on offense, EPA alw and Success% alw on defense (EPA follows Per game / Totals;
  raw play EPA, no matchup adjustment).
- **Moving around:** each table scrolls inside the screen, so the sideways scrollbar is always visible and the
  header row + player names stay put; buttons above each table (◀ Fantasy EPA Passing … ▶) jump to a column group.

## Where it's simpler than the NFL versions (be honest about these)
- **Small sample.** 434 plays vs. nflfastR's hundreds of thousands. Player numbers with under ~15 plays bounce around.
- **No air yards.** QBR splits credit using air yards vs. yards after catch from video. We only chart total
  yards, so depth of the catch stands in for it. Charting air yards would make the QB/receiver split real.
- **No clock / score.** NFL EP uses time left and score; here every possession is treated the same.
- **Opponent's next score left out.** Fine for fixed possessions (a turnover doesn't give the other team field
  position), but a turnover only costs the points your drive was expected to get, plus 7 on a pick-six.
- **Credit splits and flag-pull values are judgment calls**, not fit to data (QBR's are also partly judgment).
- **Matchup adjustment is per player, not per team.** DVOA adjusts by opposing team, iteratively. Ours uses
  the receiver/defender on the play, one pass, not iterated.
- **Rebuilt situations can be wrong** when a play wasn't charted or yards don't add up (4 drives on the 2026 film).
- **Rules quirk:** 1st & 1 at the 26 grades higher than 1st & goal at the 25, because before midfield a
  failed try only burns first-zone downs. That's real under the two-zone rule.

## Sources
- nflfastR (Expected Points / EPA): https://github.com/nflverse/nflfastR/
- Yurko et al., nflWAR (next-score EP model): https://arxiv.org/pdf/1802.00998
- Expected Points, ML vs. statistics (2024): https://arxiv.org/html/2409.04889v1
- Goldner, A Markov Model of Football (2012): https://econpapers.repec.org/RePEc:bpj:jqsprt:v:8:y:2012:i:1:n:9
- Markov chain EP lecture notes: https://saberpowers.github.io/teaching/smgt430/lecture/markov_chain_win_probability.pdf
- ESPN Total QBR (division of credit): https://www.wikipedia.org/wiki/Total_quarterback_rating
- DVOA explained: https://www.espn.com/nfl/news/story?id=3079031 , https://ftnfantasy.com/?p=23319
- PFF play grading (−2 to +2, 0 = expected): https://www.pff.com/news/nfl-quarterback-play-level-data
- PFF grade normalization: https://www.blog.fc.pff.com/blog/pff-fc-grades-explained

## Installing it (on the machine with the latest site code — the Mac, 12-02)
This branch (`epa-grades`) only ADDS files (`epa.js`, `EPA_NOTES.md`, `tools/epa_site_patch.py`), so it merges
cleanly into newer code. On the Mac, in the Turkey Bowl folder:
1. `git fetch origin && git merge origin/epa-grades`
2. `python3 tools/epa_site_patch.py` (edits index.html, film.js and film.css; it stops and changes nothing if
   any of them has changed where it hooks in, and does nothing if it was already run)
3. Check a player card and the Stats page locally, then deploy as usual and commit/push.
Grades recalculate on their own whenever a play is added, edited or deleted (Film Room edits included).
