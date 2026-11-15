"use client";

import { useState, type FormEvent } from "react";

// Collection identities stay separate from labels and the single-selection control.
export const LIBRARIES = [
  { id: "nara-493468575", label: "FAA Records" },
  { id: "nara-597821-ocr-pilot", label: "Project Blue Book" },
] as const;

type SourcePage = {
  case_naid: string;
  object_id: string;
  case_page_number: number;
  pdf_page_number: number;
  verification_status?: string;
  nara_object?: { objectUrl?: string };
};

type SearchResult = {
  chunk_id: string;
  document_id: string;
  title: string | null;
  passage: string;
  score?: number | null;
  page_start: number;
  page_end: number;
  extraction_ok: boolean | null;
  asset_type?: string;
  source_pages?: SourcePage[];
  source: {
    collection_id: string;
    original_filename: string;
    asset_url?: string | null;
  };
};

export type SearchResponse = { query: string; results: SearchResult[] };

function originalJpgUrl(value?: string) {
  if (!value) return null;
  try {
    const url = new URL(value);
    return url.protocol === "https:" && url.hostname === "catalog.archives.gov"
      && !url.username && !url.password && !url.port ? url.href : null;
  } catch {
    return null;
  }
}

export default function Search({ collectionId }: { collectionId: string }) {
  const [query, setQuery] = useState("");
  const [result, setResult] = useState<SearchResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!query.trim() || loading) return;
    setLoading(true);
    setResult(null);
    setError(null);
    try {
      const params = new URLSearchParams({ q: query.trim(), collection_id: collectionId });
      const response = await fetch(`/api/search?${params}`);
      const data = await response.json() as SearchResponse & { detail?: unknown };
      if (!response.ok) {
        setError(typeof data.detail === "string" ? data.detail : `Search failed (HTTP ${response.status}). Please try again.`);
      } else if (!Array.isArray(data.results)) {
        setError("The API returned an unexpected search response. Please try again.");
      } else {
        setResult(data);
      }
    } catch {
      setError("Could not read search results. Check that FastAPI is running and try again.");
    } finally {
      setLoading(false);
    }
  }

  return <>
    <form onSubmit={submit}>
      <label htmlFor="query">Search query</label>
      <textarea id="query" required maxLength={500} rows={4} value={query}
        onChange={event => setQuery(event.target.value)} disabled={loading} />
      <button type="submit" disabled={loading || !query.trim()}>{loading ? "Searching…" : "Search"}</button>
    </form>
    <section aria-label="Search results" aria-live="polite" aria-busy={loading}>
      {loading && <p>Searching records…</p>}
      {error && <p role="alert">{error}</p>}
      {result && <>
        <h2>Search results</h2>
        <p>Results for “{result.query}”</p>
        {!result.results.length && <p>No results in this library. Check that the selected library is indexed in the connected API.</p>}
        <ol className="search-results">
          {result.results.map((item, index) => {
            const derived = item.asset_type === "derived_pdf";
            const validStart = Number.isSafeInteger(item.page_start) && item.page_start > 0;
            const validRange = validStart && Number.isSafeInteger(item.page_end) && item.page_end >= item.page_start;
            const asset = item.source.asset_url;
            const pdfUrl = typeof asset === "string" && /^\/api\/assets\/[A-Za-z0-9_-]+$/.test(asset)
              ? asset + (validStart ? `#page=${item.page_start}` : "") : null;
            const label = LIBRARIES.find(library => library.id === item.source.collection_id)?.label;
            return <li key={item.chunk_id}>
              <h3>{index + 1}. {item.title || item.source.original_filename}</h3>
              <p>Collection: {label || item.source.collection_id} ({item.source.collection_id})
                {typeof item.score === "number" && Number.isFinite(item.score) && <> · Score: {item.score.toFixed(4)}</>}</p>
              <p className="passage">{item.passage}</p>
              {item.source_pages?.map(page => {
                // Use the manifest's original source URL, not the separately unverified API JPG URL.
                const jpgUrl = originalJpgUrl(page.nara_object?.objectUrl);
                return <div key={`${page.case_naid}-${page.object_id}`}>
                  <p>Case NAID: {page.case_naid} · Object ID: {page.object_id}<br />
                    Original case-page number: {page.case_page_number} · Derived PDF page: {page.pdf_page_number}</p>
                  <p>{page.verification_status === "unverified" ? <strong>Unverified OCR</strong>
                    : `OCR verification status: ${page.verification_status || "unavailable"}`}</p>
                  {jpgUrl ? <p><a href={jpgUrl} target="_blank" rel="noopener noreferrer">Open original NARA JPG</a></p>
                    : <p>Original NARA JPG unavailable.</p>}
                </div>;
              })}
              {item.extraction_ok === false && <p>Extraction quality warning: verify this passage against the source scan or PDF.</p>}
              <p>{derived ? "Derived PDF" : "PDF"} {validRange
                ? `pages ${item.page_start}–${item.page_end}` : "page range unavailable"} · {item.source.original_filename}</p>
              {pdfUrl ? <p><a href={pdfUrl} target="_blank" rel="noopener noreferrer">
                {derived ? "Open locally derived PDF" : "Open original PDF"}
              </a></p> : <p>PDF unavailable.</p>}
            </li>;
          })}
        </ol>
      </>}
    </section>
  </>;
}
