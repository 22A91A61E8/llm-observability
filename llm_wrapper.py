import time
import uuid
import sys
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Union, Generator

from logger import log_request
from quality_checks import evaluate_quality_heuristics
from alerting import check_error_rate

# Model pricing rates per 1,000 tokens
MODEL_PRICING = {
    "gpt-4o": {"input": 0.005, "output": 0.015},
    "gpt-4": {"input": 0.03, "output": 0.06},
    "gpt-3.5-turbo": {"input": 0.0015, "output": 0.002},
    "claude-3-opus": {"input": 0.015, "output": 0.075},
    "claude-3-sonnet": {"input": 0.003, "output": 0.015},
    "gemini-1.5-pro": {"input": 0.0035, "output": 0.0105},
    "gemini-1.5-flash": {"input": 0.00035, "output": 0.00105},
    "default": {"input": 0.002, "output": 0.002}
}

class LLMCallWrapper:
    """Instrumentation wrapper for LLM requests.
    
    Provides context manager and callable wrapper patterns to automatically
    capture latency, token usage, cost, errors, and quality heuristics.
    Supports both streaming (generators) and non-streaming calls.
    """
    
    def __init__(
        self,
        model: str,
        prompt: str,
        user_id: str = "anonymous",
        route: str = "/default",
        log_file_path: Optional[str] = None
    ):
        self.model = model
        self.prompt = prompt
        self.user_id = user_id
        self.route = route
        self.log_file_path = log_file_path
        
        # Initializing trace fields
        self.request_id = str(uuid.uuid4())
        self.timestamp = datetime.utcnow().isoformat() + "Z"
        
        # Performance metrics
        self.start_time = 0.0
        self.time_to_first_token_ms = 0
        self.latency_ms = 0
        
        # Token metrics
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.total_tokens = 0
        self.estimated_cost_usd = 0.0
        
        # Response status and quality flags
        self.error: Optional[str] = None
        self.quality_flags: List[str] = []
        self.response_text: str = ""
        
    def __enter__(self):
        """Starts the timer for the LLM request."""
        self.start_time = time.time()
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Handles exceptions if they occur, computes metrics, and logs the request."""
        if exc_type is not None:
            self.error = f"{exc_type.__name__}: {str(exc_val)}"
            # Calculate latency in case of error
            self.latency_ms = int((time.time() - self.start_time) * 1000)
            self._finalize_and_log()
        return False  # Propagate the exception if any
        
    def set_response(self, response_text: str, prompt_tokens: int = 0, completion_tokens: int = 0):
        """Sets response details for non-streaming calls.
        
        Args:
            response_text: The string response from the LLM.
            prompt_tokens: Optional explicit prompt token count.
            completion_tokens: Optional explicit completion token count.
        """
        self.response_text = response_text
        self.latency_ms = int((time.time() - self.start_time) * 1000)
        
        # Since it's non-streaming, TTFT is essentially the latency
        self.time_to_first_token_ms = self.latency_ms
        
        # Estimate or count tokens
        self._set_token_metrics(response_text, prompt_tokens, completion_tokens)
        self._finalize_and_log()

    def wrap_generator(self, generator: Generator[str, None, None]) -> Generator[str, None, None]:
        """Wraps a streaming response generator to capture time-to-first-token and rebuild response.
        
        Args:
            generator: The raw response stream.
            
        Yields:
            str: Chunks of the LLM response.
        """
        self.start_time = time.time()
        first_token_received = False
        rebuilt_response = []
        
        try:
            for chunk in generator:
                if not first_token_received:
                    # Capture time to first token
                    self.time_to_first_token_ms = int((time.time() - self.start_time) * 1000)
                    first_token_received = True
                
                rebuilt_response.append(chunk)
                yield chunk
                
            self.latency_ms = int((time.time() - self.start_time) * 1000)
            self.response_text = "".join(rebuilt_response)
            self._set_token_metrics(self.response_text)
            self._finalize_and_log()
            
        except Exception as e:
            self.error = f"StreamError: {str(e)}"
            self.latency_ms = int((time.time() - self.start_time) * 1000)
            self._finalize_and_log()
            raise e

    def _set_token_metrics(self, response_text: str, p_tok: int = 0, c_tok: int = 0):
        """Estimates token counts if they aren't explicitly provided by the LLM client."""
        # 1 word ~ 1.33 tokens rule-of-thumb, or len(str) // 4
        if p_tok > 0:
            self.prompt_tokens = p_tok
        else:
            self.prompt_tokens = max(1, int(len(self.prompt.split()) * 1.33))
            
        if c_tok > 0:
            self.completion_tokens = c_tok
        else:
            self.completion_tokens = max(1, int(len(response_text.split()) * 1.33))
            
        self.total_tokens = self.prompt_tokens + self.completion_tokens
        self.estimated_cost_usd = self._calculate_cost()

    def _calculate_cost(self) -> float:
        """Calculates cost of the transaction based on token count and model pricing."""
        pricing = MODEL_PRICING.get(self.model, MODEL_PRICING["default"])
        input_price = pricing["input"]
        output_price = pricing["output"]
        
        # Formula: cost = (prompt_tokens / 1000) * input_price + (completion_tokens / 1000) * output_price
        cost = (self.prompt_tokens / 1000) * input_price + (self.completion_tokens / 1000) * output_price
        return round(cost, 6)

    def _finalize_and_log(self):
        """Evaluates quality metrics, creates log entry, writes to log file, and checks alert rates."""
        # Run quality heuristics on successful responses
        if not self.error:
            self.quality_flags = evaluate_quality_heuristics(self.prompt, self.response_text)
        else:
            self.quality_flags = []
            
        # Build JSON schema
        log_entry = {
            "timestamp": self.timestamp,
            "request_id": self.request_id,
            "model": self.model,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
            "estimated_cost_usd": self.estimated_cost_usd,
            "latency_ms": self.latency_ms,
            "time_to_first_token_ms": self.time_to_first_token_ms,
            "error": self.error,
            "quality_flags": self.quality_flags,
            "user_id": self.user_id,
            "route": self.route
        }
        
        # Write to log file (thread & exception safe)
        if self.log_file_path:
            log_request(log_entry, log_file_path=self.log_file_path)
        else:
            log_request(log_entry)
            
        # Check alerts
        if self.log_file_path:
            check_error_rate(log_file_path=self.log_file_path)
        else:
            check_error_rate()

    @classmethod
    def wrap_call(
        cls,
        callable_func: Callable[..., Any],
        model: str,
        prompt: str,
        user_id: str = "anonymous",
        route: str = "/default",
        log_file_path: Optional[str] = None,
        *args: Any,
        **kwargs: Any
    ) -> Any:
        """Executes a callable (simulated LLM function) wrapped with full telemetry."""
        wrapper = cls(model=model, prompt=prompt, user_id=user_id, route=route, log_file_path=log_file_path)
        with wrapper:
            result = callable_func(*args, **kwargs)
            
            # Check if output is a generator (streaming response)
            if isinstance(result, Generator):
                return wrapper.wrap_generator(result)
            
            # Check if result is standard dictionary containing tokens or plain text
            if isinstance(result, dict) and "choices" in result:
                text = result["choices"][0]["text"]
                p_tok = result.get("usage", {}).get("prompt_tokens", 0)
                c_tok = result.get("usage", {}).get("completion_tokens", 0)
                wrapper.set_response(text, p_tok, c_tok)
            else:
                text = str(result)
                wrapper.set_response(text)
                
            return result
