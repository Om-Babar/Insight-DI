"""Local MiniLM sentence embeddings, cached across products and requests."""
from functools import lru_cache
from pathlib import Path
from threading import Lock
import logging
import numpy as np

_lock = Lock()


@lru_cache(maxsize=1)
def model():
    try:
        import onnxruntime as ort
        from tokenizers import Tokenizer
        root = Path(__file__).resolve().parents[1]
        tokenizer = Tokenizer.from_file(str(root / "tokenizer.json"))
        tokenizer.no_padding()
        tokenizer.enable_truncation(max_length=96)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        return tokenizer, ort.InferenceSession(str(root / "semantic.onnx"), opts, providers=["CPUExecutionProvider"])
    except Exception:
        logging.exception("MiniLM unavailable, using lexical matching only")
        return None


@lru_cache(maxsize=8192)
def vector(value):
    with _lock:
        pair = model()
    if not pair:
        return None
    tokenizer, session = pair
    tokens = tokenizer.encode(value)
    inputs = {k: np.array([v], dtype=np.int64) for k, v in (
        ("input_ids", tokens.ids), ("attention_mask", tokens.attention_mask),
        ("token_type_ids", tokens.type_ids))}
    pooled = session.run(None, inputs)[0][0].mean(axis=0)
    return pooled / max(np.linalg.norm(pooled), 1e-8)


def similarity(term, title):
    a, b = vector(term.casefold()), vector(title.casefold())
    return None if a is None or b is None else round(float(a @ b), 3)
