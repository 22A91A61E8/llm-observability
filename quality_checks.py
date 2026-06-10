import re
import logging
from typing import List

# Setup local logger for quality checks
logger = logging.getLogger("quality_checks")
logger.setLevel(logging.INFO)

# Global lazy-loaded SentenceTransformer model
_model = None
_model_failed = False

def get_semantic_model():
    """Lazily loads the sentence-transformers model to optimize startup time."""
    global _model, _model_failed
    if _model is not None:
        return _model
    if _model_failed:
        return None
    
    try:
        from sentence_transformers import SentenceTransformer
        # Use a lightweight, fast model
        _model = SentenceTransformer('all-MiniLM-L6-v2')
        logger.info("Successfully loaded sentence-transformers model (all-MiniLM-L6-v2)")
        return _model
    except Exception as e:
        logger.warning(f"Could not load sentence-transformers: {e}. Falling back to TF-IDF cosine similarity.")
        _model_failed = True
        return None

def fallback_cosine_similarity(text1: str, text2: str) -> float:
    """Fallback cosine similarity based on term frequency overlap."""
    def get_words(text: str) -> List[str]:
        return re.findall(r'\w+', text.lower())
    
    words1 = get_words(text1)
    words2 = get_words(text2)
    
    if not words1 or not words2:
        return 0.0
    
    # Create vocabulary
    vocab = set(words1) | set(words2)
    
    # Term frequency vectors
    v1 = {w: words1.count(w) for w in vocab}
    v2 = {w: words2.count(w) for w in vocab}
    
    dot_product = sum(v1[w] * v2[w] for w in vocab)
    magnitude1 = sum(v1[w] ** 2 for w in vocab) ** 0.5
    magnitude2 = sum(v2[w] ** 2 for w in vocab) ** 0.5
    
    if magnitude1 == 0 or magnitude2 == 0:
        return 0.0
    return dot_product / (magnitude1 * magnitude2)

def check_too_short(response: str) -> bool:
    """Flag when response_word_count < 20."""
    words = response.strip().split()
    return len(words) < 20

def check_refusal(response: str) -> bool:
    """Flag when response contains common refusal phrases."""
    refusals = ["i cannot", "i'm sorry", "i can't", "sorry, i", "as an ai"]
    text_lower = response.lower()
    return any(phrase in text_lower for phrase in refusals)

def check_repetition(response: str) -> bool:
    """Flag when the same sentence appears >= 3 times."""
    # Split by standard sentence delimiters (. ! ?)
    # Filter out empty or extremely short sentence segments
    sentences = [s.strip() for s in re.split(r'[.!?]+', response) if len(s.strip().split()) >= 3]
    
    sentence_counts = {}
    for s in sentences:
        s_norm = re.sub(r'\s+', ' ', s.lower())
        sentence_counts[s_norm] = sentence_counts.get(s_norm, 0) + 1
        if sentence_counts[s_norm] >= 3:
            return True
    return False

def check_low_confidence(response: str) -> bool:
    """Flag when response contains low confidence phrases."""
    low_conf_words = ["might", "maybe", "possibly", "it seems", "likely"]
    text_lower = response.lower()
    
    # We look for word boundaries to avoid false positives (e.g., "unlikely" vs "likely")
    for word in low_conf_words:
        pattern = rf"\b{re.escape(word)}\b"
        if re.search(pattern, text_lower):
            return True
    return False

def check_off_topic(prompt: str, response: str, threshold: float = 0.35) -> bool:
    """Flag if prompt and response semantic similarity is below threshold."""
    if not prompt.strip() or not response.strip():
        return True
        
    model = get_semantic_model()
    if model:
        try:
            # Encode sentences to get embeddings
            embeddings = model.encode([prompt, response], convert_to_tensor=True)
            from sentence_transformers import util
            similarity = util.cos_sim(embeddings[0], embeddings[1]).item()
            return similarity < threshold
        except Exception as e:
            logger.warning(f"Error computing semantic similarity: {e}. Using fallback.")
            
    # Fallback if model failed or errored out
    # Word-overlap fallback has a lower default threshold since it is less sophisticated
    fallback_threshold = 0.12
    sim = fallback_cosine_similarity(prompt, response)
    return sim < fallback_threshold

def evaluate_quality_heuristics(prompt: str, response: str) -> List[str]:
    """Runs all quality checks and returns list of triggered quality flags."""
    flags = []
    if not response:
        return ["empty_response"]
        
    if check_too_short(response):
        flags.append("too_short")
    if check_refusal(response):
        flags.append("refusal")
    if check_repetition(response):
        flags.append("repetition")
    if check_low_confidence(response):
        flags.append("low_confidence")
    if check_off_topic(prompt, response):
        flags.append("off_topic")
        
    return flags
