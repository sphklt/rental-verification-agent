from datetime import date
from dateutil.parser import parse, ParserError

VALID_SUBTYPES = {"passport", "drivers_license", "state_id"}


def validate_identity(inputs: dict, applicant_name: str) -> tuple[bool, str]:
    doc_subtype = inputs.get("doc_subtype", "")
    if doc_subtype not in VALID_SUBTYPES:
        return False, f"Invalid ID type '{doc_subtype}'. Accepted: passport, drivers_license, state_id."

    full_name = inputs.get("full_name", "").strip()
    if not full_name:
        return False, "Full name as it appears on the ID is required."

    if full_name.lower() != applicant_name.strip().lower():
        return False, (
            f"Name on ID ('{full_name}') does not match the name on the application "
            f"('{applicant_name}'). Please resubmit with a matching ID."
        )

    expiry_str = inputs.get("expiry_date", "")
    if not expiry_str:
        return False, "Expiry date is required."

    try:
        expiry = parse(expiry_str).date()
    except ParserError:
        return False, f"Could not parse expiry date '{expiry_str}'. Use YYYY-MM-DD format."

    if expiry < date.today():
        return False, f"The ID expired on {expiry}. Please provide a valid, non-expired ID."

    return True, ""
