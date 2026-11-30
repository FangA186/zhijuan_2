"""Desktop check: empty textbook card renders a stack and opens the selector."""
import asyncio, json
from pathlib import Path
from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent
CHROME = ('/Users/fangzengxing/Library/Caches/ms-playwright/chromium-1228/chrome-mac-arm64/'
          'Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing')
URL = 'http://localhost:3000/?session=b93a9e52-f10e-548d-b8d3-a7f30f89a28d'


async def main():
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(executable_path=CHROME, headless=True)
        page = await (await browser.new_context(viewport={'width': 1440, 'height': 900})).new_page()
        console, failed = [], []
        page.on('console', lambda m: console.append(m.text) if m.type == 'error' else None)
        page.on('requestfailed', lambda r: failed.append(r.url[:120]))
        await page.goto(URL, wait_until='networkidle', timeout=90000)
        await page.wait_for_timeout(2500)
        result = {
            'empty_card': await page.locator('.wb-textbook-empty').count(),
            'covers': await page.locator('.wb-textbook-empty .wb-stacked-cover').count(),
            'choose_button': await page.locator('button[aria-label="选择教材"]').count(),
            'labels': (await page.locator('.wb-textbook-empty').inner_text()).replace('\n', ' | '),
            'reference_covers': await page.locator('.wb-reference-source-card .wb-source-playing-card').count(),
            'overflow': await page.evaluate('document.documentElement.scrollWidth - window.innerWidth'),
            'console_errors': console, 'request_failed': failed,
        }
        await page.get_by_role('button', name='选择教材').click()
        await page.wait_for_timeout(800)
        result['dialog_open'] = await page.get_by_role('button', name='关闭教材与范围').count() > 0
        await page.screenshot(path=str(HERE / 'textbook-stack-dialog.png'))
        await page.get_by_role('button', name='关闭教材与范围').click()
        await page.wait_for_timeout(500)
        await page.screenshot(path=str(HERE / 'textbook-stack-desktop.png'))
        await browser.close()
        (HERE / 'textbook-card.json').write_text(json.dumps(result, ensure_ascii=False, indent=1))
        print(json.dumps(result, ensure_ascii=False)[:500])


asyncio.run(main())
