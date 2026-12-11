"""Database helper for the Sales Portal (same .env settings as the auth module)."""
import os
from contextlib import contextmanager

import mysql.connector


def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "localhost"),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", ""),
        database=os.getenv("MYSQL_DB", "dreamhomes"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
    )


@contextmanager
def db_cursor(commit=False):
    """Yields a dict cursor. Commits when commit=True, rolls back on any error."""
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    try:
        yield cursor
        if commit:
            connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()
        connection.close()
