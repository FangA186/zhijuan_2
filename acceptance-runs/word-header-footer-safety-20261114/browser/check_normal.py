"""Normal-sample web verification: real page generation/download and server hash match."""
import asyncio, json, urllib.request
from hashlib import sha256
from pathlib import Path
from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent
CHROME = ('/Users/fangzengxing/Library/Caches/ms-playwright/chromium-1228/chrome-mac-arm64/'
          'Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing')
SID = '4058bcab-da02-5c69-81f9-35cd8015309c'
URL = 'http://localhost:3000/?session=' + SID
PAPER = 'http://127.0.0.1:8000/v1/workbench/sessions/' + SID + '/paper'


def paper_json():
    with urllib.request.urlopen(PAPER) as response:
        return json.loads(response.read())


async def main():
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(executable_path=CHROME, headless=True)
        context = await browser.new_context(viewport={'width': 1440, 'height': 900}, accept_downloads=True)
        page = await context.new_page()
        console, failed, network = [], [], []
        page.on('console', lambda message: console.append(message.text) if message.type == 'error' else None)
        page.on('requestfailed', lambda request: failed.append(request.url[:140]))
        page.on('response', lambda response: network.append({'url': response.url.split('8000')[-1][:90],
            'status': response.status}) if '/v1/workbench' in response.url else None)
        await page.goto(URL, wait_until='networkidle', timeout=90000)
        await page.wait_for_timeout(2500)
        await page.get_by_text('编辑', exact=True).first.click(timeout=15000)
        await page.wait_for_timeout(2000)
        await page.get_by_role('button', name='打印预览').click()
        await page.wait_for_timeout(1000)
        async with page.expect_download(timeout=120000) as info:
            await page.get_by_role('button', name='Word 预览').click()
        download = await info.value
        path = HERE / 'normal-sample-web.docx'
        await download.save_as(str(path))
        await page.wait_for_timeout(1200)
        preview = await page.locator('dialog[open]').first.inner_text()
        await page.screenshot(path=str(HERE / 'normal-sample-web.png'))
        paper = paper_json()
        job = (paper.get('layout') or {}).get('job') or {}
        result = {'suggested': download.suggested_filename, 'bytes': path.stat().st_size,
                  'sha256': sha256(path.read_bytes()).hexdigest(),
                  'server_candidate': job.get('candidate_sha256'),
                  'sha_matches': sha256(path.read_bytes()).hexdigest() == job.get('candidate_sha256'),
                  'job_status': job.get('status'), 'job_format': job.get('format'),
                  'header_revision': job.get('header_revision'),
                  'stored_author': (((paper.get('spec') or {}).get('paper_header') or {}).get('author') or {}),
                  'quality': job.get('quality'), 'preview_text': preview[:240],
                  'console_errors': console, 'request_failed': failed,
                  'network': [n for n in network if 'layout-jobs' in n['url'] or 'paper-header' in n['url']][-10:],
                  'overflow': await page.evaluate('document.documentElement.scrollWidth - window.innerWidth')}
        (HERE / 'normal-sample.json').write_text(json.dumps(result, ensure_ascii=False, indent=1))
        await browser.close()
        print(json.dumps(result, ensure_ascii=False)[:400])


asyncio.run(main())
