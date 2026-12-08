"""test_places.py — JSON flattening, fuzzy matching, and the human decision."""

from __future__ import annotations

import pytest

from aircast.errors import PlaceResolutionError
from aircast.places import (
    audit_matches,
    flatten_candidates,
    normalize_text,
    resolve_places,
    score_candidates,
)


def test_flatten_candidates_stacks_queries_and_keeps_nested_fields(geo_payloads):
    candidates = flatten_candidates(geo_payloads)

    # json_normalize + concat: 3 Syracuse results + 2 Salt Lake City results.
    assert len(candidates) == 5
    assert set(candidates["query"]) == {"Syracuse", "Salt Lake City"}
    assert "candidate_label" in candidates.columns
    assert "Syracuse, New York" in candidates["candidate_label"].tolist()
    assert 5140405 in candidates["place_id"].tolist()


def test_normalize_text_is_punctuation_insensitive():
    assert normalize_text("Salt Lake City, Utah!") == "salt lake city utah"


def test_score_candidates_prefers_the_right_state_and_filters_abroad(geo_payloads):
    scored = score_candidates(flatten_candidates(geo_payloads))

    # The Italian result must be gone; the New York result must beat Kansas.
    assert "IT" not in scored["country_code"].tolist()
    syr = scored[scored["query"] == "Syracuse"].set_index("admin1")["score"]
    assert syr["New York"] == 100.0
    assert syr["Kansas"] < 70


def test_audit_flags_close_matches_for_human_review(geo_payloads):
    audit = audit_matches(score_candidates(flatten_candidates(geo_payloads)))
    by_query = audit.set_index("query")

    assert not bool(by_query.loc["Syracuse", "needs_review"])
    assert bool(by_query.loc["Salt Lake City", "needs_review"])
    assert by_query.loc["Salt Lake City", "gap"] < 10


def test_resolve_places_requires_a_decision_for_flagged_queries(geo_payloads):
    candidates = flatten_candidates(geo_payloads)
    audit = audit_matches(score_candidates(candidates))

    with pytest.raises(PlaceResolutionError, match="place_decisions.csv"):
        resolve_places(audit, candidates, decisions={})

    places = resolve_places(audit, candidates, decisions={"Salt Lake City": 5780993})
    assert len(places) == 2
    statuses = places.set_index("query")["match_status"]
    assert statuses["Syracuse"] == "auto"
    assert statuses["Salt Lake City"] == "human-reviewed"
    assert places.set_index("query").loc["Syracuse", "latitude"] == pytest.approx(43.04812)


def test_resolve_places_rejects_an_unknown_decision(geo_payloads):
    candidates = flatten_candidates(geo_payloads)
    audit = audit_matches(score_candidates(candidates))
    with pytest.raises(PlaceResolutionError, match="not in the geocoder results"):
        resolve_places(audit, candidates, decisions={"Salt Lake City": 999999})


def test_real_decisions_file_is_readable():
    from aircast.places import load_decisions

    decisions = load_decisions()
    assert isinstance(decisions, dict)
    assert decisions["Salt Lake City"] == 5780993
