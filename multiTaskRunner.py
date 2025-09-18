import atexit
import configparser
import logging
import subprocess
import time
import random
import sys
import traceback
import threading
import datetime
import sqlite3
import json
import ctypes

from numpy.f2py.auxfuncs import throw_error

import adbRunner  # local import
from libs.ExpiringList import ExpiringList

# --- Windows API flags ---
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001

MAIN_PROCESS_MAX_LIFE = 2000  # seconds
RALLY_PROCESS_MAX_LIFE = 450  # seconds

# --- Config ---
MAX_ACCOUNTS_TO_RUN = 2
CONFIG_FILE = "conf/android.instance.list.ini"
DB_FILE = "sqlite/kg.db3"

# --- Globals ---
running_accounts = ExpiringList()
threads = {}

def keep_awake():
    """
    Prevent Windows from going to sleep.
    Runs as a background thread.
    """
    ctypes.windll.kernel32.SetThreadExecutionState(
        ES_CONTINUOUS | ES_SYSTEM_REQUIRED
    )
    try:
        while True:
            time.sleep(60)
    except Exception:
        # Restore normal sleep behavior if thread exits unexpectedly
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)


def worker(local_section: str, logic: str, process_max_life: int, callback):
    """Worker thread that executes adbRunner logic."""
    try:
        adbRunner.main([__file__, local_section, logic, process_max_life])
    except Exception as e:
        print(f"Worker caught exception: {e}")
        traceback.print_exc()
    finally:
        print("Worker cleaning up and exiting")
        callback(local_section)


def callback_func(local_section: str):
    """Callback after worker finishes."""
    global running_accounts
    # global threads
    print(f"[Callback] Finished: {local_section}")
    running_accounts.remove(local_section)
    adbRunner.kill_vm(config.get(local_section, "vm_name"))


def get_random_section_weighted(logic: str) -> str:
    """
    Get a random config section, weighted by past executions.
    Sections with fewer runs in the last 3 hours are more likely to be chosen.
    """
    con = sqlite3.connect(DB_FILE)
    cur = con.cursor()

    query = """
        SELECT instance, COUNT(*)
        FROM RunLog
        WHERE logic = ? 
          AND datetime_unix > strftime('%s', datetime('now','-3 hours'))
        GROUP BY instance
    """
    cur.execute(query, (logic,))

    db_weights = {x: y for x, y in cur.fetchall()}
    con.close()

    weights = []
    for section in sections:
        vm_name = config.get(section, "vm_name")
        forbidden_logic_list = json.loads(config.get(section, "forbidden_logic"))

        if logic in forbidden_logic_list:
            weights.append(0)
        elif vm_name in db_weights:
            weights.append(int(10000 / (1 + db_weights[vm_name])))
        else:
            weights.append(10000)

    return random.choices(sections, weights=weights, k=1)[0]


# --- Load Config ---
config = configparser.ConfigParser()
config.read(CONFIG_FILE)
sections = config.sections()

# --- Start background keep-awake thread ---
threading.Thread(target=keep_awake, daemon=True).start()


def main():
    """Main loop controlling execution scheduling."""
    global running_accounts

    max_active_accounts = MAX_ACCOUNTS_TO_RUN

    while True:

        if running_accounts.length() >= max_active_accounts:
            print(f"[Main] Max {MAX_ACCOUNTS_TO_RUN} accounts running")
            print("Active accounts:", ", ".join(running_accounts.list()))
            time.sleep(30)
            continue

        try:
            logic = random.choice(["main", "main", "rally"])
            current_hour = datetime.datetime.now().hour

            # Every 4 hours: run "rally_exclusively" with an extra thread
            if current_hour % 4 == 0:
            #if True:
                logic = "rally_exclusively"
                max_active_accounts = MAX_ACCOUNTS_TO_RUN + 2
            else:
                max_active_accounts = MAX_ACCOUNTS_TO_RUN

            print(f"[Main] Running logic: {logic}")

            process_max_life = get_process_max_life(logic)

            section = get_random_section_weighted(logic)

            if running_accounts.contains(section):
                print(f"[Main] Account {section} is busy")
                time.sleep(1)
                continue

            running_accounts.append(section, process_max_life, callback_func)
            print(f"[Main] Active accounts: {', '.join(running_accounts.list())}")

            # Launch worker thread
            threading.Thread(
                target=worker,
                args=(section, logic, process_max_life, callback_func),
               daemon=False
            ).start()

            time.sleep(90)

        except Exception as e:
            if "section" in locals() and  running_accounts.contains(section):
                running_accounts.remove(section)

            print("[Error] Unexpected error:", e)
            print(traceback.format_exc())


# Termination action for script exit
def cleanup_script():
    subprocess.Popen(
        (
            '"F:\\LDPlayer\\LDPlayer9\\ldconsole.exe" quitall'
        ),
        shell=True,
        stdin=subprocess.PIPE,
        stderr=subprocess.PIPE,
        stdout=subprocess.PIPE,
        universal_newlines=True,
    )

def get_process_max_life(logic):
    if logic == 'rally_exclusively' or logic == 'rally':
        return RALLY_PROCESS_MAX_LIFE

    if logic == 'main':
        return MAIN_PROCESS_MAX_LIFE

    raise Exception('logic %s is not supported' % logic)


# Register script cleanup with atexit
atexit.register(cleanup_script)

if __name__ == "__main__":
    main()
