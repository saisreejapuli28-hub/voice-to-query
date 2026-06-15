import os
from collections import defaultdict

import psycopg2
from dotenv import load_dotenv
from psycopg2.extras import RealDictCursor

# Load variables from .env (including DATABASE_URL) into the environment.
load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")


def get_connection():
    """Open a new PostgreSQL connection using DATABASE_URL from the environment."""
    if not DATABASE_URL:
        raise ValueError("DATABASE_URL is not set in the environment or .env file")
    return psycopg2.connect(DATABASE_URL)


def fetch_schema_context() -> str:
    """
    Query the public schema for every table and its columns.

    Returns a readable text block that can be injected into the Groq AI prompt
    so the model knows which tables and columns exist in the database.
    """
    query = """
        SELECT table_name, column_name, data_type
        FROM information_schema.columns
        WHERE table_schema = 'public'
        ORDER BY table_name, ordinal_position;
    """

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query)
            rows = cur.fetchall()

    # Group columns by table name.
    tables: dict[str, list[str]] = defaultdict(list)
    for table_name, column_name, data_type in rows:
        tables[table_name].append(f"{column_name} ({data_type})")

    if not tables:
        return "No tables found in the public schema."

    # Build one line per table, e.g. "Table: employees, Columns: id (integer), ..."
    lines = []
    for table_name in sorted(tables):
        columns = ", ".join(tables[table_name])
        lines.append(f"Table: {table_name}, Columns: {columns}")

    return "\n".join(lines)


def execute_query(sql: str) -> list[dict]:
    """
    Run a SQL query against the database.

    Returns each result row as a dictionary (column name -> value).
    Returns an empty list when the query produces no rows.
    """
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql)

            # Statements like INSERT/UPDATE have no result set.
            if cur.description is None:
                conn.commit()
                return []

            rows = cur.fetchall()
            return [dict(row) for row in rows]


if __name__ == "__main__":
    print("Database schema:")
    print(fetch_schema_context())
