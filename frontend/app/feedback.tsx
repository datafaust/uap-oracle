"use client";

import { useRef, useState } from "react";

type Props = { question: string; answer: string; evidenceIds: string[] };

export default function Feedback({ question, answer, evidenceIds }: Props) {
  const locked = useRef(false);
  const [status, setStatus] = useState<"idle" | "saving" | "saved" | "error">("idle");

  async function submit(feedback: "yes" | "partial" | "no") {
    if (locked.current) return;
    locked.current = true;
    setStatus("saving");
    try {
      const response = await fetch("/api/feedback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, answer, feedback, cited_evidence_ids: evidenceIds }),
      });
      if (!response.ok) throw new Error("Feedback failed");
      setStatus("saved");
    } catch {
      locked.current = false;
      setStatus("error");
    }
  }

  return <section aria-label="Answer feedback">
    <p>Does the cited evidence support this answer?</p>
    <div className="feedback-buttons">
      {([ ["yes", "Yes"], ["partial", "Partially"], ["no", "No"] ] as const).map(([value, label]) =>
        <button key={value} type="button" disabled={status === "saving" || status === "saved"}
          onClick={() => submit(value)}>{label}</button>,
      )}
    </div>
    {status === "saving" && <p role="status">Saving feedback…</p>}
    {status === "saved" && <p role="status">Thank you. Your feedback was saved.</p>}
    {status === "error" && <p role="alert">Could not save feedback. Please try again.</p>}
  </section>;
}
