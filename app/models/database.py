"""app/models/database.py — PostgreSQL DictCursor singleton wrapper"""

import psycopg2
import psycopg2.extras

from flask import current_app, g
from typing import Dict, List, Optional, Tuple


class Database:
    """Centralized PostgreSQL database access."""

    def _conn(self):
        if 'db_conn' not in g:
            g.db_conn = psycopg2.connect(
                current_app.config['DATABASE_URL']
            )

        return g.db_conn

    def execute(self, sql: str, params: Tuple = ()) -> int:
        """INSERT / UPDATE / DELETE — returns lastrowid where available."""

        conn = self._conn()
        cur = conn.cursor(
            cursor_factory=psycopg2.extras.RealDictCursor
        )

        try:
            cur.execute(sql, params)
            conn.commit()

            # PostgreSQL does not provide lastrowid like MySQL.
            # Return rowcount for compatibility.
            return cur.rowcount

        except Exception as e:
            conn.rollback()
            current_app.logger.error(f'DB.execute error: {e}')
            raise

        finally:
            cur.close()

    def fetch_one(
        self,
        sql: str,
        params: Tuple = ()
    ) -> Optional[Dict]:

        conn = self._conn()
        cur = conn.cursor(
            cursor_factory=psycopg2.extras.RealDictCursor
        )

        try:
            cur.execute(sql, params)
            return cur.fetchone()

        except Exception as e:
            # IMPORTANT:
            # PostgreSQL marks the transaction as failed after
            # an SQL error. Roll it back before another query.
            conn.rollback()

            current_app.logger.error(
                f'DB.fetch_one error: {e}'
            )

            raise

        finally:
            cur.close()

    def fetch_all(
        self,
        sql: str,
        params: Tuple = ()
    ) -> List[Dict]:

        conn = self._conn()
        cur = conn.cursor(
            cursor_factory=psycopg2.extras.RealDictCursor
        )

        try:
            cur.execute(sql, params)
            return cur.fetchall()

        except Exception as e:
            # IMPORTANT:
            # Reset the failed PostgreSQL transaction.
            conn.rollback()

            current_app.logger.error(
                f'DB.fetch_all error: {e}'
            )

            raise

        finally:
            cur.close()

    def transaction(
        self,
        queries: List[Tuple[str, Tuple]]
    ) -> bool:

        conn = self._conn()
        cur = conn.cursor(
            cursor_factory=psycopg2.extras.RealDictCursor
        )

        try:
            for sql, params in queries:
                cur.execute(sql, params)

            conn.commit()
            return True

        except Exception as e:
            conn.rollback()

            current_app.logger.error(
                f'DB.transaction rollback: {e}'
            )

            return False

        finally:
            cur.close()

    def close(self):
        conn = g.pop('db_conn', None)

        if conn:
            conn.close()


db = Database()


def close_db(error=None):
    """Teardown — called automatically after each request."""
    db.close()
