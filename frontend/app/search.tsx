"use client";

import { useState, type FormEvent } from "react";
import SourcePages, { type SourcePage } from "./source-pages";

// Collection identities stay separate from labels and the single-selection control.
export const LIBRARIES = [
  { id: "nara-493468575", label: "FAA Records" },
  { id: "nara-597821-ocr-pilot", label: "Project Blue Book" },
] as const;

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
            const pdfUrl = typeof asset === "string" && /^\/api\/assets\/[A-Za-z0-9_-]+(?:\?collection_id=nara-597821-ocr-pilot)?$/.test(asset)
              ? asset + (validStart ? `#page=${item.page_start}` : "") : null;
            const label = LIBRARIES.find(library => library.id === item.source.collection_id)?.label;
            return <li key={item.chunk_id}>
              <h3>{index + 1}. {item.title || item.source.original_filename}</h3>
              <p>Collection: {label || item.source.collection_id} ({item.source.collection_id})
                {typeof item.score === "number" && Number.isFinite(item.score) && <> · Score: {item.score.toFixed(4)}</>}</p>
              <p className="passage">{item.passage}</p>
              <SourcePages pages={item.source_pages} />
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
