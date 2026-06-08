import mysql.connector
from mysql.connector import pooling
from contextlib import contextmanager
from config import Config

connection_pool = None

def init_db_pool():
    global connection_pool
    try:
        connection_pool = pooling.MySQLConnectionPool(**Config.DB_CONFIG)
        print("Database connection pool created successfully")
    except Exception as e:
        print(f"Failed to create connection pool: {e}")
        connection_pool = None

@contextmanager
def get_db_connection():
    conn = None
    try:
        if connection_pool:
            conn = connection_pool.get_connection()
        else:
            conn = mysql.connector.connect(**Config.DB_CONFIG)
        yield conn
        conn.commit()
    except Exception as e:
        if conn:
            conn.rollback()
        print(f"Database error: {e}")
        raise e
    finally:
        if conn:
            conn.close()