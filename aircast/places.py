"""places.py — turn geocoder JSON into one trusted coordinate per city.

Course concepts:

* ``pd.json_normalize`` (Assignment 06 / Unit 4) flattens the nested
  ``results`` list. Each result carries ``postcodes`` (a nested list) plus
  scalar fields, so a plain ``DataFrame(...)`` would leave a list in a cell.
* ``pd.concat(ignore_index=True)`` (Assignment 05 / Unit 3) stacks the nine
  per-city candidate tables into one long frame.
* ``DataFrame.apply(axis=1, lambda ...)`` (Assignment 04 / Unit 2) scores each
  candidate against the label we wanted, using **rapidfuzz** fuzzy matching
  (Assignment 07 / Unit 5).
* **Human in the loop** (Assignment 07): when two candidates are close, the
  code refuses to guess. A person records the chosen ``place_id`` in
  ``data/review/place_decisions.csv``; that file is the only manual input.

Why matching is necessary at all: asking the geocoder for "Syracuse" returns
Syracuse NY, Syracuse KS, Syracuse IN, Syracuse UT *and* Syracuse, Sicily.
Asking for "Salt Lake City" returns the city, a KOA campground, a heliport and
an airport. Exact string equality on ``name`` does not decide between them.
"""

from __future__ import annotations

import re

import pandas as pd
from rapidfuzz import fuzz

from .errors import PlaceResolutionError
from .settings import (
    CITIES,
    DECISIONS_FILE,
    EXPECTED_COUNTRY_CODE,
    REVIEW_GAP_THRESHOLD,
    REVIEW_SCORE_THRESHOLD,
    slugify,
)

CANDIDATE_COLUMNS = (
    "query",
    "place_id",
    "name",
    "admin1",
    "country",
    "country_code",
    "latitude",
    "longitude",
    "population",
    "timezone",
)


def normalize_text(value: str) -> str:
    """Lowercase, drop punctuation, collapse whitespace, for fair comparison."""
    cleaned = re.sub(r"[^a-z0-9]+", " ", str(value).lower())
    return cleaned.strip()


def flatten_candidates(payloads: dict[str, dict]) -> pd.DataFrame:
    """One row per geocoder candidate, with the query that produced it.

    ``json_normalize`` flattens the nested response; ``concat`` stacks the
    per-query frames. Missing optional fields (e.g. ``population`` for a small
    place) are added as NA rather than crashing on a missing key.
    """
    frames: list[pd.DataFrame] = []
    for query, payload in payloads.items():
        results = payload.get("results", [])
        frame = pd.json_normalize(results, sep="_") if results else pd.DataFrame()
        frame["query"] = query
        frames.append(frame)

    if not frames:
        return pd.DataFrame(columns=[*CANDIDATE_COLUMNS, "candidate_label"])

    candidates = pd.concat(frames, ignore_index=True)
    candidates = candidates.rename(columns={"id": "place_id"})
    for column in CANDIDATE_COLUMNS:
        if column not in candidates.columns:
            candidates[column] = pd.NA

    out = candidates[[*CANDIDATE_COLUMNS]].copy()
    for column in ("name", "admin1", "country", "country_code"):
        out[column] = out[column].astype("string").str.strip()
    # Vectorized .str cleaning, the same idea as Assignment 05's employee IDs.
    out["candidate_label"] = (
        out["name"].fillna("") + ", " + out["admin1"].fillna("")
    ).str.strip()
    out["population"] = pd.to_numeric(out["population"], errors="coerce").fillna(0)
    return out


def score_candidates(candidates: pd.DataFrame) -> pd.DataFrame:
    """Add a fuzzy score to every US candidate, per query.

    A hard country filter comes first (no Syracuse in Sicily), then
    ``token_sort_ratio`` compares the wanted label ("Syracuse, New York") with
    the candidate label ("Syracuse, Kansas"). Population is retained as the
    deterministic tie-breaker when two names score identically.
    """
    label_by_query = {city["query"]: city["label"] for city in CITIES}
    scored = candidates[candidates["country_code"] == EXPECTED_COUNTRY_CODE].copy()
    if scored.empty:
        raise PlaceResolutionError("No US candidates in any geocoder response")
    scored["target_label"] = scored["query"].map(label_by_query)
    scored["score"] = scored.apply(
        lambda row: round(
            fuzz.token_sort_ratio(
                normalize_text(row["target_label"]),
                normalize_text(row["candidate_label"]),
            ),
            1,
        ),
        axis=1,
    )
    return scored.sort_values(
        ["query", "score", "population"], ascending=[True, False, False]
    ).reset_index(drop=True)


def audit_matches(scored: pd.DataFrame) -> pd.DataFrame:
    """One row per query: best candidate, runner-up, gap, and needs_review.

    The gap is what makes the human-in-the-loop rule honest. A top score of
    100 is not enough on its own: "Salt Lake City, Utah" (100.0) and "Salt
    Lake City KOA, Utah" (90.9) are only 9.1 apart, so a person confirms it.
    """
    rows: list[dict] = []
    for query, group in scored.groupby("query", sort=False):
        best = group.iloc[0]
        runner = group.iloc[1] if len(group) > 1 else None
        best_score = float(best["score"])
        runner_score = float(runner["score"]) if runner is not None else 0.0
        gap = best_score - runner_score
        rows.append(
            {
                "query": query,
                "target_label": best["target_label"],
                "best_candidate": best["candidate_label"],
                "best_place_id": int(best["place_id"]),
                "best_score": best_score,
                "runner_up": runner["candidate_label"] if runner is not None else "",
                "runner_up_score": runner_score,
                "gap": round(gap, 1),
                "needs_review": bool(
                    best_score < REVIEW_SCORE_THRESHOLD or gap < REVIEW_GAP_THRESHOLD
                ),
                "auto_place_id": int(best["place_id"]),
            }
        )
    return pd.DataFrame(rows)


def load_decisions(path=DECISIONS_FILE) -> dict[str, int]:
    """Read the committed human decisions: query -> approved place_id."""
    if not path.exists():
        return {}
    decisions = pd.read_csv(path)
    required = {"query", "place_id"}
    if not required.issubset(decisions.columns):
        raise PlaceResolutionError(f"{path} needs columns {sorted(required)}")
    return {
        str(row["query"]): int(row["place_id"])
        for row in decisions.to_dict("records")
    }


def resolve_places(
    audit: pd.DataFrame, candidates: pd.DataFrame, decisions: dict[str, int] | None = None
) -> pd.DataFrame:
    """Return one row per city: a trusted id, label, coordinates and timezone.

    Auto-resolved queries use the best fuzzy match. Flagged queries MUST have
    an approved id in the decisions file; otherwise the pipeline stops with a
    message telling the operator exactly which CSV to edit.
    """
    if decisions is None:
        decisions = load_decisions()
    by_id = candidates.set_index("place_id", drop=False)
    rows: list[dict] = []
    for record in audit.to_dict("records"):
        query = record["query"]
        chosen_id = int(record["auto_place_id"])
        status = "auto"
        if record["needs_review"]:
            if query not in decisions:
                raise PlaceResolutionError(
                    f"Ambiguous geocoder result for {query!r} "
                    f"(best {record['best_score']}, runner-up "
                    f"{record['runner_up_score']}). Add a row with query={query!r} "
                    f"and the approved place_id to {DECISIONS_FILE}."
                )
            chosen_id = int(decisions[query])
            status = "human-reviewed"
        if chosen_id not in by_id.index:
            raise PlaceResolutionError(
                f"Decision for {query!r} names place_id {chosen_id}, "
                "which is not in the geocoder results."
            )
        place = by_id.loc[chosen_id]
        if isinstance(place, pd.DataFrame):
            place = place.iloc[0]
        label = str(record["target_label"])
        rows.append(
            {
                "city_id": slugify(label),
                "query": query,
                "label": label,
                "place_id": chosen_id,
                "latitude": float(place["latitude"]),
                "longitude": float(place["longitude"]),
                "timezone": str(place["timezone"]),
                "population": int(place["population"]),
                "match_score": float(record["best_score"]),
                "match_status": status,
            }
        )
    return pd.DataFrame(rows).sort_values("label").reset_index(drop=True)
