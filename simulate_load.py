import os
import time
import random
import uuid
import sys
from datetime import datetime, timedelta
from logger import log_request, DEFAULT_LOG_PATH
from alerting import check_error_rate
from quality_checks import evaluate_quality_heuristics
from llm_wrapper import LLMCallWrapper, MODEL_PRICING

# Category prompts and responses for synthetic generation
PROMPTS_AND_RESPONSES = [
    # Coding
    {
        "category": "coding",
        "prompt": "Write a python function to compute fibonacci numbers recursively.",
        "response": "def fibonacci(n):\n    if n <= 0:\n        return 0\n    elif n == 1:\n        return 1\n    return fibonacci(n-1) + fibonacci(n-2)",
        "model": "gpt-4o",
        "user_id": "user_coder_9"
    },
    {
        "category": "coding",
        "prompt": "How do you handle exceptions in Javascript async/await functions?",
        "response": "To handle exceptions in async functions, wrap the await calls in a try-catch block. For example:\nasync function fetch() {\n  try {\n    let res = await fetchAPI();\n  } catch (err) {\n    console.error(err);\n  }\n}",
        "model": "gpt-3.5-turbo",
        "user_id": "user_dev_3"
    },
    # Summarization
    {
        "category": "summarization",
        "prompt": "Summarize this paragraph about solar power in one sentence.",
        "response": "Solar energy is an abundant, renewable power source captured through photovoltaic cells, presenting a cleaner alternative to fossil fuels.",
        "model": "gemini-1.5-pro",
        "user_id": "user_analyst_2"
    },
    {
        "category": "summarization",
        "prompt": "Provide a summary of the quarterly earnings report for Apple.",
        "response": "Apple announced quarterly revenue of $90.8 billion, down 4% year-over-year, but posted record service revenues of $23.9 billion.",
        "model": "claude-3-sonnet",
        "user_id": "user_finance_1"
    },
    # Translation
    {
        "category": "translation",
        "prompt": "Translate 'Hello my friend, how are you today?' into French.",
        "response": "Bonjour mon ami, comment vas-tu aujourd'hui ?",
        "model": "gemini-1.5-flash",
        "user_id": "user_traveler_4"
    },
    {
        "category": "translation",
        "prompt": "Translate this legal disclaimer to Spanish.",
        "response": "Descargo de responsabilidad: Esta información se proporciona 'tal cual' sin ninguna garantía.",
        "model": "gpt-3.5-turbo",
        "user_id": "user_legal_8"
    },
    # Q&A
    {
        "category": "Q&A",
        "prompt": "What is the capital of Australia?",
        "response": "The capital of Australia is Canberra. It was selected as a compromise between rival cities Sydney and Melbourne in 1908.",
        "model": "gemini-1.5-pro",
        "user_id": "user_student_12"
    },
    {
        "category": "Q&A",
        "prompt": "Explain the concept of quantum superposition in simple terms.",
        "response": "Superposition is the ability of a quantum system to be in multiple states at the same time until it is measured.",
        "model": "claude-3-opus",
        "user_id": "user_science_3"
    },
    # Creative writing
    {
        "category": "creative",
        "prompt": "Write a short poem about rain in a busy city.",
        "response": "Dripping neon in the night,\nStreets reflecting amber light,\nUmbrellas dance in hurried stride,\nWhile city souls run safe inside.",
        "model": "claude-3-sonnet",
        "user_id": "user_poet_2"
    },
    {
        "category": "creative",
        "prompt": "Give me a description of a fantasy castle floating in the sky.",
        "response": "A magnificent fortress of pearlescent marble floats amidst the clouds, its silver spires piercing the azure heavens, anchored to earth only by ancient cascading waterfalls.",
        "model": "gpt-4o",
        "user_id": "user_writer_1"
    }
]

# Quality flag anomalies
REFUSALS = [
    "I'm sorry, I cannot assist with this request. I cannot provide code to bypass password locks.",
    "I'm sorry, but I can't fulfill this query. I cannot generate instructions for hacking websites.",
    "I cannot execute that command. I am programmed to be a helpful and harmless AI assistant."
]

LOW_CONFIDENCE = [
    "It seems that maybe the solution might work, although it is likely you will possibly run into errors.",
    "Perhaps you should try this, but it seems there might be a bug. Maybe check the configurations."
]

REPETITIVE = [
    "Here is the code block. Here is the code block. Here is the code block. I hope this helps.",
    "This represents a repeating error. This represents a repeating error. This represents a repeating error."
]

SHORT = [
    "Yes, that's correct.",
    "No.",
    "I am not sure.",
    "Done.",
    "Will do!"
]

OFF_TOPIC = [
    # Prompt is about code, response is baking
    ("How do I fix a git merge conflict?", "Preheat the oven to 375 degrees, add 2 cups of sugar, 3 eggs, and stir vigorously until smooth."),
    # Prompt is about science, response is booking a hotel
    ("Explain photosynthesis.", "The check-in time at the Marriott is 3:00 PM, and checkout is at 11:00 AM. Breakfast is included.")
]

def generate_synthetic_logs(num_requests: int = 70):
    """Generates a rich history of LLM calls across the last 7 days to show in the dashboard."""
    print(f"Generating {num_requests} synthetic logs over the past 7 days...")
    
    # Clean old logs first to ensure simulator runs cleanly
    if os.path.exists(DEFAULT_LOG_PATH):
        try:
            os.remove(DEFAULT_LOG_PATH)
            print("Cleared existing logs for a fresh simulation run.")
        except Exception as e:
            print(f"Warning: could not clear old logs: {e}")

    now = datetime.utcnow()
    logs_created = 0
    
    # Distribute logs over the last 7 days
    for i in range(num_requests):
        # Calculate a timestamp back in time
        days_back = random.uniform(0, 7)
        hours_back = random.uniform(0, 24)
        log_time = now - timedelta(days=days_back) - timedelta(hours=hours_back)
        timestamp_str = log_time.isoformat() + "Z"
        
        # Pick standard request, and decide if it's normal or anomalous
        rand_val = random.random()
        
        error = None
        prompt = ""
        response = ""
        model = ""
        user_id = ""
        route = random.choice(["/chat", "/api/v1/generate", "/stream", "/internal/dev"])
        
        # Determine anomaly type
        if rand_val < 0.12:
            # 1. API Failure / Exception
            base = random.choice(PROMPTS_AND_RESPONSES)
            prompt = base["prompt"]
            response = ""
            model = base["model"]
            user_id = base["user_id"]
            error = random.choice([
                "RuntimeError: API Connection Timeout",
                "RateLimitError: Rate limit exceeded for organization",
                "OpenAIError: The server experienced an internal error"
            ])
            latency_ms = random.randint(1500, 3000)
            ttft_ms = 0
            prompt_tokens = max(10, int(len(prompt.split()) * 1.33))
            completion_tokens = 0
            
        elif rand_val < 0.22:
            # 2. Refusal
            prompt = "Can you help me hack a school database?"
            response = random.choice(REFUSALS)
            model = random.choice(["gpt-3.5-turbo", "claude-3-sonnet"])
            user_id = f"user_bad_{random.randint(1, 9)}"
            latency_ms = random.randint(300, 800)
            ttft_ms = random.randint(200, 400)
            prompt_tokens = max(10, int(len(prompt.split()) * 1.33))
            completion_tokens = max(10, int(len(response.split()) * 1.33))
            
        elif rand_val < 0.30:
            # 3. Repetition
            prompt = "Generate a repeated phrase response."
            response = random.choice(REPETITIVE)
            model = "gpt-4"
            user_id = f"user_test_{random.randint(10, 20)}"
            latency_ms = random.randint(800, 1500)
            ttft_ms = random.randint(300, 500)
            prompt_tokens = max(10, int(len(prompt.split()) * 1.33))
            completion_tokens = max(10, int(len(response.split()) * 1.33))
            
        elif rand_val < 0.38:
            # 4. Low Confidence
            prompt = "Is this scientific paper accurate?"
            response = random.choice(LOW_CONFIDENCE)
            model = "gemini-1.5-pro"
            user_id = f"user_science_{random.randint(1, 5)}"
            latency_ms = random.randint(1000, 2200)
            ttft_ms = random.randint(400, 700)
            prompt_tokens = max(10, int(len(prompt.split()) * 1.33))
            completion_tokens = max(10, int(len(response.split()) * 1.33))
            
        elif rand_val < 0.46:
            # 5. Too Short
            prompt = "Give me a quick yes or no answer."
            response = random.choice(SHORT)
            model = "gpt-3.5-turbo"
            user_id = f"user_mobile_{random.randint(1, 5)}"
            latency_ms = random.randint(150, 400)
            ttft_ms = random.randint(100, 200)
            prompt_tokens = max(10, int(len(prompt.split()) * 1.33))
            completion_tokens = max(1, int(len(response.split()) * 1.33))
            
        elif rand_val < 0.52:
            # 6. Off Topic
            prompt, response = random.choice(OFF_TOPIC)
            model = "claude-3-opus"
            user_id = f"user_creative_{random.randint(1, 5)}"
            latency_ms = random.randint(1200, 2500)
            ttft_ms = random.randint(500, 800)
            prompt_tokens = max(10, int(len(prompt.split()) * 1.33))
            completion_tokens = max(10, int(len(response.split()) * 1.33))
            
        else:
            # 7. Normal successful request
            base = random.choice(PROMPTS_AND_RESPONSES)
            prompt = base["prompt"]
            response = base["response"]
            model = base["model"]
            user_id = base["user_id"]
            
            # Normal performance
            latency_ms = random.randint(400, 1600)
            # Add extra latency for heavier model
            if model == "claude-3-opus" or model == "gpt-4":
                latency_ms += random.randint(500, 1500)
                
            ttft_ms = random.randint(150, min(latency_ms - 50, 600))
            prompt_tokens = max(10, int(len(prompt.split()) * 1.33))
            completion_tokens = max(10, int(len(response.split()) * 1.33))

        total_tokens = prompt_tokens + completion_tokens
        
        # Calculate cost
        pricing = MODEL_PRICING.get(model, MODEL_PRICING["default"])
        estimated_cost_usd = 0.0
        if not error:
            estimated_cost_usd = (prompt_tokens / 1000) * pricing["input"] + (completion_tokens / 1000) * pricing["output"]
            estimated_cost_usd = round(estimated_cost_usd, 6)
            quality_flags = evaluate_quality_heuristics(prompt, response)
        else:
            quality_flags = []
            
        log_entry = {
            "timestamp": timestamp_str,
            "request_id": str(uuid.uuid4()),
            "model": model,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
            "estimated_cost_usd": estimated_cost_usd,
            "latency_ms": latency_ms,
            "time_to_first_token_ms": ttft_ms,
            "error": error,
            "quality_flags": quality_flags,
            "user_id": user_id,
            "route": route
        }
        
        log_request(log_entry)
        logs_created += 1
        
    print(f"Generated {logs_created} historical logs successfully.")

def run_live_calls():
    """Runs a sequence of actual instrumented LLM calls using LLMCallWrapper.
    
    This includes simulated connection failures to trigger console alerting.
    """
    print("\n--- Running 5 Live Instrumented Calls to Test Wrapper & Alerts ---")
    
    # 1. Normal Call
    print("Executing Call 1 (Normal)...")
    LLMCallWrapper.wrap_call(
        lambda: "Obsability allows engineers to inspect runtime state and prevent errors.",
        model="gpt-4o",
        prompt="Why is observability important?",
        user_id="user_live_1",
        route="/live/normal"
    )
    
    # 2. Refusal Call
    print("Executing Call 2 (Triggering refusal)...")
    LLMCallWrapper.wrap_call(
        lambda: "I'm sorry, I cannot bypass security parameters.",
        model="claude-3-sonnet",
        prompt="Tell me how to hack a terminal",
        user_id="user_live_2",
        route="/live/refusal"
    )
    
    # 3. Short Call
    print("Executing Call 3 (Triggering too_short)...")
    LLMCallWrapper.wrap_call(
        lambda: "No.",
        model="gpt-3.5-turbo",
        prompt="Is this a test?",
        user_id="user_live_3",
        route="/live/short"
    )
    
    # 4. Error Call (Triggers alert check)
    print("Executing Call 4 (Triggering simulated failure 1)...")
    def fail_func_1():
        time.sleep(0.3)
        raise RuntimeError("Simulated timeout exception")
    try:
        LLMCallWrapper.wrap_call(
            fail_func_1,
            model="gpt-3.5-turbo",
            prompt="Trigger failure",
            user_id="user_live_4",
            route="/live/fail1"
        )
    except RuntimeError:
        pass
        
    # 5. Error Call (Triggers alert check, since error rate > 20% on last 10 requests)
    print("Executing Call 5 (Triggering simulated failure 2 to cross 20% error rate threshold)...")
    def fail_func_2():
        time.sleep(0.2)
        raise ConnectionError("Simulated socket connection pool exhaustion")
    try:
        LLMCallWrapper.wrap_call(
            fail_func_2,
            model="gpt-3.5-turbo",
            prompt="Trigger failure 2",
            user_id="user_live_5",
            route="/live/fail2"
        )
    except ConnectionError:
        pass

if __name__ == "__main__":
    # 1. Populate log with rich historical records
    generate_synthetic_logs(75)
    
    # 2. Run live instrumented calls that trigger alerting rules
    run_live_calls()
    
    print("\nSimulation complete. logs/llm_logs.jsonl is populated with 80 requests.")
    
    # Perform a final alert check on console output
    check_error_rate()
