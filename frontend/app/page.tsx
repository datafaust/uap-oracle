"use client";

import { useState, type FormEvent } from "react";
import type { AskResponse } from "./ask";
import Feedback from "./feedback";
import Search, { LIBRARIES } from "./search";
import SourcePages from "./source-pages";

export default function Home() {
  const [mode, setMode] = useState("ask");
  const [askLibraries, setAskLibraries] = useState<string[]>([LIBRARIES[0].id]);
  const [library, setLibrary] = useState<string>(LIBRARIES[0].id);

  return <main>
    <h1>UAP Oracle</h1>
    <p>Ask about publicly released government UAP records. Answers summarize reports; reported observations are not established facts.</p>
    <label htmlFor="mode">Mode</label>
    <select id="mode" value={mode} onChange={event => setMode(event.target.value)}>
      <option value="ask">Ask</option>
      <option value="search">Search</option>
    </select>
    {mode === "ask" ? <fieldset>
      <legend>Libraries</legend>
      {LIBRARIES.map(item => <label key={item.id}>
        <input type="checkbox" checked={askLibraries.includes(item.id)}
          onChange={event => setAskLibraries(current => event.target.checked
            ? LIBRARIES.filter(lib => current.includes(lib.id) || lib.id === item.id).map(lib => lib.id)
            : current.filter(id => id !== item.id))} /> {item.label}
      </label>)}
      {!askLibraries.length && <p role="alert">Select at least one library.</p>}
    </fieldset> : <><label htmlFor="library">Library</label>
    <select id="library" value={library} onChange={event => setLibrary(event.target.value)}>
      {LIBRARIES.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}
    </select></>}
    <p>Select one or more libraries for Ask, or one for Search. Blue Book OCR is unverified; compare passages with the source scans.</p>
    {mode === "ask" ? <Ask key={askLibraries.join(",")} collectionIds={askLibraries} /> : <Search key={library} collectionId={library} />}
  </main>;
}

function Ask({ collectionIds }: { collectionIds: string[] }) {
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState<AskResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!question.trim() || loading || !collectionIds.length) return;
    setLoading(true);
    setResult(null);
    setError(null);

    try {
      const response = await fetch("/api/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: question.trim(), collection_ids: collectionIds }),
      });
      // FastAPI validation failures have `detail`, rather than AskResponse.
      const data = await response.json() as AskResponse & { detail?: unknown };
      if (data.status === "error") {
        setError(data.error.message);
        setResult(data);
      } else if (!response.ok) {
        setError(typeof data.detail === "string" ? data.detail : `Request failed (HTTP ${response.status}). Please try again.`);
      } else if (data.status === "answered") {
        if (!data.answer.citations.length || data.answer.citations.some(
          citation => !data.evidence?.some(item => item.evidence_id === citation.evidence_id),
        )) {
          setError("The API returned an answer with unresolved citations. Please try again.");
        } else {
          setResult(data);
        }
      } else if (data.status === "insufficient_evidence") {
        setResult(data);
      } else {
        setError("The API returned an unexpected response. Please try again.");
      }
    } catch {
      setError("Could not read a response from the API. Check that FastAPI is running and try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <form onSubmit={submit}>
        <label htmlFor="question">Question</label>
        <textarea id="question" required maxLength={500} rows={4}
          value={question} onChange={event => setQuestion(event.target.value)} disabled={loading} />
        <button type="submit" disabled={loading || !question.trim() || !collectionIds.length}>
          {loading ? "Asking…" : "Ask"}
        </button>
      </form>
      <section aria-label="Response" aria-live="polite" aria-busy={loading}>
        {loading && <p>Searching records and preparing an answer…</p>}
        {error && <p role="alert">{error}</p>}
        {!!result?.libraries?.length && <ul aria-label="Library retrieval status">
          {result.libraries.map(item => <li key={item.collection_id}>
            {LIBRARIES.find(lib => lib.id === item.collection_id)?.label || item.collection_id}: {item.status === "unavailable"
              ? "unavailable; search incomplete"
              : `searched, ${item.retrieved_count} candidates, ${item.evidence_count} passages supplied as evidence`}
          </li>)}
        </ul>}
        {result?.status === "insufficient_evidence" && <>
          <h2>Insufficient evidence</h2>
          <p>{result.insufficient_evidence_reason}</p>
        </>}
        {result?.status === "answered" && <>
          <h2>Answer</h2>
          <p className="answer">{result.answer.text}</p>
          <Feedback question={result.question} answer={result.answer.text}
            evidenceIds={result.answer.citations.map(citation => citation.evidence_id)} />
          <h2>Cited sources</h2>
          <p>Select a source to read its retrieved passage.</p>
          <ul className="citations">
            {result.answer.citations.map((citation, index) => {
              const evidence = result.evidence.find(item => item.evidence_id === citation.evidence_id)!;
              const derived = evidence.asset_type === "derived_pdf";
              const validStart = Number.isSafeInteger(evidence.page_start) && evidence.page_start > 0;
              const validRange = validStart && Number.isSafeInteger(evidence.page_end) && evidence.page_end >= evidence.page_start;
              // Only link to the local asset proxy; never accept an external or executable URL.
              const assetUrl = evidence.source.asset_url;
              const pdfUrl = typeof assetUrl === "string" && /^\/api\/assets\/[A-Za-z0-9_-]+(?:\?collection_id=nara-597821-ocr-pilot)?$/.test(assetUrl)
                ? assetUrl + (validStart ? `#page=${evidence.page_start}` : "")
                : null;
              return <li key={`${citation.evidence_id}-${index}`}>
                <details>
                  <summary>
                    {evidence.source.original_filename} — {derived && "Derived "}{!validRange ? "PDF page unavailable" : evidence.page_start === evidence.page_end
                      ? `PDF page ${evidence.page_start}`
                      : `PDF pages ${evidence.page_start}–${evidence.page_end}`}
                  </summary>
                  <p>Collection: {LIBRARIES.find(item => item.id === evidence.source.collection_id)?.label || evidence.source.collection_id || "unavailable"}</p>
                  <SourcePages pages={evidence.source_pages} />
                  {evidence.title && <p className="source-title">{evidence.title}</p>}
                  {evidence.extraction_ok === false && <p>Extraction quality warning: verify this passage against the source scan or PDF.</p>}
                  <p className="passage">{evidence.passage}</p>
                  {pdfUrl ? <p>
                    <a href={pdfUrl} target="_blank" rel="noopener noreferrer">{derived ? "Open locally derived PDF" : "Open original PDF"}</a>
                    {validStart ? ` — PDF page ${evidence.page_start}.` : " — Page jump unavailable."}
                    {" Your browser may download the PDF or ignore the page jump."}
                  </p> : <p>{derived ? "Derived PDF unavailable." : "Original PDF unavailable."}</p>}
                </details>
              </li>;
            })}
          </ul>
        </>}
      </section>
    </>
  );
}
