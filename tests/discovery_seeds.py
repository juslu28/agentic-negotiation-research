"""Fixed seeds for the discovery tests (test-only; production seeds are never committed)."""
TEST_SEEDS = {"arena_ai": list(range(100, 112)), "odev_ai": list(range(200, 212)),
              "stop_rule_rescore": list(range(300, 312)), "selection_S": 400, "tie_break_odev": 401,
              "control_seeds": [501, 502, 503, 504, 505], "tuning_b": 601, "tuning_c": 602}
