from datetime import date
from dateutil.parser import parse, ParserError

VALID_SUBTYPES = {"pay_stub", "offer_letter", "employer_letter"}

MAX_PAY_STUB_AGE_DAYS = 45


def validate_employment(inputs: dict) -> tuple[bool, str]:
    doc_subtype = inputs.get("doc_subtype", "")
    if doc_subtype not in VALID_SUBTYPES:
        return False, (
            f"Invalid employment document type '{doc_subtype}'. "
            "Accepted: pay_stub, offer_letter, employer_letter."
        )

    employer = inputs.get("employer", "").strip()
    if not employer:
        return False, "Employer name is required."

    if doc_subtype == "pay_stub":
        doc_date_str = inputs.get("doc_date", "")
        if not doc_date_str:
            return False, "Document date is required for a pay stub."

        try:
            doc_date = parse(doc_date_str).date()
        except ParserError:
            return False, f"Could not parse document date '{doc_date_str}'. Use YYYY-MM-DD format."

        age_days = (date.today() - doc_date).days
        if age_days > MAX_PAY_STUB_AGE_DAYS:
            return False, (
                f"Pay stub is {age_days} days old. "
                f"Must be no more than {MAX_PAY_STUB_AGE_DAYS} days old. "
                "Please provide a more recent pay stub."
            )

    if doc_subtype == "offer_letter":
        start_date_str = inputs.get("employment_start_date", "")
        if not start_date_str:
            return False, "Employment start date is required on the offer letter."

        try:
            start_date = parse(start_date_str).date()
        except ParserError:
            return False, (
                f"Could not parse employment start date '{start_date_str}'. Use YYYY-MM-DD format."
            )

        if start_date > date.today():
            return False, (
                f"Offer letter shows a future start date ({start_date}). "
                "Employment must already be active."
            )

    return True, ""
