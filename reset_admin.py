from passlib.context import CryptContext
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from datetime import datetime
from models import AdminUser
import os
from dotenv import load_dotenv

load_dotenv()

# Database configuration
DATABASE_URL = os.getenv("DATABASE_URL") or "mysql+pymysql://root:@localhost:3306/roses_db"
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def reset_admin_password():
    db = SessionLocal()
    try:
        admin_username = os.getenv("ADMIN_USERNAME", "dlalhafizd@gmail.com")
        admin_password = os.getenv("ADMIN_PASSWORD", "#Roses2025")
        
        # Get admin user
        admin = db.query(AdminUser).filter(AdminUser.username == admin_username).first()
        if not admin:
            print(f"Admin user {admin_username} not found")
            return
        
        # Update password
        hashed_password = pwd_context.hash(admin_password)
        admin.password_hash = hashed_password
        admin.last_modified = datetime.now().isoformat()
        
        db.commit()
        print(f"Reset password for admin user: {admin_username}")
        
    except Exception as e:
        print(f"Error resetting admin password: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    reset_admin_password()