from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from typing import Optional
import db

app = FastAPI(
    title="MSSQL API",
    description="Read-only REST API for TFW_TEST2 (key: tfw) and TMW_Test (key: tmw) databases. No writes permitted.",
    version="1.0.0",
)

VALID_KEYS = list(db.DATABASES.keys())


def validate_db(db_key: str):
    if db_key not in VALID_KEYS:
        raise HTTPException(
            status_code=404,
            detail=f"Database key '{db_key}' not found. Valid keys: {VALID_KEYS}",
        )


# ── Health ────────────────────────────────────────────────────────────────────

@app.get("/", tags=["Health"])
def root():
    return {"status": "ok", "databases": db.DATABASES}


# ── Tables ────────────────────────────────────────────────────────────────────

@app.get("/{db_key}/tables", tags=["Schema"])
def get_tables(db_key: str):
    """List all tables in a database."""
    validate_db(db_key)
    return db.list_tables(db_key)


@app.get("/{db_key}/tables/{schema}/{table}/columns", tags=["Schema"])
def get_columns(db_key: str, schema: str, table: str):
    """Describe the columns of a table."""
    validate_db(db_key)
    return db.describe_table(db_key, schema, table)


# ── Data ──────────────────────────────────────────────────────────────────────

@app.get("/{db_key}/tables/{schema}/{table}", tags=["Data"])
def get_table_data(
    db_key: str,
    schema: str,
    table: str,
    limit: int = Query(100, ge=1, le=10000),
    offset: int = Query(0, ge=0),
):
    """Paginated read of a table. Use ?limit=N&offset=N for paging."""
    validate_db(db_key)
    sql = (
        f"SELECT * FROM [{schema}].[{table}] "
        f"ORDER BY (SELECT NULL) OFFSET ? ROWS FETCH NEXT ? ROWS ONLY"
    )
    return db.run_query(db_key, sql, [offset, limit])


# ── Custom Query ──────────────────────────────────────────────────────────────

class QueryRequest(BaseModel):
    sql: str
    params: Optional[list] = []


@app.post("/{db_key}/query", tags=["Query"])
def custom_query(db_key: str, req: QueryRequest):
    """Execute a SELECT query against a database. Write statements are rejected."""
    validate_db(db_key)
    first_word = req.sql.strip().split()[0].upper() if req.sql.strip() else ""
    if first_word != "SELECT":
        raise HTTPException(
            status_code=403,
            detail="Only SELECT statements are allowed. This API is read-only.",
        )
    return db.run_query(db_key, req.sql, req.params)
