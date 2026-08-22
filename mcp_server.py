import json
import os
import re
from mcp.server.fastmcp import FastMCP
import db

MCP_HOST = os.getenv("MCP_HOST", "127.0.0.1")
MCP_PORT = int(os.getenv("MCP_PORT", "8765"))

mcp = FastMCP("MSSQL Server", host=MCP_HOST, port=MCP_PORT)

FORBIDDEN_SQL_KEYWORDS = (
    "INSERT", "UPDATE", "DELETE", "MERGE", "CREATE", "DROP", "TRUNCATE",
    "ALTER", "GRANT", "REVOKE", "DENY", "EXEC", "EXECUTE",
)
FORBIDDEN_SQL_PATTERN = re.compile(
    r"\b(" + "|".join(FORBIDDEN_SQL_KEYWORDS) + r")\b", re.IGNORECASE
)


def contains_forbidden_keyword(sql: str) -> bool:
    return bool(FORBIDDEN_SQL_PATTERN.search(sql))



@mcp.tool()
def list_databases() -> str:
    """List available database keys and their actual database names."""
    return json.dumps(db.DATABASES)


@mcp.tool()
def list_tables(db_key: str) -> str:
    """
    List all tables in a database.

    Args:
        db_key: 'tfw' for TFW_TEST2, 'tmw' for TMW_Test
    """
    try:
        tables = db.list_tables(db_key)
        return json.dumps(tables)
    except Exception as e:
        return json.dumps({"error": str(e)})


@mcp.tool()
def describe_table(db_key: str, schema: str, table: str) -> str:
    """
    Get column definitions for a table.

    Args:
        db_key: 'tfw' or 'tmw'
        schema: Schema name (usually 'dbo')
        table: Table name
    """
    try:
        columns = db.describe_table(db_key, schema, table)
        return json.dumps(columns)
    except Exception as e:
        return json.dumps({"error": str(e)})


@mcp.tool()
def query_database(db_key: str, sql: str) -> str:
    """
    Execute a SELECT query. Returns columns and rows as JSON.
    Results are capped at 200 rows to protect context size.

    Args:
        db_key: 'tfw' or 'tmw'
        sql: A SELECT statement
    """
    if not sql.strip().upper().startswith("SELECT"):
        return json.dumps({"error": "Only SELECT queries are allowed. Use execute_sql for writes."})
    if contains_forbidden_keyword(sql):
        return json.dumps({
            "error": "Query contains a disallowed keyword (INSERT/UPDATE/DELETE/MERGE/CREATE/DROP/TRUNCATE/ALTER/GRANT/REVOKE/DENY/EXEC/EXECUTE)."
        })
    try:
        result = db.run_query(db_key, sql)
        if "rows" in result and len(result["rows"]) > 200:
            result["rows"] = result["rows"][:200]
            result["truncated"] = True
            result["note"] = "Results capped at 200 rows. Add a TOP clause to get fewer rows."
        return json.dumps(result, default=str)
    except Exception as e:
        return json.dumps({"error": str(e)})


@mcp.tool()
def execute_sql(db_key: str, sql: str) -> str:
    """
    Execute a non-SELECT SQL statement.
    INSERT, UPDATE, DELETE, MERGE, CREATE, DROP, TRUNCATE, ALTER, GRANT,
    REVOKE, DENY, EXEC, and EXECUTE are disabled for tfw/tmw.

    Args:
        db_key: 'tfw' or 'tmw'
        sql: SQL statement to execute
    """
    if contains_forbidden_keyword(sql):
        return json.dumps({
            "error": "INSERT, UPDATE, DELETE, MERGE, CREATE, DROP, TRUNCATE, ALTER, GRANT, REVOKE, DENY, EXEC, and EXECUTE are disabled against tfw/tmw."
        })
    try:
        result = db.run_query(db_key, sql)
        return json.dumps(result, default=str)
    except Exception as e:
        return json.dumps({"error": str(e)})


if __name__ == "__main__":
    mcp.run(transport="streamable-http")