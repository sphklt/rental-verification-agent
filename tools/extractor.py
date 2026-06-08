import base64
import json
import re
import anthropic

EXTRACTION_PROMPTS = {
    "identity": """
Extract the following fields from this government-issued ID document.
Return a JSON object with exactly these keys (omit keys you cannot find):
- doc_subtype: one of "passport", "drivers_license", "state_id"
- full_name: full name as printed on the document
- expiry_date: expiry date in YYYY-MM-DD format
""",
    "income": """
Extract the following fields from this income document (pay stub, offer letter, bank statement, or tax return).
Return a JSON object with exactly these keys (omit keys you cannot find):
- doc_subtype: one of "pay_stub", "offer_letter", "bank_statement", "tax_return"
- monthly_income: monthly income as a number in USD (convert if shown annually: divide by 12)
- employer: employer or company name
- doc_date: most recent date on the document in YYYY-MM-DD format
- is_self_employed: true if this is a tax return or the person appears self-employed, otherwise false
""",
    "employment": """
Extract the following fields from this employment document (pay stub, offer letter, or employer letter).
Return a JSON object with exactly these keys (omit keys you cannot find):
- doc_subtype: one of "pay_stub", "offer_letter", "employer_letter"
- employer: employer or company name
- doc_date: most recent date on the document in YYYY-MM-DD format
- employment_start_date: employment start date in YYYY-MM-DD format (offer letters only)
""",
}

API_TIMEOUT = 30.0


async def extract_document_fields(
    doc_type: str,
    file_bytes: bytes,
    media_type: str,
    api_key: str,
) -> dict:
    prompt = EXTRACTION_PROMPTS.get(doc_type)
    if not prompt:
        raise ValueError(f"Unknown doc_type: {doc_type}")

    client = anthropic.AsyncAnthropic(api_key=api_key, timeout=API_TIMEOUT)
    encoded = base64.standard_b64encode(file_bytes).decode("utf-8")

    if media_type == "application/pdf":
        file_block = {
            "type": "document",
            "source": {"type": "base64", "media_type": "application/pdf", "data": encoded},
        }
    else:
        file_block = {
            "type": "image",
            "source": {"type": "base64", "media_type": media_type, "data": encoded},
        }

    response = await client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=512,
        messages=[
            {
                "role": "user",
                "content": [
                    file_block,
                    {"type": "text", "text": prompt.strip()},
                ],
            }
        ],
    )

    return _parse_json(response.content[0].text)


def _parse_json(text: str) -> dict:
    # extract the first JSON object found in the response — robust to markdown fences,
    # trailing commentary, or any other wrapper the model adds
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError(f"No JSON object found in model response: {text!r}")
    return json.loads(match.group())
