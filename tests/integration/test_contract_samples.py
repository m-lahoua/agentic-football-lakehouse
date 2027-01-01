"""Offline acceptance oracle for the Bundesliga source samples."""
import csv
from collections import Counter, defaultdict
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import re

import pytest
from backend.contracts.common import DataScope, match_id, team_id

ALIASES = {
    "Bayern München": ("FC Bayern München", 40),
    "Bor. Mönchengladbach": ("Borussia Mönchengladbach", 87),
    "TSG 1899 Hoffenheim": ("TSG Hoffenheim", 175),
    "Werder Bremen": ("SV Werder Bremen", 134),
}
SCOPE = DataScope(competition_id="de-bundesliga-1", season_id="de-bundesliga-1:2019")
REPO_ROOT = Path(__file__).resolve().parents[2]
JSON_SAMPLE = Path("openligadb_samples/bundesliga_sample.json")
CSV_SAMPLE = Path("openfootball_samples/bundesliga_sample.csv")


def sample_path(relative: Path, override: str) -> Path:
    configured = os.environ.get(override)
    if configured:
        path = Path(configured)
        if not path.is_file():
            pytest.fail(f"{override} points to a missing file: {path}")
        return path

    for root in (REPO_ROOT, REPO_ROOT / "initial data study"):
        if (path := root / relative).is_file():
            return path
    pytest.skip(f"Source sample absent: {relative}. Set {override} for a local copy.")


def team_kpis(fixtures):
    facts = defaultdict(list)
    for (home, away), (h, a, _, _) in fixtures.items():
        facts[home].append((h, a))
        facts[away].append((a, h))
    result = {}
    for club, rows in facts.items():
        n = len(rows)
        w = sum(h > a for h, a in rows)
        d = sum(h == a for h, a in rows)
        gf, ga = map(sum, zip(*rows))
        clean = sum(a == 0 for _, a in rows)
        points = 3 * w + d
        result[club] = (n, w, d, n-w-d, gf, ga, gf-ga, points, clean,
                        100*w/n, points/n, gf/n, 100*clean/n)
    return result


def test_supplied_bundesliga():
    j = sample_path(JSON_SAMPLE, "BUNDESLIGA_JSON_PATH")
    c = sample_path(CSV_SAMPLE, "BUNDESLIGA_CSV_PATH")
    identities = [(len(p.read_bytes()), sha256(p.read_bytes()).hexdigest()) for p in (j,c)]
    print("Local sample identities:", identities)
    matches = json.loads(j.read_text(encoding="utf-8-sig"))
    with c.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(matches) == len(rows) == len({m["matchID"] for m in matches}) == 306
    assert {(m["leagueShortcut"], str(m["leagueSeason"]), m["leagueId"]) for m in matches} == {("bl1","2019",4362)}
    teams = {m[k]["teamName"]: m[k]["teamId"] for k in ("team1","team2") for m in matches}
    assert len(teams) == len(set(teams.values())) == 18
    assert all(teams[name] == native for name,native in ALIASES.values())
    # Frozen local seed slots for this edition. Later provider mappings attach to these issued IDs.
    registry = {name: team_id(f"de:registry:club-{native}") for name,native in teams.items()}
    api, historical = {}, {}
    events = Counter()
    kinds = Counter()
    for m in matches:
        home, away = (m[k]["teamName"] for k in ("team1","team2"))
        results = m["matchResults"]
        kinds.update(r["resultTypeKind"] for r in results)
        ft, = (r for r in results if r["resultTypeKind"] == "After90Minutes")
        ht, = (r for r in results if r["resultTypeKind"] == "HalfTime")
        h,a = ft["pointsTeam1"], ft["pointsTeam2"]
        assert m["matchIsFinished"] and 0 <= ht["pointsTeam1"] <= h and 0 <= ht["pointsTeam2"] <= a
        api[home,away] = h,a,m["group"]["groupOrderID"],m["matchDateTime"][:10]
        for g in m["goals"]:
            events["total"] += 1
            if g["scoreTeam1"] == g["scoreTeam2"] == 0 and not g.get("scoringTeamId"):
                events["scoreless"] += 1
            elif g["scoreTeam1"] > h or g["scoreTeam2"] > a:
                events["excess"] += 1
    raw_pairs = {(r["Team 1"],r["Team 2"]) for r in rows}
    assert len(raw_pairs & api.keys()) == 182
    for r in rows:
        home,away = (ALIASES.get(r[k], (r[k],))[0] for k in ("Team 1","Team 2"))
        assert re.fullmatch(r"[0-9]+-[0-9]+", r["FT"])
        h,a = map(int,r["FT"].split("-"))
        historical[home,away] = h,a,int(r["Round"]),datetime.strptime(r["Date"], "%a %b %d %Y").date().isoformat()
    assert api == historical and len(api) == 306
    assert len({match_id(SCOPE, registry[h], registry[a], double_round_robin=True) for h,a in api}) == 306
    assert kinds == {"HalfTime":306,"After90Minutes":306}
    assert events == {"total":994,"scoreless":11,"excess":1}
    assert {day for _,_,day,_ in api.values()} == set(range(1,35))
    assert sum(h+a for h,a,_,_ in api.values()) == 982
    assert Counter((h>a)-(h<a) for h,a,_,_ in api.values()) == {1:123,-1:115,0:68}
    left,right = team_kpis(api),team_kpis(historical)
    assert left == right and sum(map(len,left.values())) == 234
    assert all(v[0] == 34 for v in left.values())
    assert tuple(sum(v[i] for v in left.values()) for i in (0,4,5)) == (612,982,982)
    assert left["FC Bayern München"][:8] == (34,26,4,4,100,32,68,82)
    if identities != [(599484,"184aa074e73a36f01dc9506e8792412e85c82cf5a12ae299a4b0c2b5ac1c3f16"),
                      (16667,"405099f578a3c9c5966545eeba525d40574c225379e8453190f3159c160b8061")]:
        import warnings
        warnings.warn(f"Different local copies independently verified: {identities}")
