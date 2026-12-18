
import os
import subprocess
from pathlib import Path
from datetime import datetime

from dotenv import load_dotenv
from sqlalchemy.engine import make_url


# ==================================================
# CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env", override=True)

PG_DUMP = Path(
    r"C:\Program Files\PostgreSQL\18\bin\pg_dump.exe"
)

PG_RESTORE = Path(
    r"C:\Program Files\PostgreSQL\18\bin\pg_restore.exe"
)

BACKUP_DIR = BASE_DIR / "exports"
BACKUP_DIR.mkdir(parents=True, exist_ok=True)

# Only this database is allowed for restore testing.
RESTORE_TEST_DATABASE = "Chatbot_Restore_Test"


# ==================================================
# DATABASE CONFIGURATION
# ==================================================

def get_database_config():
    """Read and validate PostgreSQL database configuration."""

    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise ValueError("DATABASE_URL not found in .env!")

    db_url = make_url(database_url)

    if db_url.drivername not in (
        "postgresql",
        "postgresql+psycopg"
    ):
        raise ValueError("Unsupported database type!")

    if not db_url.username or not db_url.password:
        raise ValueError(
            "Database username or password is missing!"
        )

    return db_url


def get_postgres_environment(db_url):
    """Prepare environment variables for PostgreSQL commands."""

    process_env = os.environ.copy()
    process_env["PGPASSWORD"] = db_url.password

    return process_env


# ==================================================
# CREATE DATABASE BACKUP
# ==================================================

def create_database_backup():
    """Create a timestamped PostgreSQL database backup."""

    db_url = get_database_config()

    if not PG_DUMP.exists():
        raise FileNotFoundError(
            f"pg_dump not found: {PG_DUMP}"
        )

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    backup_file = (
        BACKUP_DIR /
        f"chatbot_backup_{timestamp}.dump"
    )

    process_env = get_postgres_environment(db_url)

    command = [
        str(PG_DUMP),
        "-h", db_url.host or "localhost",
        "-p", str(db_url.port or 5432),
        "-U", db_url.username,
        "-d", db_url.database,
        "-F", "c",
        "-f", str(backup_file)
    ]

    try:
        result = subprocess.run(
            command,
            env=process_env,
            capture_output=True,
            text=True,
            timeout=300
        )

        if result.returncode != 0:
            raise RuntimeError(
                f"Database backup failed: {result.stderr.strip()}"
            )

        if (
            not backup_file.exists()
            or backup_file.stat().st_size == 0
        ):
            raise RuntimeError(
                "Backup file is empty or missing!"
            )

        return {
            "success": True,
            "message": "Database backup created successfully!",
            "filename": backup_file.name,
            "file_path": str(backup_file),
            "size_bytes": backup_file.stat().st_size
        }

    except Exception:
        if backup_file.exists():
            backup_file.unlink()

        raise


# ==================================================
# RESTORE DATABASE BACKUP
# ==================================================

def restore_database_backup(
    filename,
    confirm_restore=False
):
    """
    Restore a PostgreSQL backup into Chatbot_Restore_Test.

    The active Chatbot database is never selected as the restore target.
    Existing objects in the test database may be replaced.
    """

    # Explicit confirmation is required.
    if confirm_restore is not True:
        raise ValueError(
            "You must confirm before restoring the database!"
        )

    db_url = get_database_config()

    if not PG_RESTORE.exists():
        raise FileNotFoundError(
            f"pg_restore not found: {PG_RESTORE}"
        )

    # Validate filename.
    if not filename or Path(filename).name != filename:
        raise ValueError("Invalid backup filename!")

    if not filename.lower().endswith(".dump"):
        raise ValueError(
            "Only PostgreSQL .dump backup files are supported!"
        )

    backup_file = (BACKUP_DIR / filename).resolve()

    # Prevent path traversal.
    if backup_file.parent != BACKUP_DIR.resolve():
        raise ValueError("Invalid backup file location!")

    if not backup_file.exists():
        raise FileNotFoundError(
            f"Backup file not found: {filename}"
        )

    if not backup_file.is_file():
        raise ValueError("Selected backup is not a file!")

    if backup_file.stat().st_size == 0:
        raise ValueError("Selected backup file is empty!")

    # Safety check: never restore into the active database.
    if RESTORE_TEST_DATABASE == db_url.database:
        raise ValueError(
            "Restore target cannot be the active application database!"
        )

    process_env = get_postgres_environment(db_url)

    command = [
        str(PG_RESTORE),
        "-h", db_url.host or "localhost",
        "-p", str(db_url.port or 5432),
        "-U", db_url.username,
        "-d", RESTORE_TEST_DATABASE,
        "--clean",
        "--if-exists",
        "--no-owner",
        "--no-privileges",
        "--exit-on-error",
        str(backup_file)
    ]

    result = subprocess.run(
        command,
        env=process_env,
        capture_output=True,
        text=True,
        timeout=600
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"Database restore failed: {result.stderr.strip()}"
        )

    return {
        "success": True,
        "message": "Database restored successfully!",
        "filename": backup_file.name,
        "backup_filename": backup_file.name,
        "database": RESTORE_TEST_DATABASE,
        "target_database": RESTORE_TEST_DATABASE,
        "size_bytes": backup_file.stat().st_size
    }
