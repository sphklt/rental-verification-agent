import json
from state.store import (
    get_application,
    update_application,
    add_submitted_doc,
    set_verified,
    all_verified,
)
from validators.identity import validate_identity
from validators.income import validate_income
from validators.employment import validate_employment


def execute_tool(name: str, inputs: dict, application_id: str) -> tuple[str, bool]:
    dispatch = {
        "get_application_status": _get_application_status,
        "submit_document":        _submit_document,
        "check_income_sufficiency": _check_income_sufficiency,
        "escalate_to_human":      _escalate_to_human,
        "complete_application":   _complete_application,
    }
    handler = dispatch.get(name)
    if not handler:
        return json.dumps({"error": f"Unknown tool: {name}"}), False
    return handler(inputs, application_id)


def _get_application_status(_: dict, application_id: str) -> tuple[str, bool]:
    app = get_application(application_id)
    if not app:
        return json.dumps({"error": "Application not found."}), False

    verified = app["verified"]
    missing = [k for k, v in verified.items() if not v]

    return json.dumps({
        "applicant_name": app["applicant_name"],
        "unit_id": app["unit_id"],
        "monthly_rent": app["monthly_rent"],
        "status": app["status"],
        "verified": verified,
        "missing": missing,
    }), False


def _submit_document(inputs: dict, application_id: str) -> tuple[str, bool]:
    app = get_application(application_id)
    if not app:
        return json.dumps({"error": "Application not found."}), False

    doc_type = inputs.get("doc_type")

    if doc_type == "identity":
        ok, reason = validate_identity(inputs, app["applicant_name"])
    elif doc_type == "income":
        ok, reason = validate_income(inputs)
        if ok and inputs.get("is_self_employed"):
            return json.dumps({
                "accepted": False,
                "escalate": True,
                "reason": "Self-employed applicants require human review.",
            }), False
    elif doc_type == "employment":
        ok, reason = validate_employment(inputs)
    else:
        return json.dumps({"error": f"Unknown doc_type: {doc_type}"}), False

    if not ok:
        return json.dumps({"accepted": False, "reason": reason}), False

    add_submitted_doc(application_id, {**inputs, "application_id": application_id})
    set_verified(application_id, doc_type)

    return json.dumps({"accepted": True, "doc_type": doc_type}), False


def _check_income_sufficiency(_: dict, application_id: str) -> tuple[str, bool]:
    app = get_application(application_id)
    if not app:
        return json.dumps({"error": "Application not found."}), False

    total = sum(
        doc.get("monthly_income", 0)
        for doc in app["submitted_docs"]
        if doc.get("doc_type") == "income"
    )
    threshold = app["monthly_rent"] * 3
    sufficient = total >= threshold

    return json.dumps({
        "total_monthly_income": total,
        "required": threshold,
        "sufficient": sufficient,
        "shortfall": round(max(0.0, threshold - total), 2),
    }), False


def _escalate_to_human(inputs: dict, application_id: str) -> tuple[str, bool]:
    reason = inputs.get("reason", "Unspecified")
    update_application(application_id, status="escalated")
    return json.dumps({"escalated": True, "reason": reason}), True


def _complete_application(_: dict, application_id: str) -> tuple[str, bool]:
    if not all_verified(application_id):
        return json.dumps({
            "completed": False,
            "reason": "Not all items are verified yet.",
        }), False

    update_application(application_id, status="complete")
    return json.dumps({"completed": True}), True
