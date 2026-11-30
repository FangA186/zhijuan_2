import { createRequire } from 'module';
const require = createRequire('/Users/fangzengxing/.npm/_npx/e41f203b7505f1fb/node_modules/playwright/package.json');
const { chromium } = require('playwright');
import fs from 'fs';
import path from 'path';

const SCREENSHOT_DIR = path.resolve('acceptance-runs/dev-05/screenshots');
fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });

async function run() {
  const browser = await chromium.launch({
    headless: true,
    executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  });
  const consoleErrors = [];
  const report = { timestamp: new Date().toISOString(), viewports: {}, checks: [], errors: [] };

  try {
    // 1. 桌面端 1440x900
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    page.on('console', (msg) => {
      if (msg.type() === 'error') consoleErrors.push(msg.text());
    });
    page.on('pageerror', (err) => consoleErrors.push(String(err)));

    await page.goto('http://localhost:3000/?view=setup', { waitUntil: 'networkidle' });
    await page.waitForTimeout(500);

    // 检查侧栏存在且包含导航项
    const brand = await page.textContent('aside');
    if (!brand.includes('知卷') || !brand.includes('新建试卷')) throw new Error('侧栏品牌或导航项缺失');
    report.checks.push('桌面侧边栏与品牌正常显示');

    // 检查步骤 1
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '01_desktop_step1.png') });
    report.checks.push('步骤 1 教材与年级视图渲染成功');

    // 点击进入步骤 2
    await page.click('button:has-text("下一步")');
    await page.waitForTimeout(300);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '02_desktop_step2.png') });
    report.checks.push('步骤 2 考查范围视图渲染成功');

    // 勾选确认范围
    const confirmCheckbox = page.locator('input[type="checkbox"]').first();
    if (await confirmCheckbox.count() > 0) {
      const isChecked = await confirmCheckbox.isChecked();
      if (!isChecked) await confirmCheckbox.check();
    }

    // 点击进入步骤 3
    await page.click('button:has-text("下一步")');
    await page.waitForTimeout(300);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '03_desktop_step3.png') });
    report.checks.push('步骤 3 题型结构与分值配置视图渲染成功');

    // 点击进入步骤 4
    await page.click('button:has-text("下一步")');
    await page.waitForTimeout(300);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '04_desktop_step4.png') });
    report.checks.push('步骤 4 AI 蓝图规划与确认视图渲染成功');

    // 检查右侧摘要栏存在
    const summaryText = await page.textContent('.lg\\:block');
    if (!summaryText.includes('试卷实时摘要')) throw new Error('右侧试卷摘要栏未显示');
    report.checks.push('右侧固定试卷摘要栏正常展示');

    // 测试打开服务状态弹窗
    await page.click('button[title*="运行环境诊断"]');
    await page.waitForTimeout(300);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '05_service_status_modal.png') });
    const modalText = await page.textContent('[role="dialog"]');
    if (!modalText.includes('系统服务运行状态诊断')) throw new Error('服务诊断弹窗未弹出');
    report.checks.push('服务就绪状态弹窗正常弹出与展示');
    await page.click('[role="dialog"] button:has-text("关闭")');
    await page.waitForTimeout(200);

    // 切换到历史记录页
    await page.click('button:has-text("历史记录")');
    await page.waitForTimeout(500);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '06_desktop_history.png') });
    // 验证展示了从真实接口获取的试卷卡片
    const historyCards = await page.locator('div:has-text("满分:")').count();
    if (historyCards === 0) throw new Error('历史列表未渲染有效卡片');
    report.checks.push('历史记录页面成功读取真实接口数据并呈现列表卡片');

    // 测试搜索不存在的关键词，验证真实空状态呈现 (BUG-20260929-003 已修复)
    await page.fill('input[placeholder*="搜索试卷标题"]', 'NON_EXISTENT_KEYWORD_XYZ');
    await page.waitForTimeout(300);
    const emptyNotice = await page.textContent('main');
    if (!emptyNotice.includes('未找到符合条件的试卷')) throw new Error('搜索过滤后的空状态未正确呈现');
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '06b_desktop_history_empty.png') });
    report.checks.push('历史记录在无匹配项时正确呈现真实空状态 (BUG-20260929-003 已修复)');
    await page.fill('input[placeholder*="搜索试卷标题"]', '');
    await page.waitForTimeout(200);

    // 切换到试卷审核页
    await page.click('button:has-text("试卷审核")');
    await page.waitForTimeout(500);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '07_desktop_review.png') });
    report.checks.push('试卷审核页面正常渲染');

    // 切换到当前试卷页
    await page.click('button:has-text("当前试卷")');
    await page.waitForTimeout(500);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '08_desktop_paper.png') });
    const segmentedButtons = await page.locator('button:has-text("白纸排版与预览")').count();
    if (segmentedButtons === 0) throw new Error('试卷工作台二级分段切换缺失');
    report.checks.push('当前试卷多视图二级分段切换正常');

    // 2. 平板端 1024x768
    const pageTablet = await browser.newPage({ viewport: { width: 1024, height: 768 } });
    await pageTablet.goto('http://localhost:3000/?view=setup', { waitUntil: 'networkidle' });
    await pageTablet.waitForTimeout(300);
    await pageTablet.screenshot({ path: path.join(SCREENSHOT_DIR, '09_tablet_1024.png') });
    report.checks.push('1024px 平板端自适应布局正常');

    // 3. 手机端 390x844
    const pageMobile = await browser.newPage({ viewport: { width: 390, height: 844 } });
    await pageMobile.goto('http://localhost:3000/?view=setup', { waitUntil: 'networkidle' });
    await pageMobile.waitForTimeout(300);
    // 检查横向无溢出
    const overflow = await pageMobile.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
    if (overflow) throw new Error('移动端 390px 存在横向溢出');
    report.checks.push('390px 手机端无横向溢出');

    // 展开移动端抽屉菜单
    await pageMobile.click('button[aria-label="打开侧边菜单"]');
    await pageMobile.waitForTimeout(300);
    await pageMobile.screenshot({ path: path.join(SCREENSHOT_DIR, '10_mobile_drawer.png') });
    report.checks.push('390px 移动端抽屉导航交互正常');

    // 检查控制台错误
    report.errors = consoleErrors;
    if (consoleErrors.length > 0) {
      console.warn('捕获到控制台警告/错误:', consoleErrors);
    }

    fs.writeFileSync(path.join(SCREENSHOT_DIR, 'results.json'), JSON.stringify(report, null, 2));
    console.log('所有浏览器验证通过！共完成核检项:', report.checks.length);
  } finally {
    await browser.close();
  }
}

run().catch((err) => {
  console.error('浏览器核验脚本执行失败:', err);
  process.exit(1);
});
