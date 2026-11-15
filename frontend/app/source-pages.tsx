export type SourcePage = {
  case_naid: string;
  object_id: string;
  case_page_number: number;
  pdf_page_number: number;
  verification_status?: string;
  nara_object?: { objectUrl?: string };
};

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

export default function SourcePages({ pages }: { pages?: SourcePage[] }) {
  return <>
    {pages?.map(page => {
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
  </>;
}
