// Shared, dependency-free review state/CSV logic; inlined for file:// use.
const ReviewDecisions = (() => {
  const binding = ['case_naid', 'object_id', 'image_sha256', 'transcript_sha256'];
  const fields = ['review_set_id', 'case_naid', 'object_id', 'page_number', 'image_sha256',
    'transcript_sha256', 'decision_options', 'review_decision', 'reviewer', 'review_notes'];
  const choices = ['', 'Accept', 'Needs correction', 'Unusable'];
  const key = r => JSON.stringify([r.case_naid, r.object_id]);
  function validate(row, pages, setId) {
    const page = pages.find(p => key(p) === key(row));
    if (!page) throw Error('Unknown case/object: ' + row.object_id);
    if (row.review_set_id && row.review_set_id !== setId) throw Error('Different review set: ' + row.object_id);
    for (const field of binding) {
      if (typeof row[field] !== 'string' || row[field] !== page[field]) throw Error('Stale or mismatched ' + field + ': ' + row.object_id);
    }
    for (const field of ['image_sha256', 'transcript_sha256']) {
      if (!/^[a-f0-9]{64}$/.test(row[field])) throw Error('Invalid SHA-256: ' + field);
    }
    if (!choices.includes(row.review_decision)) throw Error('Invalid review decision: ' + row.object_id);
    if (typeof row.reviewer !== 'string' || typeof row.review_notes !== 'string') throw Error('Missing reviewer/notes fields');
    if (row.review_decision && !row.reviewer.trim()) throw Error('Reviewer name required: ' + row.object_id);
    return Object.fromEntries(fields.map(f => [f, f === 'review_set_id' ? setId : f === 'page_number' ? String(page.page_number) :
      f === 'decision_options' ? choices.slice(1).join(' / ') : row[f]]));
  }
  function parseCSV(text) {
    text = text.replace(/^\uFEFF/, '');
    const rows = []; let row = [], field = '', quoted = false, closed = false;
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (quoted) {
        if (c === '"') { if (text[i+1] === '"') { field += '"'; i++; } else { quoted = false; closed = true; } }
        else field += c;
      } else if (c === ',' || c === '\r' || c === '\n') {
        row.push(field); field = ''; closed = false;
        if (c !== ',') { rows.push(row); row = []; if (c === '\r' && text[i+1] === '\n') i++; }
      } else if (c === '"' && field === '' && !closed) quoted = true;
      else { if (closed || c === '"') throw Error('Malformed CSV quoting'); field += c; }
    }
    if (quoted) throw Error('Unclosed CSV quote');
    if (field || row.length || closed) { row.push(field); rows.push(row); }
    if (rows.length < 2) throw Error('CSV must contain headers and decisions');
    const headers = rows.shift();
    if (new Set(headers).size !== headers.length) throw Error('Duplicate CSV headers');
    for (const f of [...binding, 'review_decision', 'reviewer', 'review_notes']) if (!headers.includes(f)) throw Error('Missing CSV column: ' + f);
    return rows.map(r => {
      if (r.length !== headers.length) throw Error('CSV column count mismatch');
      return Object.fromEntries(headers.map((h, i) => [h, r[i]]));
    });
  }
  function importCSV(text, current, pages, setId) {
    const incoming = parseCSV(text).map(r => validate(r, pages, setId));
    const seen = new Set(); const merged = {...current};
    for (const r of incoming) {
      const id = key(r);
      if (seen.has(id)) throw Error('Duplicate case/object: ' + r.object_id);
      seen.add(id);
      // Blank template rows never erase a recorded decision or draft notes.
      if (!r.review_decision && !r.reviewer && !r.review_notes) continue;
      const old = merged[id];
      if (old && ['review_decision', 'reviewer', 'review_notes'].some(f => old[f] !== r[f])) throw Error('Conflicting existing review: ' + r.object_id);
      merged[id] = r;
    }
    return merged; // All-or-nothing; caller saves only after every row passes.
  }
  function exportCSV(state, pages, setId) {
    const quote = value => '"' + String(value ?? '').replaceAll('"', '""') + '"';
    const rows = pages.map(p => state[key(p)] || {...p, review_set_id: setId, review_decision: '', reviewer: '', review_notes: ''});
    return [fields, ...rows.map(r => fields.map(f => r[f]))].map(r => r.map(quote).join(',')).join('\r\n') + '\r\n';
  }
  function load(text, pages, setId) {
    if (text === null) return {};
    const saved = JSON.parse(text);
    if (saved.version !== 1 || saved.review_set_id !== setId || !Array.isArray(saved.decisions)) throw Error('Invalid saved review set');
    const result = {};
    for (const r of saved.decisions) {
      const valid = validate(r, pages, setId), id = key(valid);
      if (result[id]) throw Error('Duplicate stored decision');
      result[id] = valid;
    }
    return result;
  }
  return {key, validate, importCSV, exportCSV, load};
})();
