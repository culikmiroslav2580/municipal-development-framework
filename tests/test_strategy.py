"""The installed strategic workflow can validate synthetic municipal evidence on its own."""

import pytest

from municipal_framework.strategic_framework import validate
from municipal_framework.strategic_implementation import compile_actions


def test_strategy_and_action_plan_use_local_registries():
    strategy = {
        "diagnoses": {"DX-01": {"evidence": ["F-01"]}},
        "alternatives": {"ALT-01": {}},
        "objectives": {
            "OBJ-01": {
                "diagnosis": "DX-01",
                "outcome_indicator": "Completed return journeys",
                "delivery_indicator": "Timetable adjustment",
                "target_setting": "Measure current journey coverage first",
            }
        },
        "measures": {
            "M-01": {
                "objectives": ["OBJ-01"],
                "stop_condition": "No viable return journey",
                "counterevidence": ["F-02"],
                "priority": "enabling",
            }
        },
        "normative_choices": {"N-01": {"status": "proposed_for_discussion"}},
        "preferred_alternative": "ALT-01",
        "dependencies": {"EG-01": {"status": "unresolved"}},
        "critical_prerequisites": ["EG-01"],
    }
    registry = {"findings": [{"id": "F-01"}, {"id": "F-02"}], "hypotheses": []}
    validate(strategy, registry, {}, {"dependencies": {}})
    action = {
        "title": "Trial return journey",
        "objectives": ["OBJ-01"],
        "measures": ["M-01"],
        "evidence": ["F-01"],
        "accountable_role": "Municipal transport coordinator",
        "implementation_role": "Transport operator",
        "decision": "Approve timetable trial",
        "deliverable": "A verified scheduled return",
        "classification": "pilot",
        "outcome_test": "Resident completes the return journey",
        "start": "2027-Q1",
        "finish": "2027-Q2",
        "prerequisites": [],
        "gap_conditions": {"EG-01": "If engineering work becomes necessary"},
        "kpis": ["K-01"],
        "staff_days": None,
        "staff_basis": "Pending local estimate",
    }
    programme = {
        "actions": {"A-01": action},
        "gate_mapping": {"EG-01": "G05"},
        "approval": "proposed",
        "consolidated": {},
    }
    links = {
        "indicators": {"K-01"},
        "objectives": set(strategy["objectives"]),
        "measures": set(strategy["measures"]),
        "evidence": {row["id"] for row in registry["findings"]},
    }
    compiled = compile_actions(programme, {}, links)["A-01"]
    assert compiled["approval"] == "proposed"
    assert compiled["actual_capex_czk"] is None
    assert compiled["project_gate_rules"]["EG-01"]["gate"] == "G05"
    assert compiled["outcome_test"] == action["outcome_test"]

    strategy["dependencies"]["EG-01"]["status"] = "resolved"
    with pytest.raises(ValueError, match="critical implementation prerequisite"):
        validate(strategy, registry, {}, {"dependencies": {}})
