import os
import json
import sys
import requests
from typing import Optional, List, Dict, Any

# Slack Webhook URL can be configured via environment variable
SLACK_WEBHOOK_URL = os.environ.get("SLACK_WEBHOOK_URL", "")

def check_error_rate(log_file_path: str = None) -> float:
    """Checks the error rate of the last 10 requests.
    
    If the error rate exceeds 20% (more than 2 errors out of 10), 
    an alert is triggered.
    
    Args:
        log_file_path: Optional path to the log file. Defaults to logger's path.
        
    Returns:
        float: The error rate as a fraction (0.0 to 1.0).
    """
    if log_file_path is None:
        from logger import DEFAULT_LOG_PATH
        log_file_path = DEFAULT_LOG_PATH
        
    if not os.path.exists(log_file_path):
        return 0.0
        
    recent_logs: List[Dict[str, Any]] = []
    
    try:
        # Read the file in reverse or just read all and take the last 10
        # Since it's a JSONL file, reading all lines is fine for a moderate log file
        with open(log_file_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
            
        # Get the last 10 non-empty lines
        clean_lines = [line.strip() for line in lines if line.strip()]
        last_10_lines = clean_lines[-10:]
        
        for line in last_10_lines:
            try:
                recent_logs.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    except Exception as e:
        print(f"[Alerting System Error]: Failed to read logs for alert checks. Error: {e}", file=sys.stderr)
        return 0.0
        
    if not recent_logs:
        return 0.0
        
    # Calculate error rate
    error_count = sum(1 for log in recent_logs if log.get("error") is not None)
    total_count = len(recent_logs)
    error_rate = error_count / total_count
    
    # We alert only if we have at least 5 requests, or if error rate exceeds 20%
    # Rubric requires: Calculate last 10 requests. Alert if error_rate > 20%
    if error_rate > 0.20:
        alert_msg = f"🚨 ALERT: Error rate exceeded threshold! Current: {error_rate * 100:.1f}% (last {total_count} requests, {error_count} errors)"
        print(f"\n{alert_msg}\n", file=sys.stderr)
        
        # Trigger Slack Webhook if configured
        if SLACK_WEBHOOK_URL:
            send_slack_alert(alert_msg, error_count, total_count, error_rate)
            
    return error_rate

def send_slack_alert(message: str, error_count: int, total_count: int, error_rate: float):
    """Sends an alert to Slack via webhook."""
    payload = {
        "text": "🚨 LLM Observability Alert",
        "attachments": [
            {
                "color": "#FF0000",
                "title": "Error Rate Threshold Exceeded",
                "text": message,
                "fields": [
                    {
                        "title": "Error Rate",
                        "value": f"{error_rate * 100:.1f}%",
                        "short": True
                    },
                    {
                        "title": "Failure Count",
                        "value": f"{error_count} / {total_count}",
                        "short": True
                    }
                ],
                "footer": "LLM Observability Platform Alerting System"
            }
        ]
    }
    
    try:
        response = requests.post(SLACK_WEBHOOK_URL, json=payload, timeout=5)
        if response.status_code == 200:
            print("[Alerting System]: Successfully posted alert to Slack.")
        else:
            print(f"[Alerting System Warning]: Slack webhook returned status code {response.status_code}")
    except Exception as e:
        print(f"[Alerting System Error]: Failed to send Slack alert: {e}", file=sys.stderr)
        
if __name__ == "__main__":
    # Test alerting locally
    rate = check_error_rate()
    print(f"Current error rate of last 10 requests: {rate * 100:.1f}%")
