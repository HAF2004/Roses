from db import engine
from models import Base, AdminUser

def test_connection():
    try:
        # Try to connect and create tables
        Base.metadata.create_all(bind=engine)
        print("Successfully connected to database and created/verified tables!")
        return True
    except Exception as e:
        print(f"Error connecting to database: {e}")
        return False

if __name__ == "__main__":
    test_connection()