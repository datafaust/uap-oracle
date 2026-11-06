CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS collections (
  collection_id text PRIMARY KEY,
  source_system text NOT NULL,
  naid bigint UNIQUE,
  title text NOT NULL,
  source_agency text,
  description_level text,
  record_group_number text,
  coverage_start date,
  coverage_end date,
  expected_item_count integer,
  access_restriction text,
  use_restriction text,
  catalog_url text,
  metadata_source_url text,
  raw_metadata jsonb NOT NULL
);

CREATE TABLE IF NOT EXISTS documents (
  document_id text PRIMARY KEY,
  collection_id text NOT NULL REFERENCES collections,
  original_filename text NOT NULL,
  sha256 text NOT NULL,
  mime_type text NOT NULL DEFAULT 'application/pdf',
  page_count integer,
  title text,
  document_date date,
  source_url text,
  metadata jsonb NOT NULL DEFAULT '{}',
  extraction_version text NOT NULL,
  chunking_version text NOT NULL,
  ingested_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (collection_id, original_filename)
);

CREATE TABLE IF NOT EXISTS pages (
  page_id text PRIMARY KEY,
  document_id text NOT NULL REFERENCES documents ON DELETE CASCADE,
  page_number integer NOT NULL CHECK (page_number > 0),
  text text NOT NULL,
  extraction_method text NOT NULL,
  extraction_version text NOT NULL,
  extraction_status text NOT NULL,
  quality_metadata jsonb NOT NULL DEFAULT '{}',
  UNIQUE (document_id, page_number)
);

CREATE TABLE IF NOT EXISTS chunks (
  chunk_id text PRIMARY KEY,
  document_id text NOT NULL REFERENCES documents ON DELETE CASCADE,
  chunk_index integer NOT NULL,
  text text NOT NULL,
  page_start integer NOT NULL,
  page_end integer NOT NULL,
  chunking_strategy text NOT NULL,
  chunking_version text NOT NULL,
  metadata jsonb NOT NULL DEFAULT '{}',
  CHECK (page_start > 0 AND page_end >= page_start),
  UNIQUE (document_id, chunk_index)
);

CREATE TABLE IF NOT EXISTS chunk_embeddings (
  chunk_id text NOT NULL REFERENCES chunks ON DELETE CASCADE,
  embedding_model text NOT NULL,
  embedding_version text NOT NULL,
  embedding vector(384) NOT NULL,
  PRIMARY KEY (chunk_id, embedding_model, embedding_version)
);

CREATE TABLE IF NOT EXISTS assets (
  asset_id text PRIMARY KEY,
  document_id text NOT NULL REFERENCES documents ON DELETE CASCADE,
  page_id text REFERENCES pages ON DELETE CASCADE,
  asset_type text NOT NULL,
  mime_type text NOT NULL,
  original_filename text,
  storage_uri text NOT NULL,
  source_url text,
  sha256 text NOT NULL,
  size_bytes bigint NOT NULL,
  metadata jsonb NOT NULL DEFAULT '{}',
  UNIQUE (document_id, asset_type, page_id)
);

CREATE TABLE IF NOT EXISTS processing_runs (
  run_id text PRIMARY KEY,
  collection_id text REFERENCES collections,
  started_at timestamptz NOT NULL DEFAULT now(),
  finished_at timestamptz,
  status text NOT NULL,
  pipeline_version text NOT NULL,
  config jsonb NOT NULL DEFAULT '{}',
  file_count integer NOT NULL DEFAULT 0,
  success_count integer NOT NULL DEFAULT 0,
  skipped_count integer NOT NULL DEFAULT 0,
  failure_count integer NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS processing_events (
  event_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  run_id text NOT NULL REFERENCES processing_runs,
  original_filename text,
  status text NOT NULL,
  message text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS documents_collection_idx ON documents(collection_id);
CREATE INDEX IF NOT EXISTS chunks_document_idx ON chunks(document_id);
CREATE INDEX IF NOT EXISTS embeddings_cosine_idx ON chunk_embeddings USING hnsw (embedding vector_cosine_ops);
