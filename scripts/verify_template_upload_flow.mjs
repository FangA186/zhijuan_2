import { createRequire } from 'module';
const require = createRequire('/Users/fangzengxing/.npm/_npx/e41f203b7505f1fb/node_modules/playwright/package.json');
const { chromium } = require('playwright');

async function verify() {
  console.log('Starting template upload and initial unimported state verification in wizard...');
  const browser = await chromium.launch({
    headless: true,
    executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  });
  const context = await browser.newContext();
  const page = await context.newPage({ viewport: { width: 1440, height: 900 } });

  try {
    await page.goto('http://localhost:3000/?view=setup', { waitUntil: 'networkidle', timeout: 15000 });
    console.log('Navigated to setup page.');
    await page.waitForTimeout(600);

    // 1. Open textbook modal and switch subject to 语文
    console.log('Opening textbook modal to pick 语文...');
    const changeTextbookBtn = page.locator('button:has-text("更改教材版本")').first();
    await changeTextbookBtn.click();
    await page.waitForTimeout(600);

    // Select 语文 in subject dropdown
    const subjectSelect = page.locator('select:has(option[value="语文"])');
    await subjectSelect.selectOption('语文');
    await page.waitForTimeout(600);

    // Pick first Chinese textbook
    const chooseBookBtn = page.locator('button:has-text("确认选用此教材")').first();
    await chooseBookBtn.click();
    await page.waitForTimeout(600);

    // If scope switch dialog appears, confirm it
    const confirmSwitchBtn = page.locator('button:has-text("确认切换"), button:has-text("清空旧范围并切换")').first();
    if ((await confirmSwitchBtn.count()) > 0) {
      console.log('Confirming scope switch...');
      await confirmSwitchBtn.click();
      await page.waitForTimeout(600);
    }

    // 2. Click "下一步" to enter Step 2 (Scope)
    console.log('Clicking 下一步 to proceed to Step 2...');
    const nextBtn = page.locator('button:has-text("下一步")').first();
    await nextBtn.click();
    await page.waitForTimeout(600);

    // 3. Verify "试卷结构与大题题型"
    const structureSection = page.locator('text=试卷结构与大题题型').first();
    await structureSection.waitFor({ timeout: 5000 });
    console.log('Found 试卷结构与大题题型 section.');

    // 4. Verify unimported empty state: "尚未导入试卷模板"
    const unimportedPrompt = page.locator('text=尚未导入试卷模板').first();
    const hasUnimportedPrompt = (await unimportedPrompt.count()) > 0;
    console.log('Unimported prompt visible:', hasUnimportedPrompt);
    if (!hasUnimportedPrompt) {
      throw new Error('Expected unimported prompt "尚未导入试卷模板" to be visible when no template is applied');
    }

    // 5. Verify "上传试卷模板 (支持多图)" button exists
    const uploadBtn = page.locator('button:has-text("上传试卷模板 (支持多图)")').first();
    const hasUploadBtn = (await uploadBtn.count()) > 0;
    console.log('Upload button visible:', hasUploadBtn);
    if (!hasUploadBtn) {
      throw new Error('Expected button "上传试卷模板 (支持多图)" to be present');
    }

    // 6. Open template modal
    console.log('Opening template modal...');
    await uploadBtn.click();
    await page.waitForTimeout(800);

    const modalTitle = page.locator('text=试卷模板与参考示例').first();
    await modalTitle.waitFor({ timeout: 5000 });
    console.log('Template modal opened successfully.');

    // Check file input attributes for multi-image support
    const fileInput = page.locator('input[type="file"]').first();
    const acceptAttr = await fileInput.getAttribute('accept');
    const multipleAttr = await fileInput.getAttribute('multiple');
    console.log('File input accept:', acceptAttr);
    console.log('File input multiple:', multipleAttr !== null);

    if (!acceptAttr || !acceptAttr.includes('image')) {
      throw new Error('Expected file input to accept images');
    }
    if (multipleAttr === null) {
      throw new Error('Expected file input to have multiple attribute for multi-image upload');
    }

    // Close modal
    const closeBtn = page.locator('button:has-text("关闭"), button:has-text("取消")').first();
    if ((await closeBtn.count()) > 0) {
      await closeBtn.click();
    } else {
      await page.keyboard.press('Escape');
    }
    await page.waitForTimeout(600);

    // 7. Test fallback button: "暂不上传，使用学科标准结构"
    const fallbackBtn = page.locator('button:has-text("暂不上传，使用学科标准结构")').first();
    if ((await fallbackBtn.count()) > 0) {
      console.log('Clicking 暂不上传，使用学科标准结构...');
      await fallbackBtn.click();
      await page.waitForTimeout(800);

      const appliedBadge = page.locator('text=已套用：').first();
      const hasAppliedBadge = (await appliedBadge.count()) > 0;
      console.log('Applied badge visible:', hasAppliedBadge);

      const changeBtn = page.locator('button:has-text("更换/重新上传模板")').first();
      const hasChangeBtn = (await changeBtn.count()) > 0;
      console.log('Change template button visible:', hasChangeBtn);

      if (!hasAppliedBadge || !hasChangeBtn) {
        throw new Error('Expected applied badge and change button after applying template');
      }
    }

    console.log('All browser verification checks PASSED successfully!');
  } catch (err) {
    console.error('Browser verification failed:', err);
    process.exitCode = 1;
  } finally {
    await browser.close();
  }
}

verify();
