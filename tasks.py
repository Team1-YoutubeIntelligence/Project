import os
import shutil
import sys
import subprocess
from invoke import task

ROOT_DIR     = os.path.dirname(os.path.abspath(__file__))
VENV_DIR     = os.path.join(ROOT_DIR, 'venv-invoke')
BACKEND_DIR  = os.path.join(ROOT_DIR, 'backend')
APP_DIR      = os.path.join(BACKEND_DIR, 'app')
FRONTEND_DIR = os.path.join(ROOT_DIR, 'frontend')

DB_DIR       = os.path.join(APP_DIR, 'databases')
DB_PATH      = os.path.join(DB_DIR, 'yip.db')
TEST_DB_PATH = os.path.join(DB_DIR, 'yip_test.db')

# Ran as a plain script (python path/to/script.py), NOT as a module
# (python -m app.databases.init_test_db). The distinction matters:
# running as a module triggers app/__init__.py; running as a script does not.
INIT_TEST_DB_SCRIPT = os.path.join(DB_DIR, 'init_test_db.py')

sys.path.insert(0, ROOT_DIR)


@task
def help(c):
    """Display help information about available commands."""
    print("Available commands:")
    print("  invoke run                     -> Runs backend and frontend concurrently.")
    print("  invoke backend                 -> Runs only the backend server.")
    print("  invoke frontend                -> Runs only the frontend server.")
    print("  invoke collect -l n            -> Data collection (n videos per channel).")
    print("  invoke collect-claims-only     -> Extract claims for unprocessed transcripts.")
    print("  invoke collect-narratives-only -> Cluster claims into narratives.")
    print("  invoke migrate-db              -> Run outstanding DB migrations.")
    print("  invoke reset-db                -> Reset the dev DB (clears all data).")
    print("  invoke init-test-db            -> Drop, recreate, and seed yip_test.db.")
    print("  invoke test                    -> Init test DB then run the pytest suite.")


@task
def run(c):
    """Run the full application (backend and frontend)."""
    print("Starting the full application...")
    if sys.platform == "win32":
        c.run("start cmd /k invoke backend & start cmd /k invoke frontend")
    else:
        subprocess.Popen(["invoke", "backend"])
    c.run("invoke frontend")


@task
def setup(c):
    """Create venv-invoke and install all dependencies."""
    if sys.prefix != sys.base_prefix:
        print("Error: deactivate your current venv before running 'invoke setup'.")
        return

    if os.path.exists(VENV_DIR):
        print("Removing old venv-invoke...")
        shutil.rmtree(VENV_DIR)

    print("Creating venv-invoke...")
    c.run(f"python3.11 -m venv {VENV_DIR}")

    python = os.path.join(VENV_DIR, "Scripts" if sys.platform == "win32" else "bin", "python")

    print("Installing app requirements...")
    c.run(f'"{python}" -u -m pip install -q -r "{os.path.join(BACKEND_DIR, "requirements.txt")}"')

    print("Setup complete. Use venv-invoke/Scripts/python (or bin/python on Linux) to run manually.")


@task
def install_reqs(c):
    """Install requirements into the active venv."""
    if sys.prefix == sys.base_prefix:
        print("Error: activate a venv before running 'invoke install-reqs'.")
        return

    print("Installing app requirements...")
    c.run(f"python3.11 -u -m pip install -q -r {os.path.join(BACKEND_DIR, 'requirements.txt')}")


@task
def backend(c):
    """Run the Flask backend server."""
    if not os.path.exists(VENV_DIR):
        print("Error: venv-invoke not found. Run 'invoke setup' first.")
        return

    python = os.path.join(VENV_DIR, "Scripts" if sys.platform == "win32" else "bin", "python")
    print("Starting backend server...")
    os.chdir(BACKEND_DIR)
    c.run(f'"{python}" -m app.app')
    os.chdir(ROOT_DIR)


@task
def frontend(c):
    """Run the React frontend development server."""
    print("Starting frontend server...")
    os.chdir(FRONTEND_DIR)
    c.run("npm install")
    c.run("npm run dev")
    os.chdir(ROOT_DIR)


@task
def collect(c, limit=1):
    """Run the full data collection pipeline."""
    if not os.path.exists(DB_PATH):
        print(f"Error: {DB_PATH} not found.")
        return

    python = os.path.join(VENV_DIR, "Scripts" if sys.platform == "win32" else "bin", "python")
    print(f"Starting data collection with recent video fetch limit: {limit}...")
    os.chdir(BACKEND_DIR)
    c.run(f'"{python}" -u -m collection.Collection collect {limit}')
    os.chdir(ROOT_DIR)


@task
def collect_claims_only(c):
    """Extract claims for transcripts that have none."""
    if not os.path.exists(DB_PATH):
        print(f"Error: {DB_PATH} not found.")
        return

    python = os.path.join(VENV_DIR, "Scripts" if sys.platform == "win32" else "bin", "python")
    print("Starting claims-only data collection...")
    os.chdir(BACKEND_DIR)
    c.run(f'"{python}" -u -m collection.Collection collect_claims_only')
    os.chdir(ROOT_DIR)


@task
def collect_narratives_only(c):
    """Cluster claims into narratives for transcripts that need it."""
    if not os.path.exists(DB_PATH):
        print(f"Error: {DB_PATH} not found.")
        return

    python = os.path.join(VENV_DIR, "Scripts" if sys.platform == "win32" else "bin", "python")
    print("Starting narrative-only data collection...")
    os.chdir(BACKEND_DIR)
    c.run(f'"{python}" -u -m collection.Collection collect_narratives_only')
    os.chdir(ROOT_DIR)


@task
def collect_comments_only(c):
    """Fetch YouTube comments for videos that don't have them yet."""
    if not os.path.exists(DB_PATH):
        print(f"Error: {DB_PATH} not found.")
        return

    python = os.path.join(VENV_DIR, "Scripts" if sys.platform == "win32" else "bin", "python")
    print("Starting comment collection...")
    os.chdir(BACKEND_DIR)
    c.run(f'"{python}" -u -m collection.Collection collect_comments_only')
    os.chdir(ROOT_DIR)


@task
def backfill_comments(c, limit=0):
    """Backfill comments for existing videos. --limit N to batch."""
    if not os.path.exists(DB_PATH):
        print(f"Error: {DB_PATH} not found.")
        return

    python = os.path.join(VENV_DIR, "Scripts" if sys.platform == "win32" else "bin", "python")
    print(f"Starting comment backfill (limit: {limit if limit else 'all'})...")
    os.chdir(BACKEND_DIR)
    c.run(f'"{python}" -u -m collection.Collection backfill_comments {limit}')
    os.chdir(ROOT_DIR)


@task
def analyze_comments(c):
    """Run sentiment analysis on pending comments."""
    if not os.path.exists(DB_PATH):
        print(f"Error: {DB_PATH} not found.")
        return

    python = os.path.join(VENV_DIR, "Scripts" if sys.platform == "win32" else "bin", "python")
    print("Starting comment sentiment analysis...")
    os.chdir(BACKEND_DIR)
    c.run(f'"{python}" -u -m collection.Collection analyze_comments')
    os.chdir(ROOT_DIR)


@task
def migrate_db(c):
    """Run outstanding database migrations against yip.db."""
    if not os.path.exists(DB_PATH):
        print(f"Error: {DB_PATH} not found.")
        return

    python = os.path.join(VENV_DIR, "Scripts" if sys.platform == "win32" else "bin", "python")
    print("Running database migrations...")
    os.chdir(BACKEND_DIR)
    c.run(f'"{python}" -u -m app.databases.migrate_add_comments')
    os.chdir(ROOT_DIR)


@task
def reset_db(c):
    """Reset the dev database — deletes ALL data. Prompts for confirmation."""
    if not os.path.exists(DB_PATH):
        print(f"Error: {DB_PATH} not found. Nothing to reset.")
        return

    confirm = input("Warning: This will delete ALL data in yip.db. Type 'yes' to confirm: ")
    if confirm.strip().lower() != 'yes':
        print("Reset cancelled.")
        return

    python = os.path.join(VENV_DIR, "Scripts" if sys.platform == "win32" else "bin", "python")
    print("Resetting the database...")
    os.chdir(BACKEND_DIR)
    c.run(f'"{python}" -u -m collection.Collection reset')
    os.chdir(ROOT_DIR)


# ---------------------------------------------------------------------------
# Test database tasks
# ---------------------------------------------------------------------------

@task(name="init-test-db")
def init_test_db(c):
    """Drop, recreate, and seed yip_test.db."""
    if not os.path.exists(INIT_TEST_DB_SCRIPT):
        print(
            f"Error: {INIT_TEST_DB_SCRIPT} not found.\n"
            "Copy init_test_db.py into backend/app/databases/ first."
        )
        return

    print("Initialising test database...")
    c.run(f"python -u \"{INIT_TEST_DB_SCRIPT}\"")


@task(name="test")
def run_tests(c, path="backend/tests", verbose=False):
    """Initialise the test database then run pytest."""
    if not os.path.exists(INIT_TEST_DB_SCRIPT):
        print(
            f"Error: {INIT_TEST_DB_SCRIPT} not found.\n"
            "Copy init_test_db.py into backend/app/databases/ first."
        )
        return

    print("Step 1/2 — Initialising test database...")
    c.run(f"python -u \"{INIT_TEST_DB_SCRIPT}\"")

    print("Step 2/2 — Running tests...")
    flags = "-v" if verbose else ""
    if sys.platform == "win32":
        c.run(f"set TESTING=1 && python -m pytest {flags} {path}")
    else:
        c.run(f"TESTING=1 python -m pytest {flags} {path}")