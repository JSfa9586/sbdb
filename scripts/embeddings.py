"""
Hybrid Embedding System for Knowledge Manager
Supports both OpenAI API and local embedding models
Auto-detects language and selects optimal model:
- Korean-only text → KR-SBERT (free, best Korean performance)
- Mixed/English text → OpenAI or multilingual model
"""

import os
import sys
import re
from typing import List, Optional, Tuple
import numpy as np
from dotenv import load_dotenv

# Load environment variables
load_dotenv(os.path.join(os.path.dirname(__file__), '..', 'config', '.env'))

# Configuration
EMBEDDING_TYPE = os.getenv("EMBEDDING_TYPE", "openai")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_EMBEDDING_MODEL = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
LOCAL_EMBEDDING_MODEL = os.getenv("LOCAL_EMBEDDING_MODEL", "intfloat/multilingual-e5-large")
LOCAL_EMBEDDING_DEVICE = os.getenv("LOCAL_EMBEDDING_DEVICE", "cpu")

# Korean-specific model (auto-selected for Korean-only text)
KOREAN_EMBEDDING_MODEL = os.getenv("KOREAN_EMBEDDING_MODEL", "snunlp/KR-SBERT-V40K-klueNLI-augSTS")
AUTO_DETECT_LANGUAGE = os.getenv("AUTO_DETECT_LANGUAGE", "true").lower() == "true"
KOREAN_THRESHOLD = float(os.getenv("KOREAN_THRESHOLD", "0.85"))  # 85% Korean characters

# Lazy-load models to save memory
_openai_client = None
_local_model = None
_korean_model = None


def get_openai_client():
    """Lazy-load OpenAI client"""
    global _openai_client
    if _openai_client is None:
        try:
            from openai import OpenAI
            if not OPENAI_API_KEY:
                raise ValueError("OPENAI_API_KEY not found in environment variables")
            _openai_client = OpenAI(api_key=OPENAI_API_KEY)
        except ImportError:
            raise ImportError(
                "OpenAI library not installed. "
                "Install with: pip install openai"
            )
    return _openai_client


def get_local_model():
    """Lazy-load local embedding model"""
    global _local_model
    if _local_model is None:
        try:
            from sentence_transformers import SentenceTransformer
            print(f"Loading local embedding model: {LOCAL_EMBEDDING_MODEL}")
            print("This may take a while on first run (downloading ~1-2GB)...")
            _local_model = SentenceTransformer(LOCAL_EMBEDDING_MODEL, device=LOCAL_EMBEDDING_DEVICE)
            print("Model loaded successfully!")
        except ImportError:
            raise ImportError(
                "sentence-transformers library not installed. "
                "Install with: pip install sentence-transformers"
            )
    return _local_model


def get_korean_model():
    """Lazy-load Korean-specific embedding model"""
    global _korean_model
    if _korean_model is None:
        try:
            from sentence_transformers import SentenceTransformer
            print(f"Loading Korean embedding model: {KOREAN_EMBEDDING_MODEL}")
            print("This may take a while on first run (downloading ~440MB)...")
            _korean_model = SentenceTransformer(KOREAN_EMBEDDING_MODEL, device=LOCAL_EMBEDDING_DEVICE)
            print("Korean model loaded successfully!")
        except ImportError:
            raise ImportError(
                "sentence-transformers library not installed. "
                "Install with: pip install sentence-transformers"
            )
    return _korean_model


def detect_korean_ratio(text: str) -> float:
    """
    Calculate the ratio of Korean characters in text

    Args:
        text: Input text

    Returns:
        Ratio of Korean characters (0.0 to 1.0)
    """
    if not text:
        return 0.0

    # Count Korean characters (가-힣, ㄱ-ㅎ, ㅏ-ㅣ)
    korean_chars = len(re.findall(r'[가-힣ㄱ-ㅎㅏ-ㅣ]', text))
    # Remove whitespace and count total characters
    total_chars = len(re.sub(r'\s', '', text))

    if total_chars == 0:
        return 0.0

    return korean_chars / total_chars


def is_korean_only(text: str, threshold: float = None) -> bool:
    """
    Check if text is primarily Korean

    Args:
        text: Input text
        threshold: Korean character ratio threshold (default: KOREAN_THRESHOLD from env)

    Returns:
        True if text is primarily Korean
    """
    threshold = threshold or KOREAN_THRESHOLD
    ratio = detect_korean_ratio(text)
    return ratio >= threshold


def get_embedding_openai(text: str) -> List[float]:
    """
    Generate embedding using OpenAI API

    Args:
        text: Input text to embed

    Returns:
        List of floats representing the embedding vector (1536 dimensions for text-embedding-3-small)
    """
    client = get_openai_client()

    try:
        response = client.embeddings.create(
            model=OPENAI_EMBEDDING_MODEL,
            input=text
        )
        return response.data[0].embedding
    except Exception as e:
        print(f"Error generating OpenAI embedding: {e}", file=sys.stderr)
        raise


def get_embedding_local(text: str) -> List[float]:
    """
    Generate embedding using local model

    Args:
        text: Input text to embed

    Returns:
        List of floats representing the embedding vector
    """
    model = get_local_model()

    try:
        # For E5 models, prefix with "query: " or "passage: "
        # Use "query: " for search queries, "passage: " for documents
        if "e5" in LOCAL_EMBEDDING_MODEL.lower():
            text = f"passage: {text}"

        embedding = model.encode(text, convert_to_numpy=True)
        return embedding.tolist()
    except Exception as e:
        print(f"Error generating local embedding: {e}", file=sys.stderr)
        raise


def get_embedding_korean(text: str) -> List[float]:
    """
    Generate embedding using Korean-specific model (KR-SBERT)

    Args:
        text: Input text to embed (Korean only)

    Returns:
        List of floats representing the embedding vector (padded to 1536 dimensions for DB compatibility)
    """
    model = get_korean_model()

    try:
        embedding = model.encode(text, convert_to_numpy=True)
        embedding_list = embedding.tolist()

        # Pad to 1536 dimensions for database compatibility
        # KR-SBERT outputs 768 dimensions, pad with zeros to match OpenAI dimension
        target_dim = 1536
        current_dim = len(embedding_list)

        if current_dim < target_dim:
            # Pad with zeros
            padding = [0.0] * (target_dim - current_dim)
            embedding_list.extend(padding)
            print(f"Padded embedding from {current_dim} to {target_dim} dimensions")

        return embedding_list
    except Exception as e:
        print(f"Error generating Korean embedding: {e}", file=sys.stderr)
        raise


def get_embedding(text: str, embedding_type: Optional[str] = None, auto_detect: Optional[bool] = None) -> List[float]:
    """
    Generate embedding using configured method with automatic language detection

    Auto-detection logic (if enabled):
    - Korean-only text (>85% Korean) → KR-SBERT (local, free, best Korean performance)
    - Mixed/English text → OpenAI or multilingual model

    Args:
        text: Input text to embed
        embedding_type: Override embedding type ("openai", "local", or "korean"). If None, uses EMBEDDING_TYPE env var
        auto_detect: Override AUTO_DETECT_LANGUAGE setting. If None, uses env var

    Returns:
        List of floats representing the embedding vector
    """
    # Check if auto-detection is enabled
    should_auto_detect = auto_detect if auto_detect is not None else AUTO_DETECT_LANGUAGE

    # Auto-detect language if enabled and no explicit type override
    if should_auto_detect and embedding_type is None:
        korean_ratio = detect_korean_ratio(text)

        if is_korean_only(text):
            print(f"🇰🇷 Auto-detected Korean text ({korean_ratio:.1%}) → Using KR-SBERT model")
            return get_embedding_korean(text)
        else:
            # Mixed or English text - use configured model
            if EMBEDDING_TYPE == "openai":
                print(f"🌐 Mixed/English text ({korean_ratio:.1%} Korean) → Using OpenAI {OPENAI_EMBEDDING_MODEL}")
            else:
                print(f"🌐 Mixed/English text ({korean_ratio:.1%} Korean) → Using {LOCAL_EMBEDDING_MODEL}")

    # Manual selection or auto-detection disabled
    embedding_method = embedding_type or EMBEDDING_TYPE

    if embedding_method == "openai":
        return get_embedding_openai(text)
    elif embedding_method == "local":
        return get_embedding_local(text)
    elif embedding_method == "korean":
        return get_embedding_korean(text)
    else:
        raise ValueError(
            f"Unknown embedding type: {embedding_method}. "
            "Must be 'openai', 'local', or 'korean'"
        )


def get_embedding_dimension() -> int:
    """
    Get the dimension of the embedding vector for the configured model

    Returns:
        Embedding dimension (int)
    """
    if EMBEDDING_TYPE == "openai":
        # text-embedding-3-small and text-embedding-3-large both use 1536 dimensions
        return 1536
    elif EMBEDDING_TYPE == "local":
        # Load model and get dimension
        model = get_local_model()
        return model.get_sentence_embedding_dimension()
    else:
        return 1536  # Default


def batch_embed(texts: List[str], embedding_type: Optional[str] = None) -> List[List[float]]:
    """
    Generate embeddings for multiple texts efficiently

    Args:
        texts: List of input texts to embed
        embedding_type: Override embedding type. If None, uses EMBEDDING_TYPE env var

    Returns:
        List of embedding vectors
    """
    embedding_method = embedding_type or EMBEDDING_TYPE

    if embedding_method == "openai":
        client = get_openai_client()
        try:
            response = client.embeddings.create(
                model=OPENAI_EMBEDDING_MODEL,
                input=texts
            )
            return [data.embedding for data in response.data]
        except Exception as e:
            print(f"Error generating OpenAI batch embeddings: {e}", file=sys.stderr)
            raise

    elif embedding_method == "local":
        model = get_local_model()
        try:
            # Prefix for E5 models
            if "e5" in LOCAL_EMBEDDING_MODEL.lower():
                texts = [f"passage: {text}" for text in texts]

            embeddings = model.encode(texts, convert_to_numpy=True, show_progress_bar=True)
            return [emb.tolist() for emb in embeddings]
        except Exception as e:
            print(f"Error generating local batch embeddings: {e}", file=sys.stderr)
            raise

    else:
        raise ValueError(f"Unknown embedding type: {embedding_method}")


def cosine_similarity(vec1: List[float], vec2: List[float]) -> float:
    """
    Calculate cosine similarity between two vectors

    Args:
        vec1: First vector
        vec2: Second vector

    Returns:
        Cosine similarity score (0 to 1)
    """
    arr1 = np.array(vec1)
    arr2 = np.array(vec2)

    dot_product = np.dot(arr1, arr2)
    norm1 = np.linalg.norm(arr1)
    norm2 = np.linalg.norm(arr2)

    if norm1 == 0 or norm2 == 0:
        return 0.0

    return float(dot_product / (norm1 * norm2))


# CLI interface for testing
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Test embedding generation")
    parser.add_argument("text", help="Text to embed")
    parser.add_argument("--type", choices=["openai", "local"], help="Embedding type (overrides env var)")
    parser.add_argument("--compare", help="Compare similarity with another text")

    args = parser.parse_args()

    print(f"Embedding type: {args.type or EMBEDDING_TYPE}")
    print(f"Generating embedding for: {args.text[:50]}...")

    embedding = get_embedding(args.text, args.type)
    print(f"Embedding dimension: {len(embedding)}")
    print(f"First 5 values: {embedding[:5]}")

    if args.compare:
        print(f"\nComparing with: {args.compare[:50]}...")
        embedding2 = get_embedding(args.compare, args.type)
        similarity = cosine_similarity(embedding, embedding2)
        print(f"Cosine similarity: {similarity:.4f}")
