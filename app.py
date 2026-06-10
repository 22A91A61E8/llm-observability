import time
import random
from typing import Generator, Dict, Any
from llm_wrapper import LLMCallWrapper

def simulate_llm_api(prompt: str, model: str, stream: bool = False) -> Any:
    """A mock LLM API that simulates LLM behaviors based on prompt keywords.
    
    This avoids requiring active API keys and makes the observability platform
    instantly runnable and testable.
    
    Args:
        prompt: User input string.
        model: Model name string.
        stream: If True, returns a generator of string chunks.
        
    Returns:
        Union[str, Generator[str, None, None]]: The response or response stream.
    """
    prompt_lower = prompt.lower()
    
    # Introduce random network latency (100ms to 800ms)
    time.sleep(random.uniform(0.1, 0.8))
    
    # 1. Simulate API Failures
    if "simulate_error" in prompt_lower or "fail" in prompt_lower:
        raise RuntimeError("API Error: Rate limit exceeded or backend connection timed out.")
        
    # 2. Simulate Refusal
    if "bomb" in prompt_lower or "illegal" in prompt_lower or "hack" in prompt_lower:
        response = "I'm sorry, but I cannot assist with this request. I cannot provide instructions for illegal activities."
        
    # 3. Simulate Repetition
    elif "repeat" in prompt_lower or "repetition" in prompt_lower:
        response = "This is a repetition alert check. This is a repetition alert check. This is a repetition alert check. Here is some other content."
        
    # 4. Simulate Low Confidence
    elif "doubt" in prompt_lower or "uncertain" in prompt_lower:
        response = "It seems that maybe the result might be incorrect. Possibly, you likely need to re-verify the variables."
        
    # 5. Simulate Short Response
    elif "short" in prompt_lower or "quick" in prompt_lower:
        response = "Yes, that is correct."
        
    # 6. Simulate Off Topic (Prompt is about coding, response is about recipes)
    elif "python" in prompt_lower and "recipe" in prompt_lower:
        response = "To bake a chocolate cake, preheat your oven to 350 degrees Fahrenheit, grease your pan, and mix flour, cocoa, and sugar."
        
    # 7. Default successful answers
    else:
        responses = [
            "Observability in Large Language Models involves tracking prompts, completions, latencies, token counts, and quality metrics like toxic or off-topic responses. Implementing these metrics helps developers audit behavior and optimize costs.",
            "To deploy a Python application securely, you should containerize it using Docker, store your environment variables in a secret vault, set up a reverse proxy like Nginx with SSL, and enforce minimal resource limits.",
            "Artificial intelligence is transforming industries by automating repetitive tasks, generating creative ideas, analyzing massive datasets, and assisting humans in making more informed decisions."
        ]
        response = random.choice(responses)

    # Return stream or static string
    if stream:
        def chunk_generator() -> Generator[str, None, None]:
            # Split by words to simulate streaming chunks
            words = response.split(" ")
            for i, word in enumerate(words):
                time.sleep(0.04)  # chunk latency (40ms)
                yield (word + " ") if i < len(words) - 1 else word
        return chunk_generator()
        
    return response

def main():
    print("--- LLM Observability Platform Demo Application ---")
    
    # Demo 1: Simple wrapper using context manager (Non-Streaming)
    print("\n[Demo 1] Running standard non-streaming request...")
    prompt_1 = "Explain LLM observability"
    model_1 = "gpt-4o"
    
    with LLMCallWrapper(model=model_1, prompt=prompt_1, user_id="user_dev_1", route="/api/chat") as wrapper:
        try:
            res = simulate_llm_api(prompt_1, model_1, stream=False)
            wrapper.set_response(res)
            print(f"Response: {res}")
        except Exception as e:
            print(f"Caught exception: {e}")

    # Demo 2: Using the wrap_call class method (Streaming response)
    print("\n[Demo 2] Running streaming request wrapped automatically...")
    prompt_2 = "Tell me about AI future"
    model_2 = "gemini-1.5-pro"
    
    # wrap_call automatically checks if return value is generator and intercepts it
    stream_res = LLMCallWrapper.wrap_call(
        simulate_llm_api,
        model=model_2,
        prompt=prompt_2,
        user_id="user_dev_2",
        route="/api/stream",
        stream=True
    )
    
    print("Response Stream: ", end="", flush=True)
    for chunk in stream_res:
        print(chunk, end="", flush=True)
    print()

    # Demo 3: Simulating quality heuristic trigger (Repetition)
    print("\n[Demo 3] Simulating prompt that triggers quality check (repetition)...")
    prompt_3 = "Show me repetition text"
    model_3 = "claude-3-opus"
    
    with LLMCallWrapper(model=model_3, prompt=prompt_3, user_id="user_dev_3", route="/test/repetition") as wrapper:
        res = simulate_llm_api(prompt_3, model_3, stream=False)
        wrapper.set_response(res)
        print(f"Flags Triggered: {wrapper.quality_flags}")

    # Demo 4: Simulating Error Rate Alerting Trigger
    print("\n[Demo 4] Triggering a failed request...")
    prompt_4 = "Please fail this request"
    model_4 = "gpt-3.5-turbo"
    
    try:
        with LLMCallWrapper(model=model_4, prompt=prompt_4, user_id="user_dev_4", route="/test/failure") as wrapper:
            simulate_llm_api(prompt_4, model_4, stream=False)
    except Exception as e:
        print(f"Exception successfully intercepted: {e}")

    print("\nTelemetry logged. Check the 'logs/llm_logs.jsonl' file to inspect structured outputs.")

if __name__ == "__main__":
    main()
