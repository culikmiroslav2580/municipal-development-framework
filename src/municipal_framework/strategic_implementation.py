"""Shared components extracted from strategic implementation."""

from municipal_framework.implementation_programme import quarter


def compile_actions(config, history, registry):
    actions = {}
    ordinary_gates = ["G01", "G02", "G03", "G04", "G08", "G09", "G10"]
    for ident, record in config["actions"].items():
        previous = history.get(ident, {})
        action = {
            "id": ident,
            "title": record.get("title", previous.get("title")),
            "objectives": record["objectives"],
            "measures": record.get("measures", previous.get("measures")),
            "evidence": record.get("evidence", previous.get("evidence")),
            "accountable_role": record.get("accountable_role", previous.get("accountable_role")),
            "implementation_role": record.get(
                "implementation_role", previous.get("implementation_role")
            ),
            "partners": record.get("partners", previous.get("partners")),
            "decision": record.get("decision", previous.get("decision")),
            "deliverable": record.get("deliverable", previous.get("deliverable")),
            "classification": record["classification"],
            "outcome_test": record["outcome_test"],
            "start": record["start"],
            "finish": record["finish"],
            "prerequisites": record["prerequisites"],
            "required_gates": ordinary_gates,
            "project_gate_rules": {
                key: {"gate": config["gate_mapping"][key], "applies_if": reason}
                for key, reason in record["gap_conditions"].items()
            },
            "kpis": record["kpis"],
            "staff_days": record["staff_days"],
            "staff_basis": record["staff_basis"],
            "staff_availability_confirmed": None,
            "actual_capex_czk": None,
            "approved_budget_czk": None,
            "delivery_authority": (
                "existing_authorizations_only"
                if record.get("existing_authorizations_only")
                else "new_approval_required"
            ),
            "approval": config["approval"],
            "historical_action": ident if ident in history else None,
            "inherits_historical_schedule_or_gate_flags": False,
        }
        actions[ident] = action

    if set(history) != (set(actions) & set(history)) | set(config["consolidated"]):
        raise ValueError("Historical actions must remain traceable")
    for targets in config["consolidated"].values():
        if not set(targets) <= actions.keys():
            raise ValueError("A consolidated action has an unknown destination")
    for ident, action in actions.items():
        if not all(
            action[key]
            for key in (
                "title",
                "measures",
                "evidence",
                "accountable_role",
                "implementation_role",
                "deliverable",
                "decision",
                "outcome_test",
            )
        ):
            raise ValueError(f"Incomplete action: {ident}")
        if (
            not set(action["prerequisites"]) <= actions.keys()
            or not set(action["kpis"]) <= registry["indicators"]
            or not set(action["objectives"]) <= registry["objectives"]
            or not set(action["measures"]) <= registry["measures"]
            or not set(action["evidence"]) <= registry["evidence"]
        ):
            raise ValueError(f"Untraceable action: {ident}")
        if quarter(action["start"]) > quarter(action["finish"]) or any(
            quarter(actions[key]["finish"]) >= quarter(action["start"])
            for key in action["prerequisites"]
        ):
            raise ValueError(f"Infeasible sequence: {ident}")
    return actions
