import psutil
import os
import sys

def enforce_singleton():
    """
    Kills any other running instances of 'streamlit run app.py' to prevent
    VRAM saturation and database file locks.
    """
    current_pid = os.getpid()
    try:
        parent_pid = psutil.Process(current_pid).ppid()
    except:
        parent_pid = None
        
    killed_count = 0
    
    print(f"[Guard] Checking for zombie processes (Current PID: {current_pid}, Parent: {parent_pid})...")
    
    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            # Skip self and parent (Streamlit Server)
            if proc.info['pid'] == current_pid or proc.info['pid'] == parent_pid:
                continue

            # We are looking for python processes running streamlit
            if proc.info['name'] and 'python' in proc.info['name'].lower():
                cmdline = proc.info['cmdline']
                if cmdline and ('streamlit' in str(cmdline) or 'streamlit' in cmdline[0]):
                    # Check if it's running app.py
                    if any('app.py' in arg for arg in cmdline):
                        print(f"[Guard] Killing zombie process {proc.info['pid']}...")
                        proc.terminate()
                        killed_count += 1
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            pass

    if killed_count > 0:
        print(f"[Guard] Terminated {killed_count} rival instances. The GPU is yours.")
    else:
        print("[Guard] No zombies found. Clean start.")
