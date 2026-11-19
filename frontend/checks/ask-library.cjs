// Uses the external Playwright Core tooling documented in citations.cjs.
// LIVE_ASK=1 exercises real Qwen generation through the pilot backend.
const assert = require('node:assert/strict');
const { chromium } = require('playwright-core');
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || '/usr/bin/google-chrome',
    headless: true, args: ['--no-sandbox'] });
  try {
    const page = await browser.newPage();
    await page.goto(process.env.FRONTEND_URL || 'http://127.0.0.1:3000');
    const library = page.getByLabel('Library', { exact: true });
    const input = page.getByLabel('Question', { exact: true });
    const ask = page.getByRole('button', { name: 'Ask', exact: true });
    await library.selectOption('nara-597821-ocr-pilot');
    const evidence = { evidence_id: 'e1', title: null, passage: 'Reported lights.',
      page_start: 1, page_end: 1, extraction_ok: false, asset_type: 'derived_pdf',
      source: { collection_id: 'nara-597821-ocr-pilot', original_filename: 'case.derived.pdf', asset_url: '/api/assets/test-asset?collection_id=nara-597821-ocr-pilot' },
      source_pages: [{ case_naid: '28929106', object_id: '28929109', case_page_number: 3,
        pdf_page_number: 1, verification_status: 'unverified',
        nara_object: { objectUrl: 'https://catalog.archives.gov/source.jpg' } }] };
    const response = { question: 'Lights?', status: 'answered', evidence: [evidence],
      answer: { text: 'The report describes lights.', citations: [{ evidence_id: 'e1' }] } };
    let release;
    let gate = Promise.resolve();
    await page.route('**/api/ask', async route => {
      assert.deepEqual(route.request().postDataJSON(), { question: 'Lights?', collection_id: 'nara-597821-ocr-pilot' });
      await gate;
      await route.fulfill({ json: response });
    });
    await input.fill(' Lights? ');
    await ask.click();
    await page.locator('summary').click();
    assert(await page.getByText('Collection: Project Blue Book', { exact: true }).isVisible());
    assert(await page.getByText('Original case-page number: 3 · Derived PDF page: 1', { exact: false }).isVisible());
    assert(await page.getByText('Case NAID: 28929106 · Object ID: 28929109', { exact: false }).isVisible());
    assert(await page.getByText('Unverified OCR', { exact: true }).isVisible());
    assert.equal(await page.getByRole('link', { name: 'Open locally derived PDF' }).getAttribute('href'), '/api/assets/test-asset?collection_id=nara-597821-ocr-pilot#page=1');
    assert.equal(await page.getByRole('link', { name: 'Open original NARA JPG' }).getAttribute('href'), evidence.source_pages[0].nara_object.objectUrl);
    assert.equal(await page.getByRole('link', { name: 'Open original PDF', exact: true }).count(), 0);
    assert(await page.getByRole('button', { name: 'Yes', exact: true }).isVisible());
    for (const unsafe of ['javascript:alert(1)', 'https://catalog.archives.gov.evil.test/a.jpg']) {
      evidence.source_pages[0].nara_object.objectUrl = unsafe;
      await ask.click();
      await page.locator('summary').click();
      assert(await page.getByText('Original NARA JPG unavailable.', { exact: true }).isVisible());
    }
    gate = new Promise(resolve => { release = resolve; });
    await ask.click();
    await page.getByText('Searching records and preparing an answer…', { exact: true }).waitFor();
    await library.selectOption('nara-493468575');
    release();
    await page.unrouteAll({ behavior: 'wait' });
    assert.equal(await input.inputValue(), '');
    assert.equal(await page.locator('summary').count(), 0);
    assert.equal(await page.getByRole('button', { name: 'Yes', exact: true }).count(), 0);
    if (process.env.LIVE_ASK) {
      await library.selectOption('nara-597821-ocr-pilot');
      await input.fill('What did the Ernest Harmon AFB report say about a flash and a hand burn?');
      const pending = page.waitForResponse(r => r.url().endsWith('/api/ask'), { timeout: 180000 });
      await ask.click();
      const result = await pending;
      assert.equal(result.status(), 200);
      const body = await result.json();
      assert.equal(body.status, 'answered');
      await page.locator('summary').first().click();
      await page.getByText('Unverified OCR', { exact: true }).first().waitFor();
      const cited = body.evidence.find(e => e.evidence_id === body.answer.citations[0].evidence_id);
      assert.equal(cited.source.collection_id, 'nara-597821-ocr-pilot');
      const crypto = require('node:crypto');
      for (const [name, hash] of [['Open locally derived PDF', cited.source.sha256],
        ['Open original NARA JPG', cited.source_pages[0].sha256]]) {
        const href = await page.getByRole('link', { name }).first().getAttribute('href');
        const asset = await page.request.get(new URL(href, page.url()).href);
        assert.equal(asset.status(), 200);
        assert.equal(crypto.createHash('sha256').update(await asset.body()).digest('hex'), hash);
      }
      const fs = require('node:fs');
      if (process.env.ASK_OUTPUT) fs.writeFileSync(process.env.ASK_OUTPUT, JSON.stringify(body, null, 2));
      console.log('PASS live Qwen Ask, cited source rendering and original JPG/derived PDF hashes.');
    }
    console.log('PASS Ask collection filter, Blue Book citation provenance, safe links and in-flight library reset.');
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
