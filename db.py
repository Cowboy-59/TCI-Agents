import os
import pyodbc
from contextlib import contextmanager
from dotenv import load_dotenv

load_dotenv()

SERVER = os.getenv("DB_SERVER")
PORT = os.getenv("DB_PORT", "1433")
USER = os.getenv("DB_USER")
PASSWORD = os.getenv("DB_PASSWORD")

DATABASES = {
    "tfw": os.getenv("DB_TFW"),
    "tmw": os.getenv("DB_TMW"),
}


def get_conn_str(db_key: str) -> str:
    db_name = DATABASES.get(db_key)
    if not db_name:
        raise ValueError(f"Unknown database key: '{db_key}'. Available: {list(DATABASES.keys())}")
    return (
        f"DRIVER={{ODBC Driver 18 for SQL Server}};"
        f"SERVER={SERVER},{PORT};"
        f"DATABASE={db_name};"
        f"UID={USER};"
        f"PWD={PASSWORD};"
        f"TrustServerCertificate=yes;"
    )


@contextmanager
def get_connection(db_key: str):
    conn = pyodbc.connect(get_conn_str(db_key))
    try:
        yield conn
    finally:
        conn.close()


def list_tables(db_key: str) -> list[dict]:
    with get_connection(db_key) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT TABLE_SCHEMA, TABLE_NAME, TABLE_TYPE
            FROM INFORMATION_SCHEMA.TABLES
            ORDER BY TABLE_SCHEMA, TABLE_NAME
        """)
        return [
            {"schema": r[0], "table": r[1], "type": r[2]}
            for r in cursor.fetchall()
        ]


def describe_table(db_key: str, schema: str, table: str) -> list[dict]:
    with get_connection(db_key) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE, COLUMN_DEFAULT, CHARACTER_MAXIMUM_LENGTH
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ?
            ORDER BY ORDINAL_POSITION
        """, schema, table)
        return [
            {
                "column": r[0],
                "type": r[1],
                "nullable": r[2],
                "default": r[3],
                "max_length": r[4],
            }
            for r in cursor.fetchall()
        ]


def run_query(db_key: str, sql: str, params: list = None) -> dict:
    with get_connection(db_key) as conn:
        cursor = conn.cursor()
        cursor.execute(sql, params or [])
        if cursor.description:
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
            return {
                "columns": columns,
                "rows": [list(r) for r in rows],
                "count": len(rows),
            }
        else:
            conn.commit()
            return {"affected_rows": cursor.rowcount}
