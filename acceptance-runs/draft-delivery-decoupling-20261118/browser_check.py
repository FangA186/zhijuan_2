"""Desktop check: recovered draft opens in editing without a model request."""
import asyncio, json
from pathlib import Path
from playwright.async_api import async_playwright

CHROME = ('/Users/fangzengxing/Library/Caches/ms-playwright/chromium-1228/chrome-mac-arm64/'
          'Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing')
SID = '2e357637-4118-5615-88a9-f0777268d4d4'
HERE = Path(__file__).resolve().parent

async def main():
    errors, mutations = [], []
    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=CHROME, headless=True)
        page = await browser.new_page(viewport={'width': 1440, 'height': 1000})
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('request', lambda r: mutations.append((r.method, r.url))
                if '/v1/' in r.url and r.method not in ('GET', 'HEAD', 'OPTIONS') else None)
        await page.goto(f'http://127.0.0.1:3000/?session={SID}', wait_until='networkidle', timeout=45000)
        await page.wait_for_timeout(2000)
        text = await page.locator('body').inner_text()
        answer = await page.evaluate("""() => {
          const nav = [...document.querySelectorAll('nav *, [role=tab], button')].map(n => n.textContent || '');
          return {nav: nav.filter(Boolean).slice(0, 40), url: location.href};
        }""")
        await page.screenshot(path=str(HERE / 'draft-editing.png'), full_page=False)
        await browser.close()
    print(json.dumps({
        'url': answer['url'],
        'has_edit_step': '初稿编辑' in text,
        'has_question_4': '观察营要为几处景物制作' in text,
        'has_title': '小学三年级上册语文第五、六单元测试卷' in text,
        'body_excerpt': text[:500],
        'page_errors': errors,
        'non_get_v1_requests': mutations,
    }, ensure_ascii=False, indent=1))

asyncio.run(main())
