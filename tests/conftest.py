import os

import pytest
from tokenizers import Tokenizer
from tokenizers.models import WordLevel
from tokenizers.pre_tokenizers import Whitespace
from tokenizers.processors import TemplateProcessing


@pytest.fixture
def offline_tokenizers(monkeypatch):
    """Unit tests use small deterministic tokenizers; DB runs use actual models."""
    if os.getenv("UAP_TEST_DB") == "1":
        return
    import uap_oracle.token_budget as budget
    tokenizer = Tokenizer(WordLevel({"[UNK]": 0, "[CLS]": 1, "[SEP]": 2}, unk_token="[UNK]"))
    tokenizer.pre_tokenizer = Whitespace()
    tokenizer.post_processor = TemplateProcessing(
        single="[CLS] $A [SEP]", pair="[CLS] $A [SEP] $B:1 [SEP]:1",
        special_tokens=[("[CLS]", 1), ("[SEP]", 2)])
    monkeypatch.setattr(budget, "embedding_tokenizer", lambda: tokenizer)
    monkeypatch.setattr(budget, "rerank_tokenizer", lambda: tokenizer)
    monkeypatch.setattr("uap_oracle.embeddings.model_version", lambda: "unit-test-tokenizer")
