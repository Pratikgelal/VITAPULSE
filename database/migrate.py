"""
database/migrate.py — Safe, idempotent schema upgrade for EXISTING installs.

`schema.sql` uses `CREATE TABLE IF NOT EXISTS`, which is perfect for a brand
new database but does nothing for tables that already exist — so if you
already have a populated `vitapulse_db`, simply re-running schema.sql will
NOT add the new columns/tables below. This script bridges that gap safely:

  - Checks information_schema before every change (safe to run repeatedly)
  - Never drops or rewrites existing data
  - Adds: users.notify_enabled, meals.quantity, password_resets table,
    and foreign keys on tables that don't have them yet

Run once after pulling this update:
    python database/migrate.py
"""
from dotenv import load_dotenv
import os
import sys
import pymysql

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
load_dotenv()

DB_HOST = os.environ.get('DB_HOST', 'localhost')
DB_PORT = int(os.environ.get('DB_PORT', 3306))
DB_USER = os.environ.get('DB_USER', 'root')
DB_PASSWORD = os.environ.get('DB_PASSWORD', '')
DB_NAME = os.environ.get('DB_NAME', 'vitapulse_db')


def column_exists(cur, table, column):
    cur.execute(
        "SELECT COUNT(*) FROM information_schema.COLUMNS "
        "WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s AND COLUMN_NAME=%s",
        (DB_NAME, table, column))
    return cur.fetchone()[0] > 0


def table_exists(cur, table):
    cur.execute(
        "SELECT COUNT(*) FROM information_schema.TABLES "
        "WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s", (DB_NAME, table))
    return cur.fetchone()[0] > 0


def fk_exists(cur, table, constraint_name):
    cur.execute(
        "SELECT COUNT(*) FROM information_schema.TABLE_CONSTRAINTS "
        "WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s AND CONSTRAINT_NAME=%s "
        "AND CONSTRAINT_TYPE='FOREIGN KEY'",
        (DB_NAME, table, constraint_name))
    return cur.fetchone()[0] > 0


def run():
    print(f'Connecting to {DB_USER}@{DB_HOST}:{DB_PORT}/{DB_NAME} ...')
    conn = pymysql.connect(host=DB_HOST, port=DB_PORT, user=DB_USER,
                           password=DB_PASSWORD, database=DB_NAME,
                           charset='utf8mb4', autocommit=True)
    cur = conn.cursor()
    applied = []

    # 1) users.notify_enabled
    if not column_exists(cur, 'users', 'notify_enabled'):
        cur.execute("ALTER TABLE users ADD COLUMN notify_enabled TINYINT(1) NOT NULL DEFAULT 1 "
                    "COMMENT '0=user turned off in-app notifications' AFTER activity_level")
        applied.append('users.notify_enabled added')

    # 2) users.last_seen
    if not column_exists(cur, 'users', 'last_seen'):
        cur.execute(
            "ALTER TABLE users ADD COLUMN last_seen DATETIME DEFAULT NULL")
        applied.append('users.last_seen added')

    # 3) meals.quantity
    if not column_exists(cur, 'meals', 'quantity'):
        cur.execute("ALTER TABLE meals ADD COLUMN quantity FLOAT NOT NULL DEFAULT 1 "
                    "COMMENT 'servings/units — calories etc. are PER 1 unit' AFTER meal_type")
        applied.append(
            'meals.quantity added (existing rows default to 1, unchanged totals)')

    # 4) password_resets table
    if not table_exists(cur, 'password_resets'):
        cur.execute("""
            CREATE TABLE password_resets (
                id          INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
                user_id     INT UNSIGNED NOT NULL,
                otp_hash    VARCHAR(255) NOT NULL,
                expires_at  DATETIME     NOT NULL,
                verified    TINYINT(1)   NOT NULL DEFAULT 0,
                attempts    TINYINT      NOT NULL DEFAULT 0,
                created_at  DATETIME              DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_pwreset_user (user_id),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)
        applied.append('password_resets table created')

    # 5) admin_history table
    if not table_exists(cur, 'admin_history'):
        cur.execute("""
            CREATE TABLE admin_history (
                id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
                admin_id INT UNSIGNED NOT NULL,
                admin_name VARCHAR(150) NOT NULL,
                action VARCHAR(100) NOT NULL,
                details TEXT,
                target_user_id INT UNSIGNED DEFAULT NULL,
                target_user_name VARCHAR(150) DEFAULT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_admin_history_admin (admin_id),
                INDEX idx_admin_history_action (action),
                INDEX idx_admin_history_target_user (target_user_id)
            )
        """)
        applied.append('admin_history table created')

    # 6) Foreign keys on tables that may pre-date this update
    fk_targets = [
        ('calorie_logs',  'fk_cl_user',     'user_id',     'users',     'id'),
        ('meals',         'fk_meal_user',   'user_id',     'users',     'id'),
        ('custom_foods',  'fk_cf_user',     'user_id',     'users',     'id'),
        ('macro_targets', 'fk_macro_user',  'user_id',     'users',     'id'),
        ('bmi_records',   'fk_bmi_user',    'user_id',     'users',     'id'),
        ('sleep_logs',    'fk_sleep_user',  'user_id',     'users',     'id'),
        ('mood_logs',     'fk_mood_user',   'user_id',     'users',     'id'),
        ('weight_logs',   'fk_weight_user', 'user_id',     'users',     'id'),
        ('workouts',      'fk_workout_user', 'user_id',     'users',     'id'),
        ('notifications', 'fk_notif_user',  'user_id',     'users',     'id'),
        ('medicines',     'fk_med_user',    'user_id',     'users',     'id'),
        ('medicine_logs', 'fk_medlog_user', 'user_id',     'users',     'id'),
        ('medicine_logs', 'fk_medlog_med',  'medicine_id', 'medicines', 'id'),
        ('health_expenses', 'fk_exp_user',   'user_id',     'users',     'id'),
        ('password_resets', 'fk_pwreset_user', 'user_id',    'users',     'id'),
    ]
    for table, fk_name, col, ref_table, ref_col in fk_targets:
        if not table_exists(cur, table):
            continue
        if fk_exists(cur, table, fk_name):
            continue
        try:
            cur.execute(
                f"ALTER TABLE {table} ADD CONSTRAINT {fk_name} "
                f"FOREIGN KEY ({col}) REFERENCES {ref_table}({ref_col}) ON DELETE CASCADE")
            applied.append(f'{table}.{col} → {ref_table}.{ref_col} FK added')
        except pymysql.err.IntegrityError as e:
            # Orphaned rows exist (e.g. user_id pointing at a deleted user) — report, don't crash
            print(
                f'  ⚠ Skipped FK on {table}.{col}: {e} — clean up orphaned rows then re-run.')

    cur.close()
    conn.close()

    if applied:
        print('\nApplied:')
        for a in applied:
            print(f'  ✓ {a}')
    else:
        print('\nDatabase is already up to date — nothing to do.')


if __name__ == '__main__':
    run()
