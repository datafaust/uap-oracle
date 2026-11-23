import type { SourcePage } from "./source-pages";

// Fields consumed from src/uap_oracle/ask_schemas.py; other evidence metadata
// remains on the backend response. Citation metadata comes only from evidence.
type Evidence = {
  evidence_id: string;
  asset_type?: string | null;
  source_pages?: SourcePage[];
  title: string | null;
  passage: string;
  page_start: number;
  page_end: number;
  extraction_ok: boolean | null;
  source: { collection_id?: string; original_filename: string; asset_url?: string | null };
};

type ResponseBase = {
  question: string;
  evidence: Evidence[];
  libraries?: { collection_id: string; status: "available" | "unavailable";
    retrieved_count: number; evidence_count: number }[];
};

export type AskResponse = ResponseBase & (
  | {
      status: "answered";
      answer: { text: string; citations: { evidence_id: string }[] };
    }
  | { status: "insufficient_evidence"; insufficient_evidence_reason: string }
  | { status: "error"; error: { code: string; message: string } }
);
