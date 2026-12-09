
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

EMBEDDING_DEVICE = "cpu"

EMBEDDING_DIMENSIONS = 384

MODEL_CACHE_DIR = BASE_DIR / "model_cache"

CHROMA_PERSIST_DIR = BASE_DIR / "chroma_db"

COLLECTION_NAME = "opspilot_company_policies"

CHUNK_SIZE = 800

CHUNK_OVERLAP = 150

RETRIEVAL_TOP_K = 5

MAX_RETRIEVAL_TOP_K = 20
