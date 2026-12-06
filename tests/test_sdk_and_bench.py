"""Standalone unit tests for sunfield SDK defaults and SunfieldBench v0.1 scoring."""

from __future__ import annotations

import httpx
import pytest
from sunfield import InsufficientCreditsError, Sunfield

from sunfieldbench import BENCHMARK_TASKS, score_telemetry


def test_sdk_default_base_url_and_balance_call():
    def _handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer sunfield_sk_test"
        if request.url.path == "/v1/account/balance":
            return httpx.Response(
                200,
                json={"account_id": "acc_1", "balance_microusd": 1_000_000, "balance_usd": 1.0},
            )
        if request.url.path == "/v1/sessions":
            return httpx.Response(402, json={"detail": "Insufficient credits"})
        return httpx.Response(404)

    sf = Sunfield(api_key="sunfield_sk_test")
    assert sf.base_url == "https://sunfield.dev"
    sf._http = httpx.Client(base_url=sf.base_url, transport=httpx.MockTransport(_handler), headers=sf._http.headers)
    try:
        bal = sf.balance()
        assert bal.balance_usd == 1.0
        with pytest.raises(InsufficientCreditsError):
            sf.sessions.create(preset="studio")
    finally:
        sf.close()


def test_sunfieldbench_has_8_deterministic_tasks_and_scores_correctly():
    assert len(BENCHMARK_TASKS) == 8
    t0 = BENCHMARK_TASKS[0]
    ok, checks = score_telemetry(
        t0,
        {
            "collisions": [],
            "floating_objects": [],
            "objects": [
                {
                    "name": "StudioFloor",
                    "type": "MESH",
                    "visible_in_camera": True,
                    "clipped_by_frustum": True,
                    "screen_coverage_pct": 85.0,
                },
                {
                    "name": "BenchHeroProduct",
                    "type": "MESH",
                    "visible_in_camera": True,
                    "clipped_by_frustum": False,
                    "screen_coverage_pct": 14.5,
                },
            ],
        },
        {"rgb", "depth"},
    )
    assert ok is True
    assert all(checks.values())

    bad, bad_checks = score_telemetry(
        t0,
        {
            "collisions": [{"a": "X", "b": "Y", "penetration_depth": 0.02}],
            "floating_objects": ["X"],
            "objects": [
                {
                    "name": "BenchHeroProduct",
                    "type": "MESH",
                    "visible_in_camera": True,
                    "clipped_by_frustum": True,
                    "screen_coverage_pct": 0.5,
                }
            ],
        },
        {"rgb"},
    )
    assert bad is False
    assert bad_checks["zero_collisions"] is False
    assert bad_checks["zero_floating"] is False
    assert bad_checks["framing_ok"] is False
    assert bad_checks["passes_complete"] is False
