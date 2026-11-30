"""Real-browser acceptance for the Word-only in-place replacement dialog.

Run after `npm run build --prefix apps/web` and a running local web/API/worker:
  .venv/bin/python acceptance-runs/word-inplace-20261114/browser/check_page.py
"""
import asyncio
import json
from hashlib import sha256
from pathlib import Path

from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent
CHROME = ('/Users/fangzengxing/Library/Caches/ms-playwright/chromium-1228/chrome-mac-arm64/'
          'Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing')
URL = 'http://localhost:3000/?session=4058bcab-da02-5c69-81f9-35cd8015309c'
EXPECTED = ('命题人：________', '共页数待核对', '共27个小题', '新题', '一元二次方程')


async def open_editor(page):
    await page.goto(URL, wait_until='networkidle', timeout=90000)
    await page.wait_for_timeout(2500)
    await page.get_by_text('编辑', exact=True).first.click(timeout=15000)
    await page.wait_for_timeout(2500)
    await page.get_by_role('button', name='打印预览').first.click(timeout=15000)
    await page.wait_for_timeout(1500)


async def dialog_state(page):
    dialog = page.locator('dialog[open]').first
    return {
        'dialog_visible': await dialog.is_visible(),
        'word_disabled': await page.get_by_role('button', name='Word 预览').is_disabled(),
        'pdf_disabled': await page.get_by_role('button', name='PDF 预览').is_disabled(),
        'pdf_text': (await page.get_by_role('button', name='PDF 预览').inner_text()).strip(),
        'text': (await dialog.inner_text())[:800] if await dialog.count() else '',
    }


async def run_viewport(browser, name, width, height):
    context = await browser.new_context(viewport={'width': width, 'height': height},
                                        accept_downloads=True)
    page = await context.new_page()
    console_errors, failed, network = [], [], []
    page.on('console', lambda message: console_errors.append(message.text)
            if message.type == 'error' else None)
    page.on('requestfailed', lambda request: failed.append(request.url[:160]))
    page.on('response', lambda response: network.append({
        'method': response.request.method, 'url': response.url.split('3000')[-1][:120],
        'status': response.status}) if '/v1/workbench' in response.url else None)
    await open_editor(page)
    state = await dialog_state(page)
    await page.screenshot(path=str(HERE / f'{name}-dialog.png'))
    overflow = await page.evaluate('document.documentElement.scrollWidth - window.innerWidth')
    download_path = HERE / f'{name}-word.docx'
    if not state['word_disabled']:
        async with page.expect_download(timeout=120000) as info:
            await page.get_by_role('button', name='Word 预览').click()
        download = await info.value
        await download.save_as(str(download_path))
    await page.wait_for_timeout(1500)
    after = (await page.locator('dialog[open]').first.inner_text())[:600] \
        if await page.locator('dialog[open]').count() else ''
    await page.screenshot(path=str(HERE / f'{name}-after-download.png'))
    result = {'viewport': [width, height], 'before': state, 'after_text': after,
              'horizontal_overflow_px': overflow, 'console_errors': console_errors[:10],
              'request_failed': failed[:10],
              'network': [entry for entry in network if 'layout-jobs' in entry['url']
                          or 'preview' in entry['url']][-10:]}
    if download_path.exists():
        data = download_path.read_bytes()
        import urllib.request
        with urllib.request.urlopen(
                'http://127.0.0.1:8000/v1/workbench/sessions/'
                '4058bcab-da02-5c69-81f9-35cd8015309c/paper') as response:
            projected = json.loads(response.read())
        job = (projected.get('layout') or {}).get('job') or {}
        result['download'] = {'bytes': len(data), 'sha256': sha256(data).hexdigest(),
                              'suggested_filename': download.suggested_filename,
                              'server_candidate_sha256': job.get('candidate_sha256'),
                              'server_quality': (job.get('quality') or {}).get('status'),
                              'server_checks_id': (job.get('quality') or {}).get('checks_id'),
                              'server_format': job.get('format'),
                              'sha_matches_server': job.get('candidate_sha256') == sha256(data).hexdigest()}
        from docx import Document
        from io import BytesIO
        document = Document(BytesIO(data))
        text = '\n'.join(paragraph.text for paragraph in document.paragraphs)
        result['checks'] = {token: token in text for token in EXPECTED}
        result['header_lines'] = text.splitlines()[:5]
    await context.close()
    return result


async def main():
    HERE.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(executable_path=CHROME, headless=True)
        results = []
        for name, width, height in (('desktop', 1440, 900), ('narrow', 390, 844)):
            results.append(await run_viewport(browser, name, width, height))
        await browser.close()
    (HERE / 'browser-result.json').write_text(json.dumps(results, ensure_ascii=False, indent=1))
    print(json.dumps(results, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    asyncio.run(main())
