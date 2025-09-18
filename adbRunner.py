#!/usr/bin/env python3
"""
Automation script for running Android emulator instances with LDPlayer.

Features:
- Runs accounts with specific logic (main, rally, dev, rally_exclusively).
- Logs runs into SQLite.
- Kills long-running processes after a timeout.
"""
import sys
import time
import logging
import sqlite3
import configparser
import subprocess
import traceback
from datetime import datetime
from threading import Timer

import psutil
from libs.KG import KG
from libs.LogHandler import LogHandler
from libs.Config import config

# --- Logging Configuration ---
LogHandler.get_logger()

LDPLAYER_PATH = config.ldplayer_path
DB_PATH = config.sqlite_db_path
CONFIG_PATH = "conf/android.instance.list.ini"

# --- Load instance config ---
instanceConfig = configparser.ConfigParser()
instanceConfig.read(CONFIG_PATH)


# --- Utility Functions ---
def run_subprocess(command: str, hidden: bool = True) -> subprocess.Popen:
    """Run a subprocess with consistent startup settings."""
    startupinfo = subprocess.STARTUPINFO()
    if hidden:
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

    return subprocess.Popen(
        command,
        shell=True,
        startupinfo=startupinfo,
        stdin=subprocess.PIPE,
        stderr=subprocess.PIPE,
        stdout=subprocess.PIPE,
        universal_newlines=True,
    )


def get_running_parameters(args):
    """Validate and parse command-line arguments."""
    if len(args) != 4:
        raise ValueError("Usage: script.py <account> <logic> <max_process_life>")

    account_to_run, logic_to_run, process_max_life = args[1], args[2], args[3]

    if not instanceConfig.has_section(account_to_run):
        raise ValueError(f"Account '{account_to_run}' not found in {CONFIG_PATH}")

    if logic_to_run not in {"main", "rally", "dev", "rally_exclusively"}:
        raise ValueError(f"Logic '{logic_to_run}' is not supported")

    return account_to_run, logic_to_run, process_max_life


def stat_main_run():
    """Return count of unique 'main' runs in the last 11 hours."""
    with sqlite3.connect(DB_PATH) as con:
        cur = con.cursor()
        cur.execute("""
            SELECT COUNT(DISTINCT instance)
            FROM RunLog
            WHERE logic = 'main'
              AND datetime_unix > strftime('%s', datetime('now','-11 hours'))
        """)
        result = cur.fetchone()
    return result[0] if result else 0


def kill_process(pid: int):
    """Terminate a process by PID."""
    logging.warning(f"Killing process {pid} due to timeout")
    try:
        proc = psutil.Process(pid)
        proc.terminate()
        proc.wait(timeout=3)
    except psutil.NoSuchProcess:
        logging.info("Process already exited")
    except psutil.TimeoutExpired:
        logging.error("Process did not terminate in time, forcing kill")
        proc.kill()


def kill_vm(vm_name):
    run_subprocess(f'"{LDPLAYER_PATH}" quit --name {vm_name}')

# --- Main Logic ---
def main(args):
    current_section, logic_to_run, process_max_life = get_running_parameters(args)

    vm_name = instanceConfig.get(current_section, "vm_name")
    account = instanceConfig.get(current_section, "account")
    adb_port = instanceConfig.get(current_section, "adb_port")

    logging.info(f"Launching VM: {vm_name} | Account: {account} | Port: {adb_port}")
    logging.info(f"Start time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    # Insert run log into DB
    with sqlite3.connect(DB_PATH) as con:
        con.execute("""
            INSERT INTO RunLog
            VALUES (NULL, ?, ?, ?, ?, ?)
        """, (
            vm_name,
            account,
            logic_to_run,
            datetime.today().strftime("%Y-%m-%d %H:%M:%S"),
            int(time.time()),
        ))
        con.commit()

    try:
        # Close previous client if running
        kill_vm(vm_name)
        time.sleep(2)

        # Launch new client
        proc = run_subprocess(f'"{LDPLAYER_PATH}" launchex --name {vm_name} --packagename com.tap4fun.odin.kingdomguard')

        logging.debug(f"Started emulator with PID {proc.pid}")
        time.sleep(15)

        kg = KG(f"127.0.0.1:{adb_port}", config.adb_path, debug_mode=config.debug)

        # Set timeout timers
        if logic_to_run == "main":
            Timer(process_max_life, kill_process, [proc.pid]).start()
            kg.main_enter_point()
        elif logic_to_run == "rally":
            Timer(process_max_life, kill_process, [proc.pid]).start()
            kg.rally_enter_point()
        elif logic_to_run == "dev":
            kg.dev_enter_point()
        elif logic_to_run == "rally_exclusively":
            Timer(process_max_life, kill_process, [proc.pid]).start()
            kg.rally_exclusively_enter_point()

    except Exception as e:
        logging.error(f"Unexpected error: {e}")
        logging.error(traceback.format_exc())
    finally:
        run_subprocess(f'"{LDPLAYER_PATH}" quit --name {vm_name}')
        time.sleep(2)

        logging.info(f"Logic {logic_to_run} finished")

        if proc and proc.poll() is None:  # Still running
            proc.terminate()
            try:
                proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                logging.warning("Process did not exit gracefully, forcing kill")
                proc.kill()


if __name__ == "__main__":
    main(sys.argv)