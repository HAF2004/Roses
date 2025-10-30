from passlib.context import CryptContext
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import uuid
from datetime import datetime
import logging
from models import AdminUser, Base
import os
from dotenv import load_dotenv

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

load_dotenv()

# Database configuration
DATABASE_URL = os.getenv("DATABASE_URL") or "mysql+pymysql://root:@localhost:3306/roses_db"
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Recreate tables
Base.metadata.drop_all(bind=engine)
Base.metadata.create_all(bind=engine)

# Password hashing with bcrypt
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def create_admin():
    db = SessionLocal()
    try:
        # Default admin credentials
        admin_username = os.getenv("ADMIN_USERNAME", "dlalhafizd@gmail.com")
        admin_password = os.getenv("ADMIN_PASSWORD", "#Roses2025")
        
        logger.info(f"Creating new admin user: {admin_username}")
        hashed_password = pwd_context.hash(admin_password)
        
        # Test password verification
        verify_result = pwd_context.verify(admin_password, hashed_password)
        logger.info(f"Password verification test: {'SUCCESS' if verify_result else 'FAILED'}")
        logger.info(f"Generated hash: {hashed_password}")
        
        new_admin = AdminUser(
            id=str(uuid.uuid4()),
            username=admin_username,
            password_hash=hashed_password
        )
        
        db.add(new_admin)
        db.commit()
        logger.info(f"Successfully created admin user: {admin_username}")
        
        # Verify from database
        admin = db.query(AdminUser).filter(AdminUser.username == admin_username).first()
        if admin:
            verify_result = pwd_context.verify(admin_password, admin.password_hash)
            logger.info(f"Database verification test: {'SUCCESS' if verify_result else 'FAILED'}")
            logger.info(f"Stored hash: {admin.password_hash}")
        
    except Exception as e:
        logger.error(f"Error creating admin user: {str(e)}")
        db.rollback()
        raise
    finally:
        db.close()

if __name__ == "__main__":
    create_admin()