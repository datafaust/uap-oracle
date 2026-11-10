// Fields consumed from src/uap_oracle/ask_schemas.py; other evidence metadata
// remains on the backend response. Citation metadata comes only from evidence.
type Evidence = {
  evidence_id: string;
  title: string | null;
  passage: string;
  page_start: number;
  page_end: number;
  extraction_ok: boolean | null;
  source: { original_filename: string; asset_url?: string | null };
};

type ResponseBase = { question: string; evidence: Evidence[] };

export type AskResponse = ResponseBase & (
  | {
      status: "answered";
      answer: { text: string; citations: { evidence_id: string }[] };
    }
  | { status: "insufficient_evidence"; insufficient_evidence_reason: string }
  | { status: "error"; error: { code: string; message: string } }
);
