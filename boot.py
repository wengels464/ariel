import os
import subprocess
import time
import sys

def kill_stale_instances():
    """
    Finds and kills Python processes that are running 'streamlit run app.py'.
    Uses WMIC on Windows for filtering command lines.
    """
    print("🧹 Scanning for stale Ariel instances...")
    try:
        # Check for processes invoking app.py
        # WMIC output format: ProcessId, CommandLine
        cmd = 'wmic process where "name=\'python.exe\' and commandline like \'%streamlit run app.py%\'" get ProcessId,CommandLine /format:csv'
        result = subprocess.run(cmd, capture_output=True, text=True, shell=True)
        
        lines = result.stdout.strip().splitlines()
        current_pid = os.getpid()
        killed_count = 0
        
        for line in lines:
            if not line.strip(): continue
            parts = line.split(',')
            if len(parts) < 2: continue
            
            # CSV Format: Node,CommandLine,ProcessId
            # But sometimes wmic varies. We look for the PID at the end usually or check headers.
            # Let's assume the last element is PID if it's numeric
            pid_cand = parts[-1].strip()
            
            if pid_cand.isdigit():
                pid = int(pid_cand)
                if pid != current_pid:
                    print(f"   🔫 Killing PID {pid}...")
                    subprocess.run(f"taskkill /F /PID {pid}", shell=True, capture_output=True)
                    killed_count += 1
        
        if killed_count == 0:
            print("   ✅ No stale instances found.")
        else:
            print(f"   ✅ Cleaned up {killed_count} instance(s).")
            # Wait a moment for ports to free up
            time.sleep(2)
            
    except Exception as e:
        print(f"   ⚠️ Warning: Could not run cleanup: {e}")

def main():
    kill_stale_instances()
    
    # Check for Model
    model_path = "d:/Desktop/ariel/models/mistral-7b-instruct-v0.2.Q4_K_M.gguf"
    if not os.path.exists(model_path):
        print("⚠️ Model not found (or deleted). Starting download...")
        subprocess.run([sys.executable, "download_models.py"])
    
    print("🚀 Launching Ariel (Headless)...")
    print("   Access at: http://localhost:8501")
    
    # Run Streamlit
    # We use separate process so this boot script can exit (or stay if we want to monitor)
    # Using sys.executable ensures we use the same venv
    cmd = [sys.executable, "-m", "streamlit", "run", "app.py", "--server.headless", "true", "--server.port", "8501"]
    
    try:
        subprocess.run(cmd)
    except KeyboardInterrupt:
        print("\n🛑 Ariel stopped.")

if __name__ == "__main__":
    main()
