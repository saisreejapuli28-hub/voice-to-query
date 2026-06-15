from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import PlainTextResponse

from app.db import execute_query, fetch_schema_context
from app.sql_agent import generate_sql
from app.validator import validate_sql

app = FastAPI(title="Voice-to-Query", description="Text-based natural language to SQL API")


@app.get("/health")
def health():
    """Simple liveness check — confirms the API is running and reports the Groq model in use."""
    return {"status": "ok", "model": "llama-3.3-70b-versatile"}


@app.get("/schema", response_class=PlainTextResponse)
def schema():
    """Return the live database schema as plain text for debugging."""
    return fetch_schema_context()


@app.post("/query-text")
def query_text(question: str = Query(..., description="Natural-language question about the database")):
    """
    Convert a text question to SQL, validate it, run it, and return the results.

    Pipeline: generate_sql -> validate_sql -> execute_query
    """
    try:
        raw_sql = generate_sql(question)
        safe_sql = validate_sql(raw_sql)
        results = execute_query(safe_sql)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "question": question,
        "sql": safe_sql,
        "results": results,
        "row_count": len(results),
    }
