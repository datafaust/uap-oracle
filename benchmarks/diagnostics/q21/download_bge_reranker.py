"""Fetch only the pinned model files needed by alternative_reranker.py."""
from time import perf_counter

from huggingface_hub import snapshot_download
from uap_oracle.settings import MODEL_CACHE

repository = 'onnx-community/bge-reranker-v2-m3-ONNX'
revision = '6f5ff65298512715a1e669753bc754d2bc8f367b'
files = ['config.json', 'tokenizer.json', 'tokenizer_config.json', 'special_tokens_map.json', 'onnx/model_int8.onnx']
folder = MODEL_CACHE / 'rerank-experiments' / 'models--onnx-community--bge-reranker-v2-m3-ONNX' / 'snapshots' / revision
started = perf_counter()
if not all((folder / name).is_file() for name in files):
    folder = snapshot_download(repository, revision=revision, cache_dir=str(MODEL_CACHE / 'rerank-experiments'), allow_patterns=files)
print(f'Pinned model: {folder}; setup seconds: {perf_counter()-started:.3f}')
