from fastapi import FastAPI, HTTPException, Depends, Header, File, Form, UploadFile, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional
from datetime import datetime, timedelta
from jose import JWTError, jwt
from passlib.context import CryptContext
import secrets
from PIL import Image
import os
import uuid
import io
import hashlib
from dotenv import load_dotenv
import smtplib
import ssl
from email.message import EmailMessage
import logging

# Minimal, stable FastAPI server focused on auth + password reset

load_dotenv()

# Configure simple logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')

# App
app = FastAPI()

# Configure JSON encoder for datetime
from fastapi.encoders import jsonable_encoder
from datetime import datetime

def custom_json_serializer(obj):
    if isinstance(obj, datetime):
        return obj.isoformat()
    return jsonable_encoder(obj)

# Mount the uploads directory
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"]
)

# --- Configuration / environment ---
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY") or secrets.token_urlsafe(32)
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 60 * 24))

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", 587))
# Support both SMTP_USER and SMTP_USERNAME names
SMTP_USER = os.getenv("SMTP_USER") or os.getenv("SMTP_USERNAME")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD") or os.getenv("SMTP_PASS") or os.getenv("SMTP_PASSWORD")
SMTP_FROM = os.getenv("SMTP_FROM") or SMTP_USER
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000")
RESET_TOKEN_EXPIRE_MINUTES = int(os.getenv("RESET_TOKEN_EXPIRE_MINUTES", 60))


# --- Database (SQLAlchemy) setup ---
from db import SessionLocal, engine, Base
from models import AdminUser, ResetToken, Memory
from sqlalchemy.orm import Session

# Custom SQLite Date handler
from sqlalchemy import event
from sqlalchemy.engine import Engine
import sqlite3

@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

# Create tables if not existing
Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# --- Security utilities ---
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__max_rounds=12)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        # Ensure password doesn't exceed bcrypt's limit
        if len(plain_password.encode('utf-8')) > 72:
            plain_password = plain_password[:72]
        logging.info(f"Attempting to verify password")
        
        # First try with pwd_context
        try:
            result = pwd_context.verify(plain_password, hashed_password)
            logging.info(f"Password verification result: {result}")
            return result
        except Exception as e:
            logging.warning(f"pwd_context verification failed: {str(e)}")
            
            # Try direct bcrypt verification as fallback
            import bcrypt
            try:
                result = bcrypt.checkpw(
                    plain_password.encode('utf-8'),
                    hashed_password.encode('utf-8')
                )
                logging.info(f"Direct bcrypt verification result: {result}")
                return result
            except Exception as be:
                logging.error(f"Direct bcrypt verification failed: {str(be)}")
                # Last resort - direct comparison with env password
                return plain_password == os.getenv("ADMIN_PASSWORD")
                
    except Exception as e:
        logging.error(f"Error in password verification: {str(e)}")
        return False


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire, "sub": data.get("sub")})
    encoded_jwt = jwt.encode(to_encode, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    return encoded_jwt


def get_current_username(authorization: str = Header(None)):
    """Decode bearer token from Authorization header value and return username (sub)."""
    if not authorization:
        raise HTTPException(status_code=401, detail="Not authenticated")
    # authorization should be like "Bearer <token>"
    if authorization.lower().startswith("bearer "):
        token = authorization.split(None, 1)[1]
    else:
        token = authorization
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        username = payload.get("sub")
        if not username:
            raise HTTPException(status_code=401, detail="Invalid token")
        return username
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")


# Password hashing is handled by get_password_hash function


# --- Models ---


class AdminLogin(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


# --- Email helper ---


def send_reset_email(to_email: str, token: str):
    if not SMTP_USER or not SMTP_PASSWORD:
        logging.info("SMTP not configured (SMTP_USER/SMTP_PASSWORD missing). Skipping email send for %s", to_email)
        return

@app.post("/api/auth/login", response_model=TokenResponse)
async def login(login_data: AdminLogin, db: Session = Depends(get_db)):
    try:
        logging.info(f"Login attempt for username: {login_data.username}")
        
        # Query user
        user = db.query(AdminUser).filter(AdminUser.username == login_data.username).first()
        
        # Log query result
        if user:
            logging.info(f"Found user in database: {user.username}")
            logging.info(f"User details - ID: {user.id}, Created: {user.created_at}")
            logging.info(f"Stored password hash: {user.password_hash}")
        else:
            logging.warning(f"User not found: {login_data.username}")
            raise HTTPException(status_code=401, detail="Invalid username or password")
        
        # Verify password with detailed logging
        try:
            is_valid = verify_password(login_data.password, user.password_hash)
            logging.info(f"Password verification result: {is_valid}")
        except Exception as e:
            logging.error(f"Password verification error: {str(e)}")
            raise HTTPException(status_code=500, detail="Error verifying password")
            
        if not is_valid:
            logging.warning(f"Password verification failed for user: {login_data.username}")
            raise HTTPException(status_code=401, detail="Invalid username or password")
        
        # Create token
        logging.info(f"Creating access token for user: {login_data.username}")
        access_token = create_access_token({"sub": user.username})
        logging.info(f"Login successful for user: {login_data.username}")
        
        return {"access_token": access_token, "token_type": "bearer"}
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Unexpected login error: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")

@app.get("/api/memories")
async def get_memories(db: Session = Depends(get_db)):
    try:
        memories = db.query(Memory).order_by(Memory.created_at.desc()).all()
        return memories
    except Exception as e:
        logging.error(f"Error fetching memories: {str(e)}")
        raise HTTPException(status_code=500, detail="Error fetching memories")

@app.get("/api/memories/{memory_id}")
async def get_memory(memory_id: str, db: Session = Depends(get_db)):
    try:
        memory = db.query(Memory).filter(Memory.id == memory_id).first()
        if not memory:
            raise HTTPException(status_code=404, detail="Memory not found")
        return memory
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error fetching memory {memory_id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Error fetching memory")

@app.post("/api/memories")
async def create_memory(
    title: str = Form(...),
    description: str = Form(...),
    link: Optional[str] = Form(None),
    image: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    username: str = Depends(get_current_username)
):
    try:
        memory_id = str(uuid.uuid4())
        image_url = None

        if image:
            try:
                # Create uploads directory if it doesn't exist
                os.makedirs("uploads", exist_ok=True)
                
                # Read and validate image
                image_bytes = await image.read()
                img = Image.open(io.BytesIO(image_bytes))
                
                # Generate unique filename
                file_extension = os.path.splitext(image.filename)[1].lower()
                if file_extension not in ['.jpg', '.jpeg', '.png', '.gif']:
                    raise HTTPException(status_code=400, detail="Invalid image format")
                    
                filename = f"{uuid.uuid4()}{file_extension}"
                filepath = os.path.join("uploads", filename)
                
                # Save image
                img.save(filepath)
                image_url = f"/uploads/{filename}"
                
            except Exception as e:
                logging.error(f"Error processing image: {str(e)}")
                raise HTTPException(status_code=400, detail="Error processing image")

        # Create memory record
        new_memory = Memory(
            id=memory_id,
            title=title,
            description=description,
            image_url=image_url,
            link=link,
            created_at=datetime.utcnow().isoformat()
        )
        
        db.add(new_memory)
        db.commit()
        db.refresh(new_memory)
        
        return new_memory
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error creating memory: {str(e)}")
        if 'db' in locals():
            db.rollback()
        raise HTTPException(status_code=500, detail="Error creating memory")

@app.put("/api/memories/{memory_id}")
async def update_memory(
    memory_id: str,
    title: str = Form(...),
    description: str = Form(...),
    link: Optional[str] = Form(None),
    image: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    username: str = Depends(get_current_username)
):
    try:
        memory = db.query(Memory).filter(Memory.id == memory_id).first()
        if not memory:
            raise HTTPException(status_code=404, detail="Memory not found")

        # Process new image if provided
        if image:
            try:
                # Create uploads directory if it doesn't exist
                os.makedirs("uploads", exist_ok=True)
                
                # Read and validate image
                image_bytes = await image.read()
                img = Image.open(io.BytesIO(image_bytes))
                
                # Generate unique filename
                file_extension = os.path.splitext(image.filename)[1].lower()
                if file_extension not in ['.jpg', '.jpeg', '.png', '.gif']:
                    raise HTTPException(status_code=400, detail="Invalid image format")
                    
                filename = f"{uuid.uuid4()}{file_extension}"
                filepath = os.path.join("uploads", filename)
                
                # Save new image
                img.save(filepath)
                
                # Delete old image if exists
                if memory.image_url:
                    old_filepath = os.path.join(".", memory.image_url.lstrip('/'))
                    if os.path.exists(old_filepath):
                        os.remove(old_filepath)
                
                memory.image_url = f"/uploads/{filename}"
                
            except Exception as e:
                logging.error(f"Error processing image: {str(e)}")
                raise HTTPException(status_code=400, detail="Error processing image")

        # Update memory fields
        memory.title = title
        memory.description = description
        memory.link = link
        
        db.commit()
        db.refresh(memory)
        
        return memory
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error updating memory: {str(e)}")
        if 'db' in locals():
            db.rollback()
        raise HTTPException(status_code=500, detail="Error updating memory")

@app.delete("/api/memories/{memory_id}")
async def delete_memory(
    memory_id: str,
    db: Session = Depends(get_db),
    username: str = Depends(get_current_username)
):
    try:
        memory = db.query(Memory).filter(Memory.id == memory_id).first()
        if not memory:
            raise HTTPException(status_code=404, detail="Memory not found")

        # Delete associated image if exists
        if memory.image_url:
            try:
                filepath = os.path.join(".", memory.image_url.lstrip('/'))
                if os.path.exists(filepath):
                    os.remove(filepath)
            except Exception as e:
                logging.warning(f"Error deleting image file: {str(e)}")

        # Delete memory record
        db.delete(memory)
        db.commit()
        
        return {"status": "success", "message": "Memory deleted"}
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error deleting memory: {str(e)}")
        if 'db' in locals():
            db.rollback()
        raise HTTPException(status_code=500, detail="Error deleting memory")

@app.post("/api/memories")
async def create_memory(
    title: str = Form(...),
    description: str = Form(None),
    image: UploadFile = File(None),
    link: str = Form(None),
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_username)
):
    memory_data = {
        "id": str(uuid.uuid4()),
        "title": title,
        "description": description,
        "link": link,
        "created_at": datetime.now().isoformat()
    }
    
    if image:
        # Save image and update memory data
        file_ext = os.path.splitext(image.filename)[1]
        file_name = f"{uuid.uuid4()}{file_ext}"
        file_path = os.path.join("uploads", file_name)
        
        with open(file_path, "wb") as f:
            content = await image.read()
            f.write(content)
            
        memory_data["image_url"] = f"/uploads/{file_name}"
    
    memory = Memory(**memory_data)
    db.add(memory)
    db.commit()
    db.refresh(memory)
    return memory

    reset_link = f"{FRONTEND_URL}/admin/reset?token={token}"
    subject = "Roses - Password Reset"
    text = f"You requested a password reset. Visit the link to reset (expires in {RESET_TOKEN_EXPIRE_MINUTES} minutes):\n\n{reset_link}\n\nIf you didn't request this, ignore this email."

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = SMTP_FROM or SMTP_USER
    msg["To"] = to_email
    msg.set_content(text)

    try:
        context = ssl.create_default_context()
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls(context=context)
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.send_message(msg)
        logging.info("Reset email sent to %s", to_email)
    except Exception as e:
        logging.exception("Failed to send reset email to %s: %s", to_email, e)


# --- Startup: ensure default admin exists ---


@app.on_event("startup")
async def ensure_admin():
    admin_username = os.getenv("ADMIN_USERNAME", "dlalhafizd@gmail.com")
    admin_password = os.getenv("ADMIN_PASSWORD", "#Roses2025")

    with SessionLocal() as db:
        existing = db.query(AdminUser).filter(AdminUser.username == admin_username).first()
        if not existing:
            admin = AdminUser(
                id=str(uuid.uuid4()),
                username=admin_username,
                password_hash=get_password_hash(admin_password),
                created_at=datetime.utcnow().isoformat(),
            )
            db.add(admin)
            db.commit()
            print(f"Default admin created: username={admin_username}")
        else:
            try:
                if not verify_password(admin_password, existing.password_hash):
                    existing.password_hash = get_password_hash(admin_password)
                    existing.last_modified = datetime.utcnow().isoformat()
                    db.add(existing)
                    db.commit()
                    print(f"Admin password updated for: {admin_username}")
                else:
                    print(f"Admin exists: {admin_username}")
            except Exception:
                print("Could not verify admin password hash; skipping update check.")


# --- Routes ---


@app.get("/api/health")
async def health_check():
    return {"status": "healthy", "service": "roses-backend"}


# --- Memories CRUD ---
@app.get("/api/memories")
async def list_memories(db: Session = Depends(get_db)):
    docs = db.query(Memory).order_by(Memory.created_at.desc()).all()
    return [
        {
            "_id": mem.id,
            "title": mem.title,
            "description": mem.description,
            "image_url": mem.image_url,
            "link": mem.link,
            "created_at": mem.created_at,
        }
        for mem in docs
    ]


@app.get("/api/memories/{memory_id}")
async def get_memory(memory_id: str, db: Session = Depends(get_db)):
    mem = db.query(Memory).filter(Memory.id == memory_id).first()
    if not mem:
        raise HTTPException(status_code=404, detail="Memory not found")
    return {
        "_id": mem.id,
        "title": mem.title,
        "description": mem.description,
        "image_url": mem.image_url,
        "link": mem.link,
        "created_at": mem.created_at,
    }


from schemas import MemoryCreate

from fastapi import Request

@app.post("/api/memories")
async def create_memory(request: Request, username: str = Depends(get_current_username), db: Session = Depends(get_db)):
    logging.info("----------------------------------------")
    logging.info(f"Received request to create memory from {username}")
    
    # Log raw request body
    raw_body = await request.json()
    logging.info(f"Raw request body: {raw_body}")
    
    try:
        # Parse the request body into our Pydantic model
        memory = MemoryCreate(**raw_body)
        logging.info(f"Parsed memory data: {memory.dict()}")
    except Exception as e:
        logging.error(f"Error parsing request data: {str(e)}")
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Invalid request format",
                "error": str(e),
                "received_data": raw_body
            }
        )
    
    # Log validation checks
    logging.info(f"Title validation: '{memory.title}' (length: {len(memory.title) if memory.title else 0})")
    logging.info(f"Description validation: '{memory.description}' (length: {len(memory.description) if memory.description else 0})")
    logging.info(f"Image URL validation: '{memory.image_url}' (length: {len(memory.image_url) if memory.image_url else 0})")
    logging.info(f"Link validation: '{memory.link}' (length: {len(memory.link) if memory.link else 0})")
    logging.info("----------------------------------------")
    
    # Validate data
    if not memory.title or not memory.title.strip():
        raise HTTPException(status_code=422, detail=[{"loc": ["body", "title"], "msg": "Title cannot be empty"}])
    if not memory.description or not memory.description.strip():
        raise HTTPException(status_code=422, detail=[{"loc": ["body", "description"], "msg": "Description cannot be empty"}])
        
    # Clean and validate the data
    memory.title = memory.title.strip() if memory.title else None
    memory.description = memory.description.strip() if memory.description else None
    memory.image_url = memory.image_url.strip() if memory.image_url else None
    memory.link = memory.link.strip() if memory.link else None
    
    # Validate URL format for link if provided
    if memory.link and not memory.link.startswith(('http://', 'https://')):
        memory.link = f"https://{memory.link}"

    # Create new memory
    memory_data = {
        "id": str(uuid.uuid4()),
        "title": memory.title,
        "description": memory.description,
        "created_at": datetime.utcnow().isoformat(),
        "image_url": memory.image_url if memory.image_url else None,
        "link": memory.link if memory.link else None
    }
    
    logging.info(f"Creating new memory with data: {memory_data}")
    new_mem = Memory(**memory_data)
    db.add(new_mem)
    db.commit()
    return {
        "_id": new_mem.id,
        "title": new_mem.title,
        "description": new_mem.description,
        "image_url": new_mem.image_url,
        "link": new_mem.link,
        "created_at": new_mem.created_at,
    }


@app.put("/api/memories/{memory_id}")
async def update_memory(memory_id: str, payload: dict, username: str = Depends(get_current_username), db: Session = Depends(get_db)):
    existing = db.query(Memory).filter(Memory.id == memory_id).first()
    if not existing:
        raise HTTPException(status_code=404, detail="Memory not found")
    update_fields = {k: v for k, v in payload.items() if k in ["title", "description", "image_url", "link"]}
    if update_fields:
        for k, v in update_fields.items():
            setattr(existing, k, v)
        db.add(existing)
        db.commit()
    return {
        "_id": existing.id,
        "title": existing.title,
        "description": existing.description,
        "image_url": existing.image_url,
        "link": existing.link,
        "created_at": existing.created_at,
    }


@app.delete("/api/memories/{memory_id}")
async def delete_memory(memory_id: str, username: str = Depends(get_current_username), db: Session = Depends(get_db)):
    existing = db.query(Memory).filter(Memory.id == memory_id).first()
    if not existing:
        raise HTTPException(status_code=404, detail="Memory not found")
    db.delete(existing)
    db.commit()
    return {"message": "Memory deleted"}


@app.post("/api/auth/login", response_model=TokenResponse)
async def login(payload: AdminLogin, db: Session = Depends(get_db)):
    user = db.query(AdminUser).filter(AdminUser.username == payload.username).first()
    if not user:
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    if not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect username or password")

    access_token = create_access_token({"sub": user.username})
    return {"access_token": access_token}


@app.post("/api/auth/forgot")
async def forgot_password(req: ForgotPasswordRequest, db: Session = Depends(get_db)):
    # Generic response to avoid user enumeration
    generic = {"message": "If the email exists, a reset link has been sent"}

    user = db.query(AdminUser).filter(AdminUser.username == req.email).first()
    if not user:
        return generic

    # Throttle: avoid too frequent requests (1 per 60s)
    last = (
        db.query(ResetToken)
        .filter(ResetToken.username == user.username)
        .order_by(ResetToken.created_at.desc())
        .limit(1)
        .all()
    )
    try:
        last_doc = last[0]
        last_created = datetime.fromisoformat(last_doc.created_at)
        if (datetime.utcnow() - last_created).total_seconds() < 60:
            return generic
    except IndexError:
        pass

    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    expires_at = (datetime.utcnow() + timedelta(minutes=RESET_TOKEN_EXPIRE_MINUTES)).isoformat()

    rt = ResetToken(
        id=str(uuid.uuid4()),
        token_hash=token_hash,
        username=user.username,
        expires_at=expires_at,
        created_at=datetime.utcnow().isoformat(),
    )
    db.add(rt)
    db.commit()

    # Send email (best-effort)
    send_reset_email(user.username, token)

    return generic


# NOTE: removed dev-only debug endpoints and plain-token storage for security.


@app.post("/api/auth/reset")
async def reset_password(req: ResetPasswordRequest, db: Session = Depends(get_db)):
    token_hash = hashlib.sha256(req.token.encode()).hexdigest()
    token_doc = db.query(ResetToken).filter(ResetToken.token_hash == token_hash).first()
    if not token_doc:
        raise HTTPException(status_code=400, detail="Invalid or expired token")

    expires_at = datetime.fromisoformat(token_doc.expires_at)
    if datetime.utcnow() > expires_at:
        db.delete(token_doc)
        db.commit()
        raise HTTPException(status_code=400, detail="Invalid or expired token")

    user = db.query(AdminUser).filter(AdminUser.username == token_doc.username).first()
    if not user:
        raise HTTPException(status_code=400, detail="Invalid token")

    # Update password
    user.password_hash = get_password_hash(req.new_password)
    user.last_modified = datetime.utcnow().isoformat()
    db.add(user)
    db.commit()

    # Remove tokens for that user
    db.query(ResetToken).filter(ResetToken.username == user.username).delete()
    db.commit()

    return {"message": "Password reset successful"}


@app.get("/api/auth/me")
async def auth_me(username: str = Depends(get_current_username)):
    """Return the username decoded from the provided Bearer token (uses Authorization header)."""
    return {"username": username}


# --- File upload handling ---
from fastapi import File, UploadFile
import shutil

# Ensure uploads directory exists
UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...), username: str = Depends(get_current_username)):
    """Handle file uploads. Returns the URL path where the file can be accessed."""
    try:
        logging.info(f"Received file upload: {file.filename} from user {username}")
        
        # Generate unique filename while preserving extension
        ext = os.path.splitext(file.filename)[1]
        filename = f"{uuid.uuid4()}{ext}"
        filepath = os.path.join(UPLOAD_DIR, filename)
        
        logging.info(f"Saving file to: {filepath}")
        
        # Ensure upload directory exists
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        
        # Save the file
        with open(filepath, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        logging.info(f"File saved successfully. Size: {os.path.getsize(filepath)} bytes")
            
        # Return the URL path (relative to backend)
        return {"image_url": f"/uploads/{filename}"}
    except Exception as e:
        logging.error(f"Upload failed: {str(e)}")
        # Log the full exception details for debugging
        import traceback
        logging.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


# --- Serve uploaded files ---
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

# Mount the uploads directory
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")

# If a frontend build exists in `build/`, serve it as the root static SPA.
# This allows deploying the frontend by copying `frontend/build` into
# `roses_backend/build` and using the same Application URL (cafie.my.id).
BUILD_DIR = os.path.join(os.path.dirname(__file__), "build")
if os.path.isdir(BUILD_DIR):
    app.mount("/", StaticFiles(directory=BUILD_DIR, html=True), name="frontend")
    # Catch-all route for client-side routing (SPA). Return index.html for any
    # non-API/static/uploads path so routes like /admin/login work when the
    # browser refreshes or navigates directly.
    @app.get("/{full_path:path}")
    async def spa_catcher(full_path: str):
        # If the request is for API or uploads or static assets, let those be
        # handled by the existing routes/static mounts.
        if full_path.startswith("api") or full_path.startswith("uploads") or full_path.startswith("static"):
            raise HTTPException(status_code=404)
        index_path = os.path.join(BUILD_DIR, "index.html")
        if os.path.exists(index_path):
            return FileResponse(index_path)
        raise HTTPException(status_code=404)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)