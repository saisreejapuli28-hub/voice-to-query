import re

# Keywords that modify or destroy data/schema — never allowed in this read-only app.
DANGEROUS_KEYWORDS = (
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "TRUNCATE",
    "ALTER",
    "CREATE",
)


def validate_sql(raw_output: str) -> str:
    """
    Clean and validate raw text from Groq AI before it is sent to PostgreSQL.

    Returns a safe SELECT-only SQL string, or raises ValueError if invalid.
    """
    if not raw_output or not raw_output.strip():
        raise ValueError("AI returned empty output")

    text = raw_output.strip()

    # WHY: The model may explicitly refuse or report that it cannot build a query.
    # Surfacing that message is clearer than a generic SQL validation error.
    for line in text.splitlines():
        stripped_line = line.strip()
        if stripped_line.upper().startswith("ERROR:"):
            message = stripped_line[6:].strip() or stripped_line
            raise ValueError(message)

    # WHY: Models often wrap SQL in markdown code fences; PostgreSQL cannot execute those.
    text = re.sub(r"```(?:sql)?\s*", "", text, flags=re.IGNORECASE)
    text = text.replace("```", "").replace("`", "")
    text = text.strip()

    # WHY: Models frequently add explanation before or after the query.
    # Extract only the SELECT statement so prose is not sent to the database.
    select_match = re.search(r"\bSELECT\b", text, re.IGNORECASE)
    if not select_match:
        raise ValueError("Query must start with SELECT. Only read-only queries are allowed.")

    text = text[select_match.start() :].strip()

    # Keep everything up to the first semicolon; drop any trailing explanation after it.
    if ";" in text:
        text = text[: text.index(";") + 1].strip()
    else:
        sql_lines = []
        for line in text.splitlines():
            line = line.strip()
            if not line:
                if sql_lines:
                    break
                continue
            # Stop when the model starts adding conversational text after the SQL.
            if sql_lines and re.match(
                r"^(Note|Here|The|This|Hope|Let me|I )", line, re.IGNORECASE
            ):
                break
            sql_lines.append(line)
        text = " ".join(sql_lines) if sql_lines else text

    text = text.strip()

    # WHY: This app is read-only; only SELECT queries may be executed against PostgreSQL.
    if not text.upper().startswith("SELECT"):
        raise ValueError("Query must start with SELECT. Only read-only queries are allowed.")

    # WHY: Block hidden destructive statements even if they appear after SELECT
    # (e.g. "SELECT 1; DROP TABLE employees;").
    upper_text = text.upper()
    for keyword in DANGEROUS_KEYWORDS:
        if re.search(rf"\b{keyword}\b", upper_text):
            raise ValueError(
                f"Blocked unsafe keyword '{keyword}'. Only SELECT queries are allowed."
            )

    # WHY: Keeps execution consistent even when the model omits the trailing semicolon.
    if not text.endswith(";"):
        text = text.rstrip() + ";"

    return text
