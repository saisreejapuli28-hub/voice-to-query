from dotenv import load_dotenv
from langchain_core.output_parsers import StrOutputParser
from langchain_groq import ChatGroq

from app.db import fetch_schema_context
from prompts.sql_template import sql_prompt

# Load GROQ_API_KEY (and other secrets) from .env into the environment.
load_dotenv()

llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0)

chain = sql_prompt | llm | StrOutputParser()


def generate_sql(question: str) -> str:
    """Turn a natural-language question into raw SQL using Groq and the live DB schema."""
    schema = fetch_schema_context()
    return chain.invoke({"schema": schema, "question": question})


if __name__ == "__main__":
    result = generate_sql("Show me all employees")
    print(result)
