TOOL_DEFINITIONS = [
    {
        "name": "get_application_status",
        "description": (
            "Returns the current state of the application: applicant name, monthly rent, "
            "which documents have been verified, and what is still missing. "
            "Always call this first before asking the applicant for anything."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "application_id": {
                    "type": "string",
                    "description": "The application identifier.",
                }
            },
            "required": ["application_id"],
        },
    },
    {
        "name": "submit_document",
        "description": (
            "Submit a document provided by the applicant for validation and storage. "
            "Use doc_type='identity' for government-issued ID, 'income' for income proof, "
            "'employment' for employment proof. A pay stub can be submitted for both "
            "income and employment by calling this tool twice with different doc_types. "
            "Returns whether the document was accepted and why if not."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "application_id": {
                    "type": "string",
                },
                "doc_type": {
                    "type": "string",
                    "enum": ["identity", "income", "employment"],
                },
                "doc_subtype": {
                    "type": "string",
                    "description": (
                        "For identity: 'passport', 'drivers_license', 'state_id'. "
                        "For income: 'pay_stub', 'offer_letter', 'bank_statement', 'tax_return'. "
                        "For employment: 'pay_stub', 'offer_letter', 'employer_letter'."
                    ),
                },
                "full_name": {
                    "type": "string",
                    "description": "Full name as it appears on the document. Required for identity.",
                },
                "expiry_date": {
                    "type": "string",
                    "description": "Expiry date in YYYY-MM-DD format. Required for identity.",
                },
                "monthly_income": {
                    "type": "number",
                    "description": "Monthly income amount in USD. Required for income documents.",
                },
                "employer": {
                    "type": "string",
                    "description": "Employer name. Required for pay stubs and employer letters.",
                },
                "doc_date": {
                    "type": "string",
                    "description": (
                        "Most recent date on the document in YYYY-MM-DD format. "
                        "Required for pay stubs and bank statements."
                    ),
                },
                "is_self_employed": {
                    "type": "boolean",
                    "description": "Set to true if the applicant is self-employed. Triggers escalation.",
                },
            },
            "required": ["application_id", "doc_type", "doc_subtype"],
        },
    },
    {
        "name": "check_income_sufficiency",
        "description": (
            "Checks whether the applicant's total verified income meets the 3x rent threshold. "
            "Call this after any income document is accepted. Returns total income, "
            "required amount, and whether the threshold is met."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "application_id": {
                    "type": "string",
                }
            },
            "required": ["application_id"],
        },
    },
    {
        "name": "escalate_to_human",
        "description": (
            "Hand the application off to a human reviewer. Use when: applicant is self-employed, "
            "has no employment but claims asset-based income, a document appears inconsistent, "
            "the same document fails validation twice, or the applicant requests a human. "
            "This ends the session."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "application_id": {
                    "type": "string",
                },
                "reason": {
                    "type": "string",
                    "description": "Clear reason for escalation. This is logged for the human reviewer.",
                },
            },
            "required": ["application_id", "reason"],
        },
    },
    {
        "name": "complete_application",
        "description": (
            "Mark the application as complete. Only call this when identity, income, "
            "and employment are all verified. This ends the session."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "application_id": {
                    "type": "string",
                }
            },
            "required": ["application_id"],
        },
    },
]
