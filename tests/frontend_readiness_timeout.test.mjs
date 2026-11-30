import assert from 'node:assert/strict';
import { createRequire } from 'node:module';

const require = createRequire('/Users/fangzengxing/.npm/_npx/e41f203b7505f1fb/node_modules/playwright/package.json');
const { chromium } = require('playwright');
const browser = await chromium.launch({ headless: true, executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' });

try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const pageErrors = [];
  page.on('pageerror', error => pageErrors.push(String(error)));
  await page.addInitScript(() => {
    const originalFetch = window.fetch.bind(window);
    window.fetch = (input, init) => {
      const url = String(input);
      if (!url.endsWith('/readyz') && !url.endsWith('/exams/current/spec')) return originalFetch(input, init);
      return new Promise((_, reject) => {
        init?.signal?.addEventListener('abort', () => reject(new DOMException('Timed out', 'AbortError')), { once: true });
      });
    };
  });
  await page.goto('http://localhost:3000/?view=setup', { waitUntil: 'domcontentloaded' });
  await page.getByRole('button', { name: '重新读取草稿' }).waitFor({ timeout: 12000 });
  const text = await page.locator('body').innerText();
  assert.match(text, /读取试卷草稿失败/);
  assert.doesNotMatch(text, /正在准备备课出卷工作台|检测中/);
  assert.equal(pageErrors.length, 0, pageErrors.join('\n'));
  console.log('PASS: stalled readyz/spec requests become visible failure and retry');
} finally {
  await browser.close();
}
