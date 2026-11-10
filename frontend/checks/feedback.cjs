// Uses the same external Playwright Core tooling as citations.cjs.
// Optional FEEDBACK_LOG verifies a real proxied submission to an isolated backend.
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
    const answered = {
      question: 'Original question?', status: 'answered',
      answer: { text: 'Reported lights.\nSecond line.', citations: [{ evidence_id: 'e1' }] },
      evidence: [{ evidence_id: 'e1', title: null, passage: 'Reported lights.',
        page_start: 1, page_end: 1, source: { original_filename: 'test.pdf' } }],
    };
    let result = answered;
    await page.route('**/api/ask', route => route.fulfill({ json: result }));
    const ask = page.getByRole('button', { name: 'Ask', exact: true });
    const input = page.getByLabel('Question', { exact: true });
    const section = page.getByRole('region', { name: 'Answer feedback' });
    await input.fill('Original question?');
    async function showAnswer() {
      await ask.click();
      await section.waitFor();
      assert(await section.getByRole('button', { name: 'Yes', exact: true }).isEnabled());
    }
    await showAnswer();
    assert(await section.getByText('Does the cited evidence support this answer?', { exact: true }).isVisible());
    assert.equal(await section.locator('input, textarea').count(), 0);
    // Editing the form must not change the logged question for the displayed answer.
    await input.fill('Edited question not yet submitted');
    let requests = [];
    let release;
    let gate = new Promise(resolve => { release = resolve; });
    let fail = false;
    await page.route('**/api/feedback', async route => {
      requests.push(route.request().postDataJSON());
      await gate;
      await route.fulfill({ status: fail ? 503 : 201, json: { status: 'saved' } });
    });
    await section.getByRole('button', { name: 'Yes', exact: true }).click();
    await section.getByText('Saving feedback…', { exact: true }).waitFor();
    assert.equal(await section.locator('button:disabled').count(), 3);
    // A second dispatched click is also guarded before the response arrives.
    await section.getByRole('button', { name: 'No', exact: true }).dispatchEvent('click');
    release();
    await section.getByText('Thank you. Your feedback was saved.', { exact: true }).waitFor();
    assert.equal(requests.length, 1);
    assert.deepEqual(requests[0], {
      question: answered.question, answer: answered.answer.text, feedback: 'yes', cited_evidence_ids: ['e1'],
    });
    assert.equal(await section.locator('button:disabled').count(), 3);
    for (const [label, value] of [['Partially', 'partial'], ['No', 'no']]) {
      await showAnswer();
      await section.getByRole('button', { name: label, exact: true }).click();
      await section.getByText('Thank you. Your feedback was saved.', { exact: true }).waitFor();
      assert.equal(requests.at(-1).feedback, value);
    }
    await showAnswer();
    fail = true;
    await section.getByRole('button', { name: 'Yes', exact: true }).click();
    await section.getByRole('alert').waitFor();
    assert.equal(await section.locator('button:disabled').count(), 0);
    fail = false;
    await section.getByRole('button', { name: 'Yes', exact: true }).click();
    await section.getByText('Thank you. Your feedback was saved.', { exact: true }).waitFor();

    if (process.env.FEEDBACK_LOG) {
      await page.unroute('**/api/feedback');
      await showAnswer();
      const responsePromise = page.waitForResponse(response => response.url().endsWith('/api/feedback'));
      await section.getByRole('button', { name: 'Partially', exact: true }).click();
      assert.equal((await responsePromise).status(), 201);
      await section.getByText('Thank you. Your feedback was saved.', { exact: true }).waitFor();
      const lines = require('node:fs').readFileSync(process.env.FEEDBACK_LOG, 'utf8').trim().split('\n');
      assert.equal(lines.length, 1);
      const entry = JSON.parse(lines[0]);
      assert.equal(entry.question, answered.question);
      assert.equal(entry.answer, answered.answer.text);
      assert.equal(entry.feedback, 'partial');
      assert.deepEqual(entry.cited_evidence_ids, ['e1']);
      assert(entry.model && entry.timestamp.endsWith('+00:00'));
      assert.equal(entry.comment, null);
    }
    result = { question: 'Unknown?', status: 'insufficient_evidence', evidence: [], insufficient_evidence_reason: 'No evidence.' };
    await ask.click();
    await page.getByText('No evidence.', { exact: true }).waitFor();
    assert.equal(await section.count(), 0);
    assert.deepEqual(errors, []);
    console.log('PASS feedback values, payload, pending/saved duplicate prevention, acknowledgment, new-answer reset, failure/retry, abstention' + (process.env.FEEDBACK_LOG ? ', real Next.js → FastAPI → JSONL submission.' : ' (mocked API).'));
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
