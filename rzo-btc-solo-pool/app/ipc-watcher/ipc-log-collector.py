#!/usr/bin/env python3
"""RZO IPC log collector: read-only Docker JSON log follower."""

import json
import os
import re
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

SOURCE = Path(os.environ.get("RZO_POOL_LOG", "/para-data/pool-runtime.log"))
DEST = Path(os.environ.get("RZO_IPC_LOG", "/para-data/ipc-events.log"))
RUN_FILE = Path(os.environ.get("RZO_IPC_RUN_FILE", "/para-data/ipc-run-id"))

PATTERNS = (
    "rzo template_published source=native_ipc",
    "rzo template_published source=rpc_fallback",
    "rzo template_published source=mining_job_rpc",
    "rzo wait_next lost readiness",
    "rzo template source=native_ipc",
    "rzo template source=rpc_fallback",
    "native ipc published immediately",
    "rzo native ipc connected",
    "ipc reconnect failed",
    "ipc connection timed out",
    "ipc worker not connected",
    "ipc template task timed out",
    "ipc template failed during gbt",
)

MAX_BYTES = 262144


def write_event(message, run_id, run_started):
    # Strip terminal formatting, not the original timestamp.
    message = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", message)
    stamp = message.split(None, 1)[0] if message.strip() else ""
    try:
        event_time = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        if event_time.tzinfo is None or event_time.timestamp() < run_started:
            return
    except (ValueError, OverflowError):
        return
    lower = message.lower()
    pattern = next((p for p in PATTERNS if p in lower), None)
    if pattern is None:
        return

    height = re.search(r"\bheight=(\d+)", lower)
    event = pattern
    if height:
        event += f" height={height.group(1)}"

    stamp = event_time.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    DEST.parent.mkdir(parents=True, exist_ok=True)

    with DEST.open("a", encoding="utf-8") as stream:
        stream.write(f"{stamp} run_id={run_id} {event}\n")

    if DEST.stat().st_size > MAX_BYTES:
        with DEST.open("rb") as stream:
            stream.seek(-MAX_BYTES, os.SEEK_END)
            data = stream.read()

        cut = data.find(b"\n")
        if cut >= 0:
            data = data[cut + 1:]

        temp = DEST.with_suffix(".log.tmp")
        temp.write_bytes(data)
        temp.replace(DEST)



def follow_once(run_id, run_started, offsets, finished):
    # The Rust writer closes each archived inode before the next record.
    # Follow by inode, not pathname; drain any final records after rename.
    prefix = SOURCE.name + "."
    archives = sorted(p for p in SOURCE.parent.glob(prefix + "*")
                      if re.fullmatch(r"[0-9]{39}", p.name[len(prefix):]))
    finished.intersection_update(str(p) for p in archives)
    for path in archives + [SOURCE]:
        archived = path != SOURCE
        if archived and str(path) in finished:
            continue
        try:
            with path.open("rb") as stream:
                st = os.fstat(stream.fileno())
                identity = (st.st_dev, st.st_ino)
                if st.st_mtime < run_started:
                    continue
                offset = offsets.get(identity, 0)
                if offset > st.st_size:
                    offset = 0
                stream.seek(offset)
                while True:
                    line = stream.readline()
                    if not line or not line.endswith(b"\n"):
                        break
                    write_event(line.decode("utf-8", errors="replace"), run_id, run_started)
                    offsets[identity] = stream.tell()
                if archived:
                    finished.add(str(path))
                    offsets.pop(identity, None)
        except FileNotFoundError:
            continue
    # An active inode may have been renamed after glob(); keep its offset until drained.
    # Finished archives are keyed by pathname, avoiding suppression on inode reuse.


def main():
    offsets = {}
    finished = set()
    active_run = None
    while True:
        try:
            with RUN_FILE.open(encoding="utf-8") as run_stream:
                run_id = run_stream.read().strip()
                run_started = os.fstat(run_stream.fileno()).st_mtime
            if not re.fullmatch(r"[0-9a-fA-F-]{36}", run_id):
                time.sleep(1)
                continue
            if run_id != active_run:
                active_run = run_id
                offsets.clear()
                finished.clear()
            follow_once(run_id, run_started, offsets, finished)
            time.sleep(0.5)
        except OSError:
            time.sleep(2)


if __name__ == "__main__":
    main()
