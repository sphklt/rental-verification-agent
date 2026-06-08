from datetime import date
from dateutil.parser import parse, ParserError

VALID_SUBTYPES = {"pay_stub", "offer_letter", "bank_statement", "tax_return"}

# max age in days before a document is considered stale
MAX_AGE = {
    "pay_stub": 45,
    "bank_statement": 90,
}


def validate_income(inputs: dict) -> tuple[bool, str]:
    doc_subtype = inputs.get("doc_subtype", "")
    if doc_subtype not in VALID_SUBTYPES:
        return False, (
            f"Invalid income document type '{doc_subtype}'. "
            "Accepted: pay_stub, offer_letter, bank_statement, tax_return."
        )

    monthly_income = inputs.get("monthly_income")
    if monthly_income is None:
        return False, "Monthly income amount is required."
    if not isinstance(monthly_income, (int, float)) or monthly_income <= 0:
        return False, "Monthly income must be a positive number."

    if doc_subtype in MAX_AGE:
        doc_date_str = inputs.get("doc_date", "")
        if not doc_date_str:
            return False, f"Document date is required for {doc_subtype}."

        try:
            doc_date = parse(doc_date_str).date()
        except ParserError:
            return False, f"Could not parse document date '{doc_date_str}'. Use YYYY-MM-DD format."

        age_days = (date.today() - doc_date).days
        max_days = MAX_AGE[doc_subtype]
        if age_days > max_days:
            return False, (
                f"The {doc_subtype} is {age_days} days old. "
                f"Documents must be no more than {max_days} days old. "
                "Please provide a more recent document."
            )

    if doc_subtype == "offer_letter":
        employer = inputs.get("employer", "").strip()
        if not employer:
            return False, "Employer name is required on the offer letter."

    return True, ""
