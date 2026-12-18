# ACC Reality Check - DS2002 Capstone (Fall 2026)
Which ACC men's basketball teams have earned their records against strong opponents, and which team's records overstate or understate their adjusted performance?
## Team Members
* Samuel Bromberg
* Fabrizzio Espinoza
* Michael Hunter

## Presentation
**Video:** https://youtu.be/0x0Wmq0kTFg 
**Slides:** https://myuva-my.sharepoint.com/:p:/g/personal/ybv6bx_virginia_edu/cQqEBQVgKIwQSZN9uC76O2BQEgUDY99qVjeVB_-3D6jJ9kCOAQ 

## Data Sources & Pull Dates
* **Bart Torvik Team Ratings (CSV):** https://barttorvik.com/2027_team_results.csv
  * Snapshots pulled: '2026-11-18', '2026-12-14', '2026-12-17'
* **ESPN Public Scoreboard & Summary API (JSON): **
  * https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard
  * https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary
  * Pulled through: `2026-12-17` (covering games from `2026-11-01` to `2026-12-16`)
## How to Run the Notebook
1. Clone this repository (or open the notebook directly in Google Colab using the **Open in Colbal** badge at the top of the notebook).
2. Ensure the dated Torvik CSV snapshots (`2027_team_results_11_18_2026.csv`, `2027_team_results_12_14_2026.csv`, `2027_team_results_12_17_2026.csv`) are in the 'data/' folder.
3. Click **Restart & Run All** to run the pipeline from top to bottom.
   * *Note:* 'REFRESH_RECENT_SCOREBOARDS' is set to 'False' by default so reruns use cached ESPN responses and reproduce 'acc.db' without duplicating rows.

## Database (`acc.db`)
The SQLite database contains six tables with primary keys and idempotent `INSERT OR REPLACE` loading:

| Table | Primary Key | Description |
| :--- | :--- | :--- |
| `teams` | `espn_id` | All 170 teams appearing in our games, with ESPN/Torvik names and ACC flag |
| `team_crosswalk` | `(source, name)` | Maps ESPN and Torvik team spellings to `team_id` |
| `ratings` | `(team, snapshot_date)` | Daily Bart Torvik ratings for all 365 D1 teams across 3 snapshots (1,095 rows) |
| `games` | `game_id` | 214 finished games with UTC start times, Eastern game dates, scores, and neutral-site flags |
| `team_games` | `(game_id, team_id)` | 428 team-game rows with margin, box score totals, and estimated possessions |
| `player_games` | `(game_id, player_id)` | 4,644 flattened player box score rows (minutes, points, rebounds, assists, steals, blocks, turnovers) |

## Live API
* **Base URL:** https://michaelhunterds2002.pythonanywhere.com
* **Interactive Docs:** https://michaelhunterds2002.pythonanywhere.com/docs

### Routes
* `GET /teams` — Returns all 18 ACC teams with record, efficiency margin, average opponent Barthag, and category label.
* `GET /teams/{team}` — Returns one team's summary and its last five games (`404` for an unknown team).
* `GET /games?date=YYYY-MM-DD` — Returns every game in the database on that Eastern date with both teams and scores.
* `GET /matchup?a=TEAM1&b=TEAM2` — Compares two teams' current ratings, identifies the favorite, and returns the efficiency margin gap.
* `GET /leaders?stat=STAT` — Ranks ACC players by `points`, `rebounds`, `assists`, `steals`, or `blocks` per game (`400` for any other value).


## Reflection

### 1. The Crosswalk
Our automatic first pass—which lowercased team names, stripped punctuation, and expanded a trailing "St." to "State"—left 12 ESPN names without a Torvik match. We resolved 11 of those by hand using an explicit dictionary of exact Torvik spellings (`Miami` → `Miami FL`, `American University` → `American`, `Texas A&M-Corpus Christi` → `Texas A&M Corpus Chris`, `Loyola Maryland` → `Loyola MD`, `Ole Miss` → `Mississippi`, `UConn` → `Connecticut`, `UAlbany` → `Albany`, `Bethune-Cookman` → `Bethune Cookman`, `Long Island University` → `LIU`, `SE Louisiana` → `Southeastern Louisiana`, and `Gardner-Webb` → `Gardner Webb`). The single remaining name (`Adams State`) is a non-Division I school with no Torvik row, so it is treated as unrated. We enforce assertions that all 18 ACC schools match and that no two ESPN teams map to the same Torvik row. If an ACC school had gone unmatched without that check, it would have been flagged as non-ACC and silently dropped from every ACC table and chart (leaving 17 teams instead of 18), while its games against other ACC schools would have been treated as unrated—distorting their Question 2 opponent Barthag averages.

### 2. A Pipeline Decision
We chose to keep games against opponents with no Torvik rating rather than dropping them. After fixing all 11 Division I aliases, this affects 1 ACC team-game row out of 215 (California vs. Adams State). We kept the game because it is an official result that counts toward California's win-loss record; dropping it would make our standings disagree with actual results and alter win percentages and close-game counts. The trade-off is that Question 2's average opponent Barthag skips unrated opponents and averages only rated games, which we make transparent by reporting the unrated count alongside every team. Our other alternative was assigning a low placeholder Barthag to unrated teams, which would pull California's schedule strength down by an arbitrary amount depending on the constant we invented. Keeping the game and excluding it from the Barthag average adds the fewest artificial assumptions to the data.

### 3. Trust
If this pipeline ran automatically every morning for the rest of the season, the most likely first point of failure is the team-name crosswalk. A new opponent could appear with a spelling difference between ESPN and Torvik; without our `known_unrated` review assertion, a Division I school would quietly fall through as unrated and shrink the sample sizes in Questions 2 and 6. After that, the biggest risks are ESPN changing the structure of its undocumented JSON (which would trigger a `KeyError` in our extract step) or Bart Torvik returning an HTML error page, rate-limit response, or renamed column header instead of the expected CSV. To catch problems early, we would have the daily job log a short health summary—games and summaries pulled, newly unmatched team names, unrated-opponent counts, and whether every ACC team's ESPN record matches Torvik's record—and send an alert on any exception or unexpected jump in unmatched teams.

### 4. Your Numbers and Torvik's
The clearest disagreement between our calculations and Torvik's ratings is **Syracuse**. From our ESPN box scores over 11 games, Syracuse's raw efficiency margin is **+27.5** points per 100 possessions, whereas Torvik's adjusted efficiency margin is **+14.4**—a gap of **+13.1** points that makes Syracuse look much stronger on raw numbers (on the opposite end, Louisville sits at **+11.9** raw vs. **+23.1** adjusted, a **-11.2** gap). This happens because our raw efficiency reflects only the opponents each team actually played (Syracuse has the easiest ACC schedule at 0.393 average opponent Barthag, while Louisville has the hardest at 0.688), whereas Torvik adjusts for opponent quality and game location across all of Division I. For judging true team quality, we trust Torvik's adjusted rating more because it corrects for schedule strength; however, our raw numbers are still valuable for showing what actually happened on the court, with the caveat that early-season sample sizes (11–13 games) can swing raw margins quickly.

### 5. Teamwork
Our team divided ownership across the core components of the system while collaborating in a shared GitHub repository: Fabi focused on the Torvik/ESPN extraction pipeline, crosswalk fixes, and notebook documentation; Sam led the SQLite schema, SQL analysis queries, and charts; and Michael built and deployed the FastAPI application on PythonAnywhere and verified the live API endpoints. All three of us reviewed the final notebook, debugged the `team_games` margin assertion together, and split the recorded presentation. With one more week, we would automate daily Torvik CSV pulls via a scheduled script so Question 6 could test games across more frequent snapshots, expand Question 5 to include rebounding and assist shares, and add a caching/status endpoint to our API.
