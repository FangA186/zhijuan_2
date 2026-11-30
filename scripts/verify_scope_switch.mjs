import { createRequire } from 'module';
const require = createRequire('/Users/fangzengxing/.npm/_npx/e41f203b7505f1fb/node_modules/playwright/package.json');
const { chromium } = require('playwright');
import path from 'path';

async function main() {
  const browser = await chromium.launch({
    headless: true,
    executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto('http://localhost:3000/?view=setup', { waitUntil: 'networkidle' });
  await page.waitForTimeout(500);

  // 1. Open textbook modal
  const btn = page.locator('button:has-text("更改教材版本"), button:has-text("选择教材")').first();
  await btn.click();
  await page.waitForTimeout(800);

  // 2. Click "确认选用此教材" on a different book
  const chooseBtns = page.locator('button:has-text("确认选用此教材")');
  console.log('Choose buttons count:', await chooseBtns.count());
  await chooseBtns.first().click();
  await page.waitForTimeout(800);

  // 3. ScopeSwitchDialog should appear
  const dialogTitle = page.locator('#scope-switch-title');
  console.log('Dialog title count:', await dialogTitle.count());
  if (await dialogTitle.count() > 0) {
    console.log('Dialog title:', await dialogTitle.textContent());

    // Check for "清空旧范围并切换" button
    const resetBtn = page.locator('button:has-text("清空旧范围并切换")');
    console.log('Has reset button:', (await resetBtn.count()) > 0);
    await resetBtn.click();
    await page.waitForTimeout(600);

    // Verify topics are now 0 in the summary sidebar!
    const summaryText = await page.textContent('.lg\\:block');
    const isZero = summaryText.includes('0 个知识项');
    console.log('Summary contains 0 个知识项:', isZero);

    // Take screenshot of verified state
    await page.screenshot({ path: path.resolve('acceptance-runs/dev-05/screenshots/scope_switch_reset_verified.png') });
    console.log('Screenshot saved!');
  }

  await browser.close();
  console.log('Test finished successfully!');
}
main().catch((err) => {
  console.error(err);
  process.exit(1);
});
