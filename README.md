
# ACC Reality Check — DS2002 Capstone (Fall 2026)

## Project Overview

Which ACC men's basketball teams have earned their records against strong opponents, and which teams' records overstate or understate their underlying performance?

This project combines Bart Torvik's college basketball ratings with ESPN game results and player box scores. Through an extract, transform, and load (ETL) pipeline, we analyze team performance, strength of schedule, scoring efficiency, recent form, player dependence, and the predictive usefulness of team ratings.

## Team Members

- Samuel Bromberg
- Fabrizzio Espinoza
- Michael Hunter

## Presentation

- [Recorded Presentation](https://youtu.be/0x0Wmq0kTFg)
- [Presentation Slides](presentation/Presentation_Deck.pdf)

## Data Sources and Pull Dates

### Bart Torvik Team Ratings (CSV)

- Source: https://barttorvik.com/2027_team_results.csv
- Snapshots collected: November 18, December 14, and December 17, 2026.
- Each snapshot contains ratings for 365 Division I basketball teams.

### ESPN Public API (JSON)

- Scoreboard: https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard
- Game summaries: https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary
- Data collected through December 17, 2026, covering completed games from November 1 through December 16, 2026.

## How to Run the Notebook

1. Clone this repository or open the [final notebook in Google Colab](https://colab.research.google.com/github/Fespinoza1477/Capstone-Final-Project/blob/main/2026-11-18%20%E2%80%94%20ACC%20Reality%20Check%20Starter%20%E2%80%94%20Template.ipynb).
2. Ensure the three dated Torvik CSV snapshots are available in the `data/` directory.
3. Select **Restart and Run All** to execute the notebook from beginning to end.
4. Review the generated database, SQL query results, visualizations, and API validation checks.

The notebook uses Python, pandas, NumPy, Requests, Matplotlib, and SQLite. Cached ESPN responses are stored in the `raw/` directory to improve reproducibility and reduce unnecessary API requests.

The pipeline rebuilds the SQLite database and verifies that repeated loading does not duplicate records.

## Data Pipeline

1. **Extract:** Collect Bart Torvik ratings and ESPN scoreboard and game-summary data.
2. **Transform:** Standardize team names, resolve cross-source discrepancies, convert game dates from UTC to Eastern time, retain completed games, estimate possessions, and flatten player box scores.
3. **Load:** Store the transformed data in six SQLite tables with primary keys and repeatable loading logic.
4. **Analyze:** Execute SQL queries addressing all six research questions and generate visualizations.
5. **Publish:** Serve the results through a FastAPI application hosted on PythonAnywhere.

## SQLite Database

The database (`acc.db`) contains six tables:

| Table | Primary Key | Rows | Description |
|---|---|---:|---|
| `teams` | `espn_id` | 170 | ESPN and Torvik team names and ACC membership |
| `team_crosswalk` | `(source, name)` | 339 | Team-name mappings between ESPN and Torvik |
| `ratings` | `(team, snapshot_date)` | 1,095 | Team ratings across three historical snapshots |
| `games` | `game_id` | 214 | Completed games, dates, scores, and neutral-site indicators |
| `team_games` | `(game_id, team_id)` | 428 | Team-level results, box scores, margins, and estimated possessions |
| `player_games` | `(game_id, player_id)` | 4,644 | Individual player statistics from game box scores |

The analysis covers all 18 ACC teams and 215 ACC team-game observations. An ACC-versus-ACC matchup contributes two ACC team-game observations but counts as one unique game.

## Key Findings

- **Record versus rating:** Winning percentage and adjusted efficiency margin have a correlation of 0.56. Pittsburgh has the strongest record relative to its rating, while Clemson has the weakest relative to the fitted trend.
- **Strength of schedule:** Louisville has the strongest schedule, with an average opponent Barthag of 0.688, while Syracuse has the weakest at 0.393.
- **Recent form:** Syracuse's five-game average scoring margin is 10.4 points above its season average, while North Carolina's is 9.8 points below its season average.
- **Pace and efficiency:** Georgia Tech plays the fastest at 74.7 possessions per game, while Boston College plays the slowest at 63.6. Syracuse has the largest positive raw-to-adjusted efficiency margin gap at +13.1.
- **Player dependence:** Paul McNeil Jr. accounts for 24.4% of NC State's total points, the highest leading-scorer share in the ACC.
- **Predictive accuracy:** Using only Torvik ratings collected before each game, the higher-rated team won 96 of 126 eligible games (76.2%).

## Live API

- **Base URL:** https://michaelhunterds2002.pythonanywhere.com
- **Interactive API Documentation:** https://michaelhunterds2002.pythonanywhere.com/docs

The API is implemented using FastAPI and reads from the SQLite database stored alongside `api/main.py`. It uses parameterized SQL queries and provides appropriate error responses for invalid requests.

### API Routes

| Endpoint | Description |
|---|---|
| `GET /teams` | Returns all 18 ACC teams and their records, efficiency margins, average opponent Barthag, and classification labels. |
| `GET /teams/{team}` | Returns an individual team's summary and five most recent games. |
| `GET /games?date=YYYY-MM-DD` | Returns completed games played on the specified Eastern date. |
| `GET /matchup?a=TEAM1&b=TEAM2` | Compares two teams' ratings and identifies the favorite. |
| `GET /leaders?stat=STAT` | Returns ACC player leaders in points, rebounds, assists, steals, or blocks per game. |

Unknown teams return a `404` response, while invalid dates and unsupported player statistics return a `400` response.

### Example API Requests

- [All ACC teams](https://michaelhunterds2002.pythonanywhere.com/teams)
- [Virginia team summary](https://michaelhunterds2002.pythonanywhere.com/teams/Virginia)
- [Virginia versus Duke](https://michaelhunterds2002.pythonanywhere.com/matchup?a=Virginia&b=Duke)
- [ACC scoring leaders](https://michaelhunterds2002.pythonanywhere.com/leaders?stat=points)

When the database is updated, the corresponding copy in the `api/` directory and the database deployed on PythonAnywhere must also be updated. Section 6 of the notebook checks that the published API matches the locally generated database.

## Reflection

### 1. The Crosswalk

Our initial automated name-matching process left 12 ESPN teams without a corresponding Torvik match. We manually resolved 11 discrepancies using an explicit mapping of ESPN names to Torvik names. Examples include mapping Miami to Miami FL, Ole Miss to Mississippi, and UConn to Connecticut. Adams State remained unmatched because it does not have a Division I Torvik rating.

We implemented validation checks to ensure that all 18 ACC teams were correctly matched. If an ACC team had remained unmatched, it could have been excluded from our ACC analysis, and its opponents' strength-of-schedule calculations could have been distorted.

### 2. A Pipeline Decision

We decided to retain games against opponents without Torvik ratings rather than removing them entirely. This affected one ACC team-game observation out of 215: California's game against Adams State.

Removing the game would have changed California's record and potentially affected other analyses. However, assigning Adams State an estimated Barthag would have introduced an arbitrary assumption. We therefore retained the game for record and performance calculations while excluding the unrated opponent from the average opponent Barthag calculation.

### 3. Trust

If our pipeline ran automatically every morning, one likely source of failure would be the team-name crosswalk. Changes in naming conventions or the introduction of new opponents could create unmatched teams. Changes to ESPN's JSON structure or Torvik's CSV format could also prevent the extraction and transformation stages from running correctly.

To detect these problems, we would monitor the number of unmatched teams, completed games, downloaded summaries, and database records. We would also compare ESPN-derived ACC records against Torvik records and generate alerts whenever these validation checks failed.

### 4. Our Numbers and Torvik's Ratings

The clearest disagreement between our raw calculations and Torvik's adjusted ratings was Syracuse. Its raw efficiency margin was +27.5 points per 100 possessions, compared with an adjusted margin of +14.4, producing a difference of +13.1.

Syracuse also had the weakest ACC schedule in our analysis, with an average opponent Barthag of 0.393. We believe Torvik's adjusted efficiency margin provides a more informative measure of underlying team quality because it accounts for opponent strength and game location. However, our raw calculations remain useful for understanding actual performance against the opponents a team has played.

### 5. Teamwork

Michael served as our primary coder. He developed the notebook's data pipeline, analysis, and API. Sam reviewed the code, provided comments, feedback, and corrected portions of the code to improve accuracy and reproducibility. Fabri focused on presentation production and coordination, helping communicate our group's findings to the audience.

With another week, we would automate more frequent historical Torvik rating collections, maintain a single canonical notebook throughout development, and require database and API consistency checks before finalizing repository updates.

## Limitations

Our analysis represents an early-season snapshot of ACC basketball, with teams having played approximately 11–13 games each. Consequently, individual games can substantially affect team records, efficiency margins, and strength-of-schedule estimates.

Only three dated Torvik snapshots were available. To prevent look-ahead bias, our predictive analysis used strictly earlier rating snapshots for each eligible game. This excluded 88 completed games without an earlier snapshot. The ratings used for prediction were a median of 10 days old, limiting how confidently our results can be generalized to continuously updated ratings.

## Course Information

DS2002 — Data Science Systems  
University of Virginia  
Fall 2026
