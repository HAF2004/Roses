import os
import zipfile
from pathlib import Path

def create_deployment_package():
    # Essential directories and files
    essential_paths = [
        # Core application files
        "main.py",
        "requirements.txt",
        "alembic.ini",
        # App core
        "app/core/config.py",
        "app/core/security.py",
        # Database
        "app/db/session.py",
        "app/db/base.py",
        # Models
        "app/models/admin_user.py",
        "app/models/memory.py",
        "app/models/reset_token.py",
        "app/models/__init__.py",
        # API endpoints
        "app/api/v1/endpoints/auth.py",
        "app/api/v1/endpoints/users.py",
        "app/api/v1/endpoints/__init__.py",
        "app/api/v1/__init__.py",
        "app/api/__init__.py",
        # Schemas
        "app/schemas/user.py",
        "app/schemas/token.py",
        "app/schemas/__init__.py",
        # Migrations
        "alembic/env.py",
        "alembic/script.py.mako",
        "alembic/versions",
    ]

    # Create deployment zip
    zip_name = "roses_backend_deploy.zip"
    with zipfile.ZipFile(zip_name, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for path in essential_paths:
            if os.path.exists(path):
                if os.path.isfile(path):
                    zipf.write(path)
                elif os.path.isdir(path):
                    for root, _, files in os.walk(path):
                        for file in files:
                            if not file.endswith('.pyc') and not file.endswith('.pyo'):
                                file_path = os.path.join(root, file)
                                zipf.write(file_path)

    print(f"Created deployment package: {zip_name}")
    print("\nIncluded essential files:")
    with zipfile.ZipFile(zip_name, 'r') as zipf:
        for file in zipf.namelist():
            print(f"- {file}")

if __name__ == "__main__":
    # Ensure we're in the right directory
    backend_dir = Path(__file__).parent
    os.chdir(backend_dir)
    create_deployment_package()