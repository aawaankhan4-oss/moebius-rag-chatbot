"""Keeps the SQLite database alive across restarts on hosts with no
persistent disk (e.g. Render's free tier), by using the same Backblaze B2
bucket already used for original file storage as a backing store for the
database file itself.

Call `restore_db_from_b2()` once at startup, *before* the first
`get_connection()` — it pulls down the last snapshot if one exists, or
leaves a fresh empty schema to be created otherwise. Call
`start_periodic_snapshots()` after startup to push a fresh copy back up
every few minutes (only if the file actually changed), and
`snapshot_db_to_b2()` directly after anything important (ingestion, a new
signup) so a restart right afterward can't lose it.

Entirely optional, like `cloud_storage` itself: on a host with a real
persistent disk (e.g. a Fly.io volume) this is simply never called, and
the database just lives on disk as it always has.
"""
import atexit
import os
import signal
import threading
import time
from pathlib import Path

import cloud_storage

# Computed independently rather than imported from `ingest.py` — this module
# is imported *by* ingest.py (to snapshot after a standalone ingestion run),
# so importing DB_PATH back from there would be a circular import.
DB_PATH = Path(__file__).parent / "db" / "knowledge.db"
DB_SNAPSHOT_KEY = "db_snapshot/knowledge.db"
SNAPSHOT_INTERVAL_SECONDS = 300

_last_snapshotted_mtime = None
_snapshot_lock = threading.Lock()


def restore_db_from_b2():
    """Pull down the last known-good snapshot before the app opens the
    database for the first time. Safe to call even if B2 isn't configured,
    or if no snapshot has ever been uploaded (fresh install)."""
    if not cloud_storage.is_configured():
        return
    DB_PATH.parent.mkdir(exist_ok=True)
    if not cloud_storage.object_exists(DB_SNAPSHOT_KEY):
        print("db_sync: no snapshot found in cloud storage yet — starting fresh.")
        return
    try:
        cloud_storage.download_file(DB_SNAPSHOT_KEY, DB_PATH)
        print(f"db_sync: restored database from cloud snapshot ({DB_PATH.stat().st_size} bytes).")
    except Exception as e:
        print(f"db_sync: couldn't restore snapshot, starting fresh instead ({e}).")


def snapshot_db_to_b2(force=False):
    """Upload the current database file, unless it hasn't changed since the
    last snapshot (skip pointless uploads on an idle app)."""
    global _last_snapshotted_mtime
    if not cloud_storage.is_configured():
        return
    if not DB_PATH.exists():
        return
    with _snapshot_lock:
        mtime = DB_PATH.stat().st_mtime
        if not force and mtime == _last_snapshotted_mtime:
            return
        try:
            cloud_storage.upload_file(DB_PATH, DB_SNAPSHOT_KEY)
            _last_snapshotted_mtime = mtime
            print("db_sync: snapshot uploaded.")
        except Exception as e:
            print(f"db_sync: snapshot upload failed, will retry next cycle ({e}).")


def _snapshot_loop():
    while True:
        time.sleep(SNAPSHOT_INTERVAL_SECONDS)
        snapshot_db_to_b2()


def start_periodic_snapshots():
    """Start the background snapshot loop, and make sure a final snapshot
    goes up on normal shutdown (e.g. Render sending SIGTERM to scale down
    or redeploy) so nothing written since the last periodic snapshot is lost."""
    if not cloud_storage.is_configured():
        return

    threading.Thread(target=_snapshot_loop, daemon=True).start()

    def _final_snapshot(*_args):
        snapshot_db_to_b2(force=True)

    atexit.register(_final_snapshot)
    try:
        signal.signal(signal.SIGTERM, lambda signum, frame: (_final_snapshot(), os._exit(0)))
    except ValueError:
        # Only the main thread of the main interpreter can set signal
        # handlers — harmless to skip under a runner that already handles it.
        pass
