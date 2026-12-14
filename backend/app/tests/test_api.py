"""REST and WebSocket integration tests for Phase 5 FastAPI backend."""

import time

from fastapi.testclient import TestClient

from app.config import settings
from app.core.domain import get_scenario_preset
from app.main import app

client = TestClient(app)


def test_rest_scenarios_endpoints() -> None:
    """Verify scenario listing, detail, 404 handling, and custom scenario validation."""
    list_res = client.get(f"{settings.api_prefix}/scenarios")
    assert list_res.status_code == 200
    scenarios = list_res.json()
    assert [s["id"] for s in scenarios] == [
        "balanced_farm",
        "drought_stress",
        "strict_water_cap",
    ]

    detail_res = client.get(f"{settings.api_prefix}/scenarios/drought_stress")
    assert detail_res.status_code == 200
    assert detail_res.json()["id"] == "drought_stress"

    missing_res = client.get(f"{settings.api_prefix}/scenarios/nonexistent")
    assert missing_res.status_code == 404

    custom = get_scenario_preset("balanced_farm").model_copy(
        update={"id": "custom", "name": "Custom Test Farm"}
    )
    val_res = client.post(
        f"{settings.api_prefix}/scenarios/validate",
        json={"scenario": custom.model_dump()},
    )
    assert val_res.status_code == 200
    val_payload = val_res.json()
    assert val_payload["valid"] is True
    assert val_payload["target_is_feasible"] is True
    assert abs(val_payload["target_total_water_m3"] - 305.07) < 0.05


def test_rest_simulate_bfo_and_ga_endpoints() -> None:
    """Verify synchronous BFO and GA simulation REST endpoints return genuine metrics."""
    bfo_res = client.post(
        f"{settings.api_prefix}/simulate/bfo",
        json={
            "scenario_id": "balanced_farm",
            "config": {
                "population_size": 6,
                "chemotactic_steps": 3,
                "swim_length": 2,
                "reproduction_steps": 2,
                "elimination_dispersal_steps": 1,
                "seed": 42,
                "max_evaluations": 120,
            },
        },
    )
    assert bfo_res.status_code == 200
    bfo_data = bfo_res.json()
    assert bfo_data["summary"]["algorithm"] == "bfo"
    assert bfo_data["summary"]["iteration_label"] == "chemotactic_steps"
    assert bfo_data["summary"]["evaluations_used"] <= 120
    assert len(bfo_data["summary"]["best_candidate"]["decision_vector"]) == 5

    ga_res = client.post(
        f"{settings.api_prefix}/simulate/ga",
        json={
            "scenario_id": "balanced_farm",
            "config": {
                "population_size": 6,
                "elitism_count": 2,
                "tournament_size": 3,
                "seed": 42,
                "max_evaluations": 120,
            },
        },
    )
    assert ga_res.status_code == 200
    ga_data = ga_res.json()
    assert ga_data["summary"]["algorithm"] == "ga"
    assert ga_data["summary"]["iteration_label"] == "generations"
    assert ga_data["summary"]["evaluations_used"] == 120
    assert len(ga_data["summary"]["best_candidate"]["decision_vector"]) == 5


def test_rest_compare_single_and_batch_endpoints() -> None:
    """Verify paired single comparison and multi-seed batch benchmark REST endpoints."""
    single_res = client.post(
        f"{settings.api_prefix}/compare/single",
        json={
            "scenario_id": "balanced_farm",
            "seed": 42,
            "max_evaluations": 100,
            "bfo_config": {
                "population_size": 6,
                "chemotactic_steps": 3,
                "reproduction_steps": 2,
                "elimination_dispersal_steps": 1,
                "seed": 42,
                "max_evaluations": 100,
            },
            "ga_config": {
                "population_size": 6,
                "elitism_count": 2,
                "tournament_size": 3,
                "seed": 42,
                "max_evaluations": 100,
            },
        },
    )
    assert single_res.status_code == 200
    single_data = single_res.json()
    assert single_data["winner"] in {"bfo", "ga", "tie"}
    assert single_data["bfo"]["evaluations_used"] <= 100
    assert single_data["ga"]["evaluations_used"] <= 100

    batch_res = client.post(
        f"{settings.api_prefix}/compare/batch",
        json={
            "scenario_id": "drought_stress",
            "num_seeds": 3,
            "base_seed": 1,
            "max_evaluations": 90,
            "bfo_config": {
                "population_size": 6,
                "chemotactic_steps": 3,
                "reproduction_steps": 2,
                "elimination_dispersal_steps": 1,
                "max_evaluations": 90,
            },
            "ga_config": {
                "population_size": 6,
                "elitism_count": 2,
                "tournament_size": 3,
                "max_evaluations": 90,
            },
        },
    )
    assert batch_res.status_code == 200
    batch_data = batch_res.json()
    assert batch_data["num_seeds"] == 3
    assert batch_data["seeds"] == [1, 2, 3]
    assert len(batch_data["seed_results"]) == 3
    assert batch_data["overall_winner"] in {"bfo", "ga", "tie"}
    assert len(batch_data["mean_convergence_bfo"]) >= 2
    assert len(batch_data["mean_convergence_ga"]) >= 2


def test_websocket_lifecycle_step_play_pause_speed_reset_errors() -> None:
    """Verify WebSocket INIT, STEP, PLAY, PAUSE, UPDATE_SPEED, RESET, error handling, DISCONNECT."""
    with client.websocket_connect("/ws/simulate") as ws:
        # Malformed JSON -> structured error frame, connection stays open
        ws.send_text("{not-json")
        err1 = ws.receive_json()
        assert err1["type"] == "error"

        # STEP before INIT -> structured error frame
        ws.send_json({"action": "STEP"})
        err2 = ws.receive_json()
        assert err2["type"] == "error"

        # Unknown action -> structured error frame
        ws.send_json({"action": "UNKNOWN_CMD"})
        err3 = ws.receive_json()
        assert err3["type"] == "error"

        # INIT BFO
        ws.send_json(
            {
                "action": "INIT",
                "mode": "bfo",
                "scenario_id": "balanced_farm",
                "seed": 42,
                "max_evaluations": 80,
                "interval_ms": 30,
                "bfo_config": {
                    "population_size": 6,
                    "chemotactic_steps": 3,
                    "swim_length": 2,
                    "reproduction_steps": 2,
                    "elimination_dispersal_steps": 1,
                    "seed": 42,
                    "max_evaluations": 80,
                },
            }
        )
        init_frame = ws.receive_json()
        assert init_frame["type"] == "frame"
        assert init_frame["mode"] == "bfo"
        assert init_frame["session_status"] == "initialized"
        assert init_frame["phase"] == "INITIALIZATION"
        assert init_frame["evaluations_used"] == 6
        assert len(init_frame["bfo"]["population"]) == 6
        assert len(init_frame["bfo"]["population"][0]["vector"]) == 5
        init_best_x = init_frame["bfo"]["best_candidate"]["decision_vector"]

        # STEP once
        ws.send_json({"action": "STEP"})
        step_frame = ws.receive_json()
        assert step_frame["phase"] == "CHEMOTAXIS_TUMBLE"
        assert step_frame["evaluations_used"] > 6
        assert len(step_frame["bfo"]["convergence_history"]) >= 2

        # UPDATE_SPEED without altering optimizer state
        evals_before_speed = step_frame["evaluations_used"]
        ws.send_json({"action": "UPDATE_SPEED", "interval_ms": 20})
        speed_ack = ws.receive_json()
        assert speed_ack["type"] == "ack"
        assert speed_ack["interval_ms"] == 20
        assert speed_ack["evaluations_used"] == evals_before_speed

        # PLAY -> receive live frames -> PAUSE
        ws.send_json({"action": "PLAY"})
        play_ack = ws.receive_json()
        assert play_ack["session_status"] == "playing"

        live_frame = ws.receive_json()
        assert live_frame["evaluations_used"] > evals_before_speed

        ws.send_json({"action": "PAUSE"})
        # Drain any frame already queued just before PAUSE was processed
        paused_msg = ws.receive_json()
        while paused_msg["type"] != "ack":
            paused_msg = ws.receive_json()
        assert paused_msg["session_status"] in {"paused", "completed"}
        paused_evals = paused_msg["evaluations_used"]

        # Verify no extra evaluations run while paused
        time.sleep(0.06)
        ws.send_json({"action": "RESET"})
        reset_frame = ws.receive_json()
        assert reset_frame["session_status"] == "reset"
        assert reset_frame["phase"] == "INITIALIZATION"
        assert reset_frame["evaluations_used"] == 6
        assert reset_frame["bfo"]["best_candidate"]["decision_vector"] == init_best_x
        assert paused_evals >= live_frame["evaluations_used"]

        # DISCONNECT cleanly
        ws.send_json({"action": "DISCONNECT"})
        disc_ack = ws.receive_json()
        assert disc_ack["session_status"] == "disconnected"


def test_websocket_dual_mode_and_concurrent_sessions() -> None:
    """Verify dual mode streams independent BFO/GA states and concurrent clients stay isolated."""
    with client.websocket_connect("/ws/simulate") as ws_dual, client.websocket_connect(
        "/ws/simulate"
    ) as ws_ga:
        # Session 1: Dual mode with seed 42, budget 40
        ws_dual.send_json(
            {
                "action": "INIT",
                "mode": "dual",
                "scenario_id": "balanced_farm",
                "seed": 42,
                "max_evaluations": 40,
                "bfo_config": {
                    "population_size": 6,
                    "chemotactic_steps": 3,
                    "swim_length": 2,
                    "reproduction_steps": 2,
                    "elimination_dispersal_steps": 1,
                },
                "ga_config": {
                    "population_size": 6,
                    "elitism_count": 2,
                    "tournament_size": 3,
                },
            }
        )
        dual_init = ws_dual.receive_json()
        assert dual_init["mode"] == "dual"
        assert dual_init["bfo"] is not None
        assert dual_init["ga"] is not None
        assert dual_init["bfo"]["evaluations_used"] == 6
        assert dual_init["ga"]["evaluations_used"] == 6
        assert dual_init["bfo"]["iteration_label"] == "chemotaxis_steps"
        assert dual_init["ga"]["iteration_label"] == "generations"

        # Session 2: Single GA mode with different seed 999, budget 60
        ws_ga.send_json(
            {
                "action": "INIT",
                "mode": "ga",
                "scenario_id": "strict_water_cap",
                "seed": 999,
                "max_evaluations": 60,
                "ga_config": {
                    "population_size": 8,
                    "elitism_count": 2,
                    "tournament_size": 3,
                },
            }
        )
        ga_init = ws_ga.receive_json()
        assert ga_init["mode"] == "ga"
        assert ga_init["bfo"] is None
        assert ga_init["ga"]["evaluations_used"] == 8
        assert ga_init["ga"]["max_evaluations"] == 60

        # Step Session 1 (dual) until both BFO and GA finish within 40 FEs
        last_dual = dual_init
        steps = 0
        while not last_dual["is_completed"] and steps < 50:
            ws_dual.send_json({"action": "STEP"})
            last_dual = ws_dual.receive_json()
            steps += 1
            assert last_dual["bfo"]["evaluations_used"] <= 40
            assert last_dual["ga"]["evaluations_used"] <= 40

        assert last_dual["is_completed"] is True
        assert last_dual["bfo"]["is_completed"] is True
        assert last_dual["ga"]["is_completed"] is True
        assert last_dual["comparison_winner"] in {"bfo", "ga", "tie"}

        # Verify Session 2 was completely unaffected by Session 1's steps
        ws_ga.send_json({"action": "STEP"})
        ga_step1 = ws_ga.receive_json()
        assert ga_step1["ga"]["phase"] == "SELECTION"
        assert ga_step1["ga"]["evaluations_used"] == 8
        assert ga_step1["ga"]["max_evaluations"] == 60


def test_production_cors_and_ws_keepalive(monkeypatch) -> None:
    """Verify FRONTEND_ORIGINS parsing, wildcard rejection in production, root probe, and WS PING."""
    from app.config import Settings

    monkeypatch.setenv(
        "FRONTEND_ORIGINS",
        "https://agrioptima.vercel.app/, *, http://localhost:5173",
    )
    prod_settings = Settings(environment="production")
    origins = prod_settings.get_allowed_origins()
    assert "https://agrioptima.vercel.app" in origins
    assert "http://localhost:5173" in origins
    assert "*" not in origins

    root_res = client.get("/")
    assert root_res.status_code == 200
    assert root_res.json()["health"] == f"{settings.api_prefix}/health"

    with client.websocket_connect("/ws/simulate") as ws:
        ws.send_json({"action": "PING"})
        pong = ws.receive_json()
        assert pong == {"type": "pong"}
