"""Landing smoke: the built workbench loads without page errors after the listening changes."""
import asyncio, json
from pathlib import Path
from playwright.async_api import async_playwright

CHROME = ('/Users/fangzengxing/Library/Caches/ms-playwright/chromium-1228/chrome-mac-arm64/'
          'Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing')
HERE = Path(__file__).resolve().parent

async def main():
    errors, failed = [], []
    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=CHROME, headless=True)
        page = await browser.new_page(viewport={'width': 1440, 'height': 1000})
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('requestfailed', lambda r: failed.append(r.url) if '/v1/' in r.url else None)
        await page.goto('http://127.0.0.1:3000/', wait_until='networkidle', timeout=30000)
        title = await page.title()
        text = (await page.locator('body').inner_text())[:600]
        await page.screenshot(path=str(HERE / 'browser-landing.png'), full_page=False)
        await browser.close()
    print(json.dumps({'title': title, 'body_excerpt': text, 'page_errors': errors,
                      'failed_v1_requests': failed}, ensure_ascii=False, indent=1))

asyncio.run(main())
