// Uses the external Playwright Core setup documented in citations.cjs.
// LIVE_SEARCH=1 additionally checks the proxied pilot API and original source bytes.
const assert = require('node:assert/strict');
const { chromium } = require('playwright-core');

(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROME_PATH || '/usr/bin/google-chrome',
    headless: true, args: ['--no-sandbox'],
  });
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(process.env.FRONTEND_URL || 'http://127.0.0.1:3000');
    assert.equal(await page.getByLabel('Mode', { exact: true }).inputValue(), 'ask');
    await page.getByLabel('Mode', { exact: true }).selectOption('search');
    const library = page.getByLabel('Library', { exact: true });
    const input = page.getByLabel('Search query', { exact: true });
    const search = page.getByRole('button', { name: 'Search', exact: true });
    assert(await search.isDisabled());
    await library.selectOption('nara-597821-ocr-pilot');
    const item = {
      chunk_id: 'chunk', document_id: 'doc', title: 'Reported lights',
      passage: 'Original excerpt.\n  <script>unsafe()</script>', score: 0.81234,
      page_start: 1, page_end: 1, extraction_ok: false, asset_type: 'derived_pdf',
      source: { collection_id: 'nara-597821-ocr-pilot', original_filename: 'case/object.derived.pdf', asset_url: '/api/assets/test-asset?collection_id=nara-597821-ocr-pilot' },
      source_pages: [{ case_naid: '28929106', object_id: '28929109', case_page_number: 3,
        pdf_page_number: 1, verification_status: 'unverified',
        nara_object: { objectUrl: 'https://catalog.archives.gov/source.jpg' } }],
    };
    let payload = { query: 'lights', results: [item] };
    let status = 200;
    let release;
    let gate = new Promise(resolve => { release = resolve; });
    let requestUrl;
    await page.route('**/api/search?*', async route => {
      requestUrl = new URL(route.request().url());
      assert.equal(route.request().method(), 'GET');
      await gate;
      await route.fulfill({ status, json: payload });
    });
    await input.fill('  lights  ');
    await search.click();
    await page.getByText('Searching records…', { exact: true }).waitFor();
    assert(await input.isDisabled());
    release();
    await page.getByRole('heading', { name: '1. Reported lights' }).waitFor();
    assert.equal(requestUrl.searchParams.get('q'), 'lights');
    assert.equal(requestUrl.searchParams.get('collection_id'), 'nara-597821-ocr-pilot');
    assert.equal(await page.locator('.passage').textContent(), item.passage);
    assert(await page.getByText('Score: 0.8123', { exact: false }).isVisible());
    assert(await page.getByText('Case NAID: 28929106 · Object ID: 28929109', { exact: false }).isVisible());
    assert(await page.getByText('Original case-page number: 3 · Derived PDF page: 1', { exact: false }).isVisible());
    assert(await page.getByText('Unverified OCR', { exact: true }).isVisible());
    assert.equal(await page.getByRole('link', { name: 'Open locally derived PDF' }).getAttribute('href'), '/api/assets/test-asset?collection_id=nara-597821-ocr-pilot#page=1');
    assert.equal(await page.getByRole('link', { name: 'Open original NARA JPG' }).getAttribute('href'), item.source_pages[0].nara_object.objectUrl);
    assert.equal(await page.getByRole('link', { name: 'Open original PDF', exact: true }).count(), 0);
    await page.setViewportSize({ width: 360, height: 740 });
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));

    for (const url of ['javascript:alert(1)', '//evil.test/a.jpg', 'https://catalog.archives.gov.evil.test/a.jpg', 'https://user@catalog.archives.gov/a.jpg']) {
      payload = { query: 'lights', results: [{ ...item, score: null, source: { ...item.source, asset_url: '/api/assets/../ask' },
        source_pages: [{ ...item.source_pages[0], nara_object: { objectUrl: url } }] }] };
      await search.click();
      await page.getByText('Original NARA JPG unavailable.', { exact: true }).waitFor();
      assert.equal(await page.locator('.search-results a').count(), 0);
      assert.equal(await page.getByText('Score:', { exact: false }).count(), 0);
    }
    payload = { query: 'lights', results: [] };
    await search.click();
    await page.getByText('No results in this library.', { exact: false }).waitFor();
    status = 503;
    payload = { detail: 'Search temporarily unavailable.' };
    await search.click();
    await page.getByRole('alert').filter({ hasText: payload.detail }).waitFor();
    status = 422;
    payload = { detail: [] };
    await search.click();
    await page.getByText('Search failed (HTTP 422). Please try again.', { exact: true }).waitFor();
    status = 200;
    payload = {};
    await search.click();
    await page.getByText('The API returned an unexpected search response. Please try again.', { exact: true }).waitFor();
    await page.unroute('**/api/search?*');
    await page.route('**/api/search?*', route => route.abort());
    await search.click();
    await page.getByRole('alert').filter({ hasText: 'Could not read search results.' }).waitFor();
    await page.unroute('**/api/search?*');

    // Switching libraries clears previous results, including a late in-flight response.
    gate = new Promise(resolve => { release = resolve; });
    await page.route('**/api/search?*', async route => {
      await gate;
      await route.fulfill({ json: { query: 'lights', results: [item] } });
    });
    await search.click();
    await page.getByText('Searching records…', { exact: true }).waitFor();
    await library.selectOption('nara-493468575');
    release();
    assert.equal(await input.inputValue(), '');
    payload = { query: 'FAA', results: [{ ...item, asset_type: undefined, source_pages: undefined,
      extraction_ok: true, source: { ...item.source, collection_id: 'nara-493468575', original_filename: 'faa.pdf' } }] };
    await page.unroute('**/api/search?*');
    await page.route('**/api/search?*', route => {
      assert.equal(new URL(route.request().url()).searchParams.get('collection_id'), 'nara-493468575');
      return route.fulfill({ json: payload });
    });
    await input.fill('FAA');
    await search.click();
    await page.getByRole('link', { name: 'Open original PDF' }).waitFor();
    assert.equal(await page.getByText('Unverified OCR', { exact: true }).count(), 0);
    await page.unroute('**/api/search?*');

    if (process.env.LIVE_SEARCH) {
      await library.selectOption('nara-597821-ocr-pilot');
      await input.fill('hand burn');
      const responsePromise = page.waitForResponse(response => response.url().includes('/api/search?'));
      await search.click();
      const response = await responsePromise;
      assert.equal(response.status(), 200);
      const result = (await response.json()).results[0];
      await page.getByText('Unverified OCR', { exact: true }).first().waitFor();
      assert.equal(result.source.collection_id, 'nara-597821-ocr-pilot');
      const crypto = require('node:crypto');
      for (const [link, hash, contentType] of [
        [page.getByRole('link', { name: 'Open locally derived PDF' }).first(), result.source.sha256, 'application/pdf'],
        [page.getByRole('link', { name: 'Open original NARA JPG' }).first(), result.source_pages[0].sha256, 'image/jpeg'],
      ]) {
        const href = new URL(await link.getAttribute('href'), page.url()).href;
        const asset = await page.request.get(href);
        assert.equal(asset.status(), 200);
        // NARA's original JPG response can omit Content-Type; verify bytes as well.
        const mime = asset.headers()['content-type'];
        if (mime || contentType === 'application/pdf') assert(mime?.includes(contentType));
        const bytes = await asset.body();
        assert.equal(crypto.createHash('sha256').update(bytes).digest('hex'), hash);
        assert.equal(bytes.subarray(0, contentType === 'image/jpeg' ? 3 : 5).toString('hex'),
          contentType === 'image/jpeg' ? 'ffd8ff' : '255044462d');
      }
      console.log('PASS live browser → Next.js → pilot FastAPI search; original NARA JPG and proxied derived PDF HTTP 200 with matching SHA-256.');
    }
    await page.getByLabel('Mode', { exact: true }).selectOption('ask');
    assert(await page.getByLabel('Question', { exact: true }).isVisible());
    assert.equal(await page.getByLabel('Library', { exact: true }).inputValue(),
      process.env.LIVE_SEARCH ? 'nara-597821-ocr-pilot' : 'nara-493468575');
    assert.deepEqual(errors, []);
    console.log('PASS search filtering, provenance, page distinctions, scores, safe links, loading, empty/error states, library switching and mobile layout (mocked API).');
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
