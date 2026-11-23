// Run against `npm start` with external browser tooling; no app dependency added:
// NODE_PATH=/path/to/tooling/node_modules node checks/citations.cjs
// Optional FRONTEND_URL and CHROME_PATH override the local defaults.
const assert = require('node:assert/strict');
const { chromium } = require('playwright-core');

(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROME_PATH || '/usr/bin/google-chrome',
    headless: true,
    args: ['--no-sandbox'],
  });
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(process.env.FRONTEND_URL || 'http://127.0.0.1:3000');
    const input = page.getByLabel('Question', { exact: true });
    const button = page.getByRole('button', { name: 'Ask', exact: true });
    assert(await button.isDisabled());
    const evidence = [
      { evidence_id: 'e1', title: null, passage: 'Original line one.\n  Original line two. <script>unsafe()</script>', page_start: 1, page_end: 1, extraction_ok: true, source: { original_filename: 'one.pdf', document_url: null } },
      { evidence_id: 'e2', title: 'Reported lights', passage: 'Second original passage.', page_start: 2, page_end: 3, extraction_ok: false, source: { original_filename: 'two.pdf', document_url: null, asset_url: '/api/assets/test-asset' } },
      { evidence_id: 'uncited', title: null, passage: 'Uncited passage.', page_start: 9, page_end: 9, extraction_ok: null, source: { original_filename: 'uncited.pdf' } },
    ];
    const answered = { question: 'Test', status: 'answered', answer: { text: 'Reported observations only.', citations: [{ evidence_id: 'e2' }, { evidence_id: 'e1' }] }, evidence };
    let payload;
    let release;
    const pending = new Promise(resolve => { release = resolve; });
    await page.route('**/api/ask', async route => {
      payload = route.request().postDataJSON();
      await pending;
      await route.fulfill({ json: answered });
    });
    await input.fill('  Test  ');
    await button.click();
    await page.getByText('Searching records and preparing an answer…').waitFor();
    assert(await input.isDisabled());
    release();
    await page.getByRole('heading', { name: 'Cited sources' }).waitFor();
    assert.deepEqual(payload, { question: 'Test', collection_ids: ['nara-493468575'] });
    // Citation order differs from evidence order: match IDs, never array indices.
    assert.deepEqual(await page.locator('summary').allTextContents(), ['two.pdf — PDF pages 2–3', 'one.pdf — PDF page 1']);
    assert.equal(await page.getByText('Uncited passage.', { exact: true }).count(), 0);
    assert.equal(await page.getByText('uncited.pdf').count(), 0);
    assert.equal(await page.locator('a').count(), 1); // No missing-asset fallback.
    const pdfLink = page.getByRole('link', { name: 'Open original PDF' });
    assert.equal(await page.locator('a').getAttribute('href'), '/api/assets/test-asset#page=2');
    assert.equal(await page.locator('a').getAttribute('target'), '_blank');
    assert.equal(await page.locator('a').getAttribute('rel'), 'noopener noreferrer');
    for (const [index, item] of [evidence[1], evidence[0]].entries()) {
      const details = page.locator('details').nth(index);
      const passage = details.locator('.passage');
      assert.equal(await passage.textContent(), item.passage);
      assert.equal(await passage.isVisible(), false);
      await details.locator('summary').click();
      assert(await passage.isVisible());
      assert.equal(await details.getAttribute('open'), '');
      await details.locator('summary').press('Enter');
      assert.equal(await passage.isVisible(), false);
    }
    await page.locator('summary').first().click();
    assert(await page.getByText('Reported lights', { exact: true }).isVisible());
    assert(await page.getByText('Extraction quality warning:', { exact: false }).isVisible());
    await page.setViewportSize({ width: 360, height: 740 });
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));

    async function showEvidence(item) {
      await page.unroute('**/api/ask');
      await page.route('**/api/ask', route => route.fulfill({ json: {
        ...answered, evidence: [item], answer: { text: 'PDF check', citations: [{ evidence_id: item.evidence_id }] },
      } }));
      await button.click();
      await page.getByText('PDF check', { exact: true }).waitFor();
      await page.locator('summary').click();
    }
    for (const pageStart of [1, 3, 0, -1, 1.5, null, '2', Number.MAX_SAFE_INTEGER + 1]) {
      await showEvidence({ ...evidence[1], page_start: pageStart });
      const valid = Number.isSafeInteger(pageStart) && pageStart > 0;
      assert.equal(await pdfLink.getAttribute('href'), '/api/assets/test-asset' + (valid ? `#page=${pageStart}` : ''));
      if (!valid) assert(await page.getByText('PDF page unavailable', { exact: false }).isVisible());
    }
    for (const assetUrl of [undefined, null, '', 'https://example.com/file.pdf', '//example.com/file.pdf', 'javascript:alert(1)', '/api/assets/../ask', '/api/assets/%2e%2e', '/api/assets/id?x=1', '/api/assets/id#page=9']) {
      await showEvidence({ ...evidence[1], source: { ...evidence[1].source, asset_url: assetUrl } });
      assert.equal(await page.locator('a').count(), 0);
      assert(await page.getByText('Original PDF unavailable.', { exact: true }).isVisible());
    }
    // Optional live asset check; only the answer is mocked, never PDF traffic.
    if (process.env.LIVE_EVIDENCE_FILE) {
      const fs = require('node:fs');
      const crypto = require('node:crypto');
      const item = JSON.parse(fs.readFileSync(process.env.LIVE_EVIDENCE_FILE, 'utf8')).results[0];
      await showEvidence({ ...item, evidence_id: 'live' });
      const href = await pdfLink.getAttribute('href');
      assert.equal(href, item.source.asset_url + `#page=${item.page_start}`);
      const response = await page.request.get(new URL(href, page.url()).href);
      assert.equal(response.status(), 200);
      assert.match(response.headers()['content-type'], /application\/pdf/);
      assert.match(response.headers()['content-disposition'], /^inline;/);
      const bytes = await response.body();
      assert.equal(bytes.subarray(0, 5).toString(), '%PDF-');
      assert.equal(crypto.createHash('sha256').update(bytes).digest('hex'), item.source.sha256);
      const downloads = [];
      page.on('download', download => downloads.push(download));
      const popupPromise = page.waitForEvent('popup');
      await pdfLink.click();
      const popup = await popupPromise;
      await popup.waitForURL(new URL(href, page.url()).href);
      // Current Chrome hosts its native viewer in an extension frame.
      const isViewer = frame => frame.url().startsWith('chrome-extension://mhjfbmdgcfjbbpaeojofohoefgiehjai/');
      const viewer = popup.frames().find(isViewer)
        || await popup.waitForEvent('framenavigated', { predicate: isViewer });
      await viewer.locator('pdf-viewer embed[type="application/x-google-chrome-pdf"]').waitFor({ state: 'attached' });
      await viewer.locator('viewer-toolbar:not([loading_])').waitFor({ state: 'attached' });
      await viewer.waitForFunction(({ input, pageNumber }) => input.value === String(pageNumber), {
        input: await viewer.locator('input#pageSelector').elementHandle(), pageNumber: item.page_start,
      });
      assert.equal(new URL(popup.url()).hash, `#page=${item.page_start}`);
      assert.deepEqual(downloads, []);
      await popup.close();
      console.log(`PASS live proxied PDF bytes, SHA-256 and inline Chrome PDF tab: ${item.source.original_filename}; disposition=${response.headers()['content-disposition']}`);
    }

    async function checkResponse(body, expected, status = 200) {
      await page.unroute('**/api/ask');
      await page.route('**/api/ask', route => route.fulfill({ status, json: body }));
      await button.click();
      await page.getByText(expected, { exact: true }).waitFor();
      assert.equal(await page.locator('details').count(), 0);
      assert.equal(await page.locator('.answer').count(), 0);
      assert(await button.isEnabled());
    }
    const unresolved = 'The API returned an answer with unresolved citations. Please try again.';
    await checkResponse({ ...answered, answer: { text: 'Must not display', citations: [{ evidence_id: 'e1' }, { evidence_id: 'missing' }] } }, unresolved);
    await checkResponse({ ...answered, evidence: [] }, unresolved);
    await checkResponse({ ...answered, evidence: undefined }, unresolved);
    await checkResponse({ ...answered, answer: { text: 'Must not display', citations: [] } }, unresolved);
    await checkResponse({ status: 'insufficient_evidence', evidence: [], insufficient_evidence_reason: 'No supporting evidence.' }, 'No supporting evidence.');
    await checkResponse({ status: 'error', evidence: [], error: { code: 'provider_unavailable', message: 'Provider unavailable.' } }, 'Provider unavailable.', 503);
    await checkResponse({ detail: [] }, 'Request failed (HTTP 422). Please try again.', 422);
    await page.unroute('**/api/ask');
    await page.route('**/api/ask', route => route.abort());
    await button.click();
    await page.getByRole('alert').filter({ hasText: 'Could not read a response' }).waitFor();
    assert.deepEqual(errors, []);
    console.log('PASS PDF links, missing/unsafe assets, page fragments and invalid pages; citation ID matching, click/keyboard expansion, original text, cited-only sources, page ranges, missing references, responsive layout and response states (mocked API).');
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
