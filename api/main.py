"""ACC Reality Check API. Reads only acc.db, which sits next to this file."""
import datetime as dt
import sqlite3
import statistics
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query

DB_PATH = Path(__file__).parent / "acc.db"

app = FastAPI(
    title="ACC Reality Check API",
    description="Torvik ratings plus ESPN results for the 18 ACC men's basketball teams. "
                "Data sources: Bart Torvik (barttorvik.com) and ESPN's public site API (site.api.espn.com).",
)


def query(sql, params=()):
    """Run a read-only query. Values from a request always travel in `params` and are bound to ? placeholders."""
    con = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in con.execute(sql, params).fetchall()]
    finally:
        con.close()


# One summary row per ACC team: record, efficiency margin, and average opponent Barthag (newest snapshot)
SUMMARY_SQL = """
SELECT t.espn_name                                   AS team,
       COUNT(*)                                      AS games,
       SUM(g.win)                                    AS wins,
       COUNT(*) - SUM(g.win)                         AS losses,
       ROUND(r.adjoe - r.adjde, 2)                   AS eff_margin,
       ROUND(AVG(opp_r.barthag), 3)                  AS avg_opp_barthag,
       COUNT(*) - COUNT(opp_r.barthag)               AS unrated_opponents
FROM team_games g
JOIN teams t   ON t.espn_id = g.team_id AND t.is_acc = 1
JOIN teams opp ON opp.espn_id = g.opp_id
JOIN ratings r ON r.team = t.torvik_name
              AND r.snapshot_date = (SELECT MAX(snapshot_date) FROM ratings)
LEFT JOIN ratings opp_r ON opp_r.team = opp.torvik_name
              AND opp_r.snapshot_date = (SELECT MAX(snapshot_date) FROM ratings)
GROUP BY t.espn_id
ORDER BY t.espn_name
"""


def team_summaries():
    rows = query(SUMMARY_SQL)
    if not rows:
        return rows
    median_opp = statistics.median(r["avg_opp_barthag"] for r in rows if r["avg_opp_barthag"] is not None)
    # rank 1 = best, for win percentage and for efficiency margin
    by_win = sorted(rows, key=lambda r: -r["wins"] / r["games"])
    by_margin = sorted(rows, key=lambda r: -r["eff_margin"])
    win_rank = {r["team"]: i + 1 for i, r in enumerate(by_win)}
    margin_rank = {r["team"]: i + 1 for i, r in enumerate(by_margin)}
    for r in rows:
        r["record"] = f"{r['wins']}-{r['losses']}"
        r["win_pct"] = round(r["wins"] / r["games"], 3)
        gap = margin_rank[r["team"]] - win_rank[r["team"]]      # positive: record ranks higher than rating
        soft = r["avg_opp_barthag"] is not None and r["avg_opp_barthag"] < median_opp
        if r["losses"] == 0 and soft:
            r["label"] = "Unbeaten, soft schedule"
        elif r["losses"] == 0:
            r["label"] = "Unbeaten, tested schedule"
        elif gap >= 4:
            r["label"] = "Record looks better than rating"
        elif gap <= -4:
            r["label"] = "Rating looks better than record"
        else:
            r["label"] = "Record matches rating"
    return rows


@app.get("/")
def root():
    return {"routes": ["/teams", "/teams/{team}", "/games?date=YYYY-MM-DD",
                       "/matchup?a=...&b=...", "/leaders?stat=points|rebounds|assists|steals|blocks"],
            "docs": "/docs"}


@app.get("/teams")
def teams():
    """All 18 ACC teams with record, efficiency margin, average opponent Barthag, and a short label."""
    return team_summaries()


@app.get("/teams/{team}")
def team_detail(team: str):
    """One team's summary and its last five games. Unknown team: 404."""
    match = next((r for r in team_summaries() if r["team"].lower() == team.strip().lower()), None)
    if match is None:
        raise HTTPException(status_code=404, detail=f"No ACC team named '{team}'")
    last5 = query("""
        SELECT g.game_date, opp.espn_name AS opponent, g.site, g.pts_for, g.pts_against, g.margin, g.win
        FROM team_games g
        JOIN teams t   ON t.espn_id = g.team_id
        JOIN teams opp ON opp.espn_id = g.opp_id
        WHERE t.espn_name = ?
        ORDER BY g.game_date DESC, g.game_id DESC
        LIMIT 5
    """, (match["team"],))
    return {**match, "last_five_games": last5}


@app.get("/games")
def games_on(date: str):
    """Every game on one Eastern date, with both teams and both scores."""
    try:
        day = dt.date.fromisoformat(date)
    except ValueError:
        raise HTTPException(status_code=400, detail="date must look like YYYY-MM-DD")
    return query("""
        SELECT g.game_id, g.game_date, h.espn_name AS home_team, a.espn_name AS away_team,
               g.home_score, g.away_score, g.neutral_site
        FROM games g
        JOIN teams h ON h.espn_id = g.home_id
        JOIN teams a ON a.espn_id = g.away_id
        WHERE g.game_date = ?
        ORDER BY g.start_utc
    """, (day.isoformat(),))


def current_rating(name):
    """Newest-snapshot rating for a team, by ESPN name or Torvik name."""
    rows = query("""
        SELECT r.team, r.adjoe, r.adjde, r.barthag, r.snapshot_date
        FROM ratings r
        WHERE r.snapshot_date = (SELECT MAX(snapshot_date) FROM ratings)
          AND (LOWER(r.team) = LOWER(?)
               OR r.team IN (SELECT torvik_name FROM teams WHERE LOWER(espn_name) = LOWER(?)))
        LIMIT 1
    """, (name.strip(), name.strip()))
    if not rows:
        raise HTTPException(status_code=404, detail=f"No current rating for '{name}'")
    r = rows[0]
    r["eff_margin"] = round(r["adjoe"] - r["adjde"], 2)
    return r


@app.get("/matchup")
def matchup(a: str, b: str):
    """Two teams' current ratings, the favorite (higher Barthag), and the efficiency margin gap."""
    if a.strip().lower() == b.strip().lower():
        raise HTTPException(status_code=400, detail="a and b must be different teams")
    ra, rb = current_rating(a), current_rating(b)
    if ra["barthag"] == rb["barthag"]:
        favorite = None
    else:
        favorite = ra["team"] if ra["barthag"] > rb["barthag"] else rb["team"]
    return {
        "snapshot_date": ra["snapshot_date"],
        "team_a": {k: ra[k] for k in ("team", "adjoe", "adjde", "eff_margin", "barthag")},
        "team_b": {k: rb[k] for k in ("team", "adjoe", "adjde", "eff_margin", "barthag")},
        "favorite": favorite,
        "barthag_gap": round(abs(ra["barthag"] - rb["barthag"]), 3),
        "eff_margin_gap": round(ra["eff_margin"] - rb["eff_margin"], 2),   # positive: a is ahead
    }


# stat name in the URL -> column in player_games (fixed list, never taken from the request)
STAT_COLUMNS = {"points": "pts", "rebounds": "reb", "assists": "ast", "steals": "stl", "blocks": "blk"}


@app.get("/leaders")
def leaders(stat: str, limit: int = Query(10, ge=1, le=100)):
    """ACC players ranked by a per-game stat. Any other stat: 400."""
    col = STAT_COLUMNS.get(stat.lower())
    if col is None:
        raise HTTPException(status_code=400, detail=f"stat must be one of {sorted(STAT_COLUMNS)}")
    return query(f"""
        SELECT p.player_name AS player, t.espn_name AS team, COUNT(*) AS games,
               SUM(p.{col}) AS total, ROUND(AVG(p.{col}), 1) AS per_game
        FROM player_games p
        JOIN teams t ON t.espn_id = p.team_id AND t.is_acc = 1
        GROUP BY p.team_id, p.player_id
        ORDER BY AVG(p.{col}) DESC, total DESC
        LIMIT ?
    """, (limit,))
    