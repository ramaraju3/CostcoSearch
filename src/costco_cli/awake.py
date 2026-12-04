"""Keep the scheduled sync from running while the Mac is asleep.

launchd starts a missed job during a "dark wake": the few seconds a sleeping
Mac wakes for maintenance. It goes back to sleep mid-sync, and the browser
connection or a download then times out. So wait for a full wake first.
"""
import contextlib
import os
import subprocess
import time

from . import auth

POLL_S = 15
ATTEMPTS = 3


def fully_awake():
    """False only when macOS says it is in a dark wake (no Graphics capability).
    If the state cannot be read, say True so the job still runs."""
    try:
        out = subprocess.run(["/usr/bin/pmset", "-g", "systemstate"], capture_output=True,
                             text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return True
    for line in out.splitlines():
        if "Capabilities are:" in line:
            return "Graphics" in line.split("are:", 1)[1].split()
    return True


def wait_until_awake():
    if fully_awake():
        return
    print("Mac is asleep; waiting until it is fully awake", flush=True)
    while not fully_awake():
        time.sleep(POLL_S)


@contextlib.contextmanager
def stay_awake():
    """Hold off idle sleep. Closing the lid still sleeps; run() retries that."""
    try:
        proc = subprocess.Popen(["/usr/bin/caffeinate", "-i", "-w", str(os.getpid())])
    except OSError:
        proc = None
    try:
        yield
    finally:
        if proc:
            proc.terminate()
            proc.wait()


def run(job):
    """Run job() while awake, retrying failures except an expired sign-in."""
    for attempt in range(1, ATTEMPTS + 1):
        wait_until_awake()
        try:
            with stay_awake():
                return job()
        except auth.SignInExpired:
            raise
        except Exception as e:
            if attempt == ATTEMPTS:
                raise
            print(f"attempt {attempt} failed, trying again: {str(e).splitlines()[0] if str(e) else type(e).__name__}",
                  flush=True)
            time.sleep(POLL_S)
