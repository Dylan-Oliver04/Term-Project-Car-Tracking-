import psycopg2
from config.dbconfig import DB_CONFIG

SQL = """
create table if not exists app_user (
    user_id bigserial primary key,
    first_name text not null,
    last_name text not null,
    email text not null unique,
    password_hash text not null,
    created_at timestamp not null default now()
);
"""

conn = psycopg2.connect(**DB_CONFIG)
with conn, conn.cursor() as cur:
    cur.execute(SQL)
conn.close()
print("app_user table is ready")