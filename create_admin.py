from passlib.context import CryptContext
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import uuid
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
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__rounds=12)

def create_admin():
    db = SessionLocal()
    try:
        # Default admin credentials
        admin_username = os.getenv("ADMIN_USERNAME", "dlalhafizd@gmail.com")
        admin_password = os.getenv("ADMIN_PASSWORD", "#Roses2025")
        
        print(f"Using admin username: {admin_username}")
        # Ensure password is not too long for bcrypt
        admin_password = admin_password[:72] if len(admin_password) > 72 else admin_password
        
        # Check if admin already exists
        existing_admin = db.query(AdminUser).filter(AdminUser.username == admin_username).first()
        if existing_admin:
            print(f"Admin user {admin_username} already exists")
            return
        
        # Create new admin user
        hashed_password = pwd_context.hash(admin_password)
        new_admin = AdminUser(
            id=str(uuid.uuid4()),
            username=admin_username,
            password_hash=hashed_password,
            created_at=datetime.now().isoformat(),
            last_modified=datetime.now().isoformat()
        )
        
        db.add(new_admin)
        db.commit()
        print(f"Created admin user: {admin_username}")
        
    except Exception as e:
        print(f"Error creating admin user: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    create_admin()