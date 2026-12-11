import getpass
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash
from db import get_db_connection

load_dotenv()

def create():
    print("Create DreamHomes administrator")
    name = input("Full name: ").strip()
    email = input("Email: ").strip().lower()
    password = getpass.getpass("Password (minimum 8 characters): ")
    if not name or not email or len(password) < 8:
        print("Name/email are required and password must be at least 8 characters.")
        return
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO users (full_name,email,password_hash,role) VALUES (%s,%s,%s,'admin')",
            (name, email, generate_password_hash(password))
        )
        conn.commit()
        print("Administrator created successfully.")
    except Exception as exc:
        conn.rollback()
        print(f"Could not create administrator: {exc}")
    finally:
        cur.close()
        conn.close()

if __name__ == "__main__":
    create()
