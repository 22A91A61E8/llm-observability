import os
import json
import sys
import threading
from typing import Dict, Any

# Thread safety lock for writing to file
_log_lock = threading.Lock()

# Default log file path relative to this file
DEFAULT_LOG_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), 
    "logs", 
    "llm_logs.jsonl"
)

def log_request(log_data: Dict[str, Any], log_file_path: str = DEFAULT_LOG_PATH) -> bool:
    """Logs a single request/response dictionary to a JSON Lines file.
    
    This function is thread-safe and exception-safe. If logging fails, 
    the exception is printed to stderr and False is returned, preventing 
    the caller application from crashing.
    
    Args:
        log_data: A dictionary containing metrics and trace data for the request.
        log_file_path: File path to the JSONL log file.
        
    Returns:
        bool: True if writing succeeded, False otherwise.
    """
    try:
        # Ensure log folder exists
        log_dir = os.path.dirname(os.path.abspath(log_file_path))
        if not os.path.exists(log_dir):
            os.makedirs(log_dir, exist_ok=True)
            
        # Serialize log data to single line JSON
        log_line = json.dumps(log_data) + "\n"
        
        # Thread-safe write
        with _log_lock:
            with open(log_file_path, "a", encoding="utf-8") as f:
                f.write(log_line)
                
        return True
    except Exception as e:
        # Print error to stderr to avoid raising exceptions in the parent application
        print(f"[LLM Observability Logger Error]: Failed to log request details. Error: {e}", file=sys.stderr)
        return False
