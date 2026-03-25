import os
import shutil
import sys
import subprocess
from invoke import task

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
VENV_DIR = os.path.join(ROOT_DIR, 'venv-invoke')
BACKEND_DIR = os.path.join(ROOT_DIR, 'backend')
APP_DIR = os.path.join(BACKEND_DIR, 'app')
FRONTEND_DIR = os.path.join(ROOT_DIR, 'frontend')
DB_PATH = os.path.join(APP_DIR, 'databases', 'yip.db')
sys.path.insert(0, ROOT_DIR)

@task
def help(c):
    """Display help information about available commands."""
    print("Available commands:")
    print("invoke run -> Runs both backend and frontend concurrently in separate terminal windows.")
    print("invoke backend -> Runs only the backend server.")
    print("invoke frontend -> Runs only the frontend development server.")
    print("invoke collect -l n -> Runs the data collection process, fetching recent videos with a limit of n per channel.")
    print("invoke collect_claims_only -> Runs the claims-only data collection process, only fetches claims for transcripts that have none.")
    print("invoke collect_narratives_only -> Run the narrative-only data collection process, only fetches narratives for transcripts that have none.")
    print("invoke reset_db -> Resets the database by clearing all data.")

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
        print("Error: 'invoke setup' must not be run inside a virtual environment. Deactivate first.")
        return

    # Remove old venv-invoke if it exists
    if os.path.exists(VENV_DIR):
        print("Removing old venv-invoke...")
        shutil.rmtree(VENV_DIR)

    print("Creating venv-invoke...")
    c.run(f"python3.11 -m venv {VENV_DIR}")

    # Use the venv's python directly — no activation needed, works cross-platform
    python = os.path.join(VENV_DIR, "Scripts" if sys.platform == "win32" else "bin", "python")

    python = os.path.join(VENV_DIR, "Scripts" if sys.platform == "win32" else "bin", "python")

    # In your setup task:
    print("Installing app requirements...")
    c.run(f'"{python}" -u -m pip install -q -r "{os.path.join(BACKEND_DIR, "requirements.txt")}"')

    print("Setup complete. Use venv-invoke/Scripts/python (or bin/python on Linux) to run manually.")


@task
def install_reqs(c):
    if sys.prefix == sys.base_prefix:
        print("Error: 'invoke install-reqs' must be run inside a virtual environment. Activate one first.")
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
    """Run the React frontend server."""
    print("Starting frontend server...")
    os.chdir(FRONTEND_DIR)
    c.run("npm install")
    c.run("npm run dev")
    os.chdir(ROOT_DIR)

@task
def collect(c, limit=1):
    """Run the data collection process."""
    if not os.path.exists(DB_PATH):
        print(f"Error: Database not found at {DB_PATH}. Create it by running the schema.sql first.")
        return

    python = os.path.join(VENV_DIR, "Scripts" if sys.platform == "win32" else "bin", "python")
    print(f"Starting data collection with recent video fetch limit: {limit}...")
    os.chdir(BACKEND_DIR)
    #u flag is to flush output immediately, so we can see progress in real time
    c.run(f'"{python}" -u -m collection.Collection collect {limit}')
    os.chdir(ROOT_DIR)

@task
def collect_claims_only(c):
    """Run the claims-only data collection process."""
    if not os.path.exists(DB_PATH):
        print(f"Error: Database not found at {DB_PATH}. Create it by running the schema.sql first.")
        return

    python = os.path.join(VENV_DIR, "Scripts" if sys.platform == "win32" else "bin", "python")
    print("Starting claims-only data collection...")
    os.chdir(BACKEND_DIR)
    #u flag is to flush output immediately, so we can see progress in real time
    c.run(f'"{python}" -u -m collection.Collection collect_claims_only')
    os.chdir(ROOT_DIR)

@task
def collect_narratives_only(c):
    """Run the narrative-only data collection process."""
    if not os.path.exists(DB_PATH):
        print(f"Error: Database not found at {DB_PATH}.")
        return

    python = os.path.join(VENV_DIR, "Scripts" if sys.platform == "win32" else "bin", "python")
    print("Starting narrative-only data collection...")
    os.chdir(BACKEND_DIR)
    #u flag is to flush output immediately, so we can see progress in real time
    c.run(f'"{python}" -u -m collection.Collection collect_narratives_only')
    os.chdir(ROOT_DIR)

@task
def collect_comments_only(c):
    """Fetch comments for videos that don't have them yet."""
    if not os.path.exists(DB_PATH):
        print(f"Error: Database not found at {DB_PATH}.")
        return

    python = os.path.join(VENV_DIR, "Scripts" if sys.platform == "win32" else "bin", "python")
    print("Starting comment collection...")
    os.chdir(BACKEND_DIR)
    c.run(f'"{python}" -u -m collection.Collection collect_comments_only')
    os.chdir(ROOT_DIR)

@task
def backfill_comments(c, limit=0):
    """Backfill comments for existing videos. Use --limit N to process in batches."""
    if not os.path.exists(DB_PATH):
        print(f"Error: Database not found at {DB_PATH}.")
        return

    python = os.path.join(VENV_DIR, "Scripts" if sys.platform == "win32" else "bin", "python")
    print(f"Starting comment backfill (limit: {limit if limit else 'all'})...")
    os.chdir(BACKEND_DIR)
    c.run(f'"{python}" -u -m collection.Collection backfill_comments {limit}')
    os.chdir(ROOT_DIR)

@task
def analyze_comments(c):
    """Run sentiment analysis on pending comments and compute video aggregates."""
    if not os.path.exists(DB_PATH):
        print(f"Error: Database not found at {DB_PATH}.")
        return

    python = os.path.join(VENV_DIR, "Scripts" if sys.platform == "win32" else "bin", "python")
    print("Starting comment sentiment analysis...")
    os.chdir(BACKEND_DIR)
    c.run(f'"{python}" -u -m collection.Collection analyze_comments')
    os.chdir(ROOT_DIR)

@task
def migrate_db(c):
    """Run database migrations (safe to run multiple times)."""
    if not os.path.exists(DB_PATH):
        print(f"Error: Database not found at {DB_PATH}.")
        return

    python = os.path.join(VENV_DIR, "Scripts" if sys.platform == "win32" else "bin", "python")
    print("Running database migrations...")
    os.chdir(BACKEND_DIR)
    c.run(f'"{python}" -u -m app.databases.migrate_add_comments')
    os.chdir(ROOT_DIR)

@task
def reset_db(c):
    """Reset the database by clearing all data."""
    if not os.path.exists(DB_PATH):
        print(f"Error: Database not found at {DB_PATH}. Nothing to reset.")
        return

    confirm = input("Warning: This will delete ALL data. Type 'yes' to confirm: ")
    if confirm.strip().lower() != 'yes':
        print("Reset cancelled.")
        return

    python = os.path.join(VENV_DIR, "Scripts" if sys.platform == "win32" else "bin", "python")
    print("Resetting the database...")
    os.chdir(BACKEND_DIR)
    #u flag is to flush output immediately, so we can see progress in real time
    c.run(f'"{python}" -u -m collection.Collection reset')
    os.chdir(ROOT_DIR)