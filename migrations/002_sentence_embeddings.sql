-- Additive representations; existing narrative chunks/vectors remain canonical.
CREATE TABLE IF NOT EXISTS sentence_embeddings (
  sentence_id text NOT NULL,
  chunk_id text NOT NULL REFERENCES chunks ON DELETE CASCADE,
  sentence_index integer NOT NULL CHECK (sentence_index >= 0),
  text text NOT NULL CHECK (length(text) > 0),
  chunk_char_start integer NOT NULL CHECK (chunk_char_start >= 0),
  chunk_char_end integer NOT NULL CHECK (chunk_char_end > chunk_char_start),
  page_spans jsonb NOT NULL,
  representation_version text NOT NULL,
  embedding_model text NOT NULL,
  embedding_version text NOT NULL,
  embedding vector(384) NOT NULL,
  PRIMARY KEY (sentence_id, embedding_model, embedding_version),
  UNIQUE (chunk_id, representation_version, sentence_index, embedding_model, embedding_version)
);
CREATE INDEX IF NOT EXISTS sentences_chunk_idx ON sentence_embeddings(chunk_id);
