from config.dbconfig import DB_CONFIG, POOL_CONFIG
from pydantic import BaseModel, Field
from psycopg2 import errors
from psycopg2.extras import DictCursor
from psycopg2.pool import SimpleConnectionPool


# Request bodies for the auth endpoints
class UserSignup(BaseModel):
    first_name: str = Field(max_length=50)
    last_name: str = Field(max_length=50)
    email: str = Field(max_length=254)
    password: str = Field(max_length=128)


class UserLogin(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=128)


class UserDAO:
    # One pool shared by every UserDAO (same approach as Location_PingDAO)
    _pool = None

    def __init__(self):
        if UserDAO._pool is None:
            UserDAO._pool = SimpleConnectionPool(
                POOL_CONFIG["minconn"], POOL_CONFIG["maxconn"], **DB_CONFIG)
        self.pool = UserDAO._pool

    # Used by POST /api/v1/auth/login
    # Returns the full row (including password_hash) or None
    def get_user_by_email(self, email):
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)
        try:
            query = """
                SELECT user_id, first_name, last_name, email, password_hash
                FROM app_user
                WHERE email = %s
            """
            cursor.execute(query, (email,))
            row = cursor.fetchone()
            return dict(row) if row else None
        finally:
            cursor.close()
            self.pool.putconn(conn)

    # Used by POST /api/v1/auth/signup
    # Returns the new user (without password_hash), or None if the email is taken
    def create_user(self, first_name, last_name, email, password_hash):
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)
        try:
            query = """
                INSERT INTO app_user (first_name, last_name, email, password_hash)
                VALUES (%s, %s, %s, %s)
                RETURNING user_id, first_name, last_name, email
            """
            cursor.execute(query, (first_name, last_name, email, password_hash))
            row = dict(cursor.fetchone())
            conn.commit()
            return row
        except errors.UniqueViolation:
            # email column is UNIQUE: someone already registered this email
            conn.rollback()
            return None
        except Exception:
            conn.rollback()
            raise
        finally:
            cursor.close()
            self.pool.putconn(conn)
