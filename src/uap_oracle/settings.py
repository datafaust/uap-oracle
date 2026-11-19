import os
from pathlib import Path

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://uap:uap_local@localhost:5433/uap_oracle")
BLUEBOOK_DATABASE_URL = os.getenv("BLUEBOOK_DATABASE_URL") or None
ASSET_DIR = Path(os.getenv("UAP_ASSET_DIR", "data/assets")).resolve()
MODEL_CACHE = Path(os.getenv("UAP_MODEL_CACHE", "data/cache/fastembed")).resolve()
MODEL_NAME = "BAAI/bge-small-en-v1.5"
MODEL_DIM = 384
EXTRACTION_VERSION = "pymupdf-native-ocr-v3"
CHUNKING_VERSION = "page-aware-narrative-token-v3"
