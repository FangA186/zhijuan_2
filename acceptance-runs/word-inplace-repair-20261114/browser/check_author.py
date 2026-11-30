"""R3/R4 acceptance: 命题人 branches, read-only role, refresh, desktop and 390."""
import asyncio
import json
from hashlib import sha256
from pathlib import Path
from docx import Document
from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent
CHROME = ('/Users/fangzengxing/Library/Caches/ms-playwright/chromium-1228/chrome-mac-arm64/'
          'Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing')
URL = 'http://localhost:3000/?session=4058bcab-da02-5c69-81f9-35cd8015309c'
API = 'http://127.0.0.1:8000/v1/workbench/sessions/4058bcab-da02-5c69-81f9-35cd8015309c/paper'
BRANCHES = {
    'custom': '陆良一中 陈燕文',
    'blank': None,
    'source': None,
}


async def open_editor(page):
    await page.goto(URL, wait_until='networkidle', timeout=90000)
    await page.wait_for_timeout(2500)
    await page.get_by_text('编辑', exact=True).first.click(timeout=15000)
    await page.wait_for_timeout(2000)


async def author_state(page):
    await page.get_by_role('button', name='卷头署名').click()
    await page.wait_for_timeout(1200)
    dialog = page.locator('dialog[open]').first
    state = {'dialog': await dialog.is_visible(),
             'text': (await dialog.inner_text())[:300] if await dialog.count() else ''}
    return dialog, state


async def set_branch(page, mode, name):
    await page.get_by_role('button', name='卷头署名').click()
    await page.wait_for_timeout(1000)
    dialog = page.locator('dialog[open]').first
    labels = {'source': '沿用原卷署名', 'custom': '填写新署名', 'blank': '留空'}
    await dialog.get_by_text(labels[mode], exact=False).first.click()
    if mode == 'custom':
        field = page.get_by_role('textbox', name='新署名')
        await field.fill(name)
    await page.get_by_role('button', name='保存署名').click()
    await page.wait_for_timeout(2500)
    text = await dialog.inner_text()
    await page.screenshot(path=str(HERE / f'{page.viewport_size["width"]}-author-{mode}.png'))
    await page.get_by_label('关闭工具面板').click()
    await page.wait_for_timeout(600)
    return text


async def generate_word(page, tag):
    await page.get_by_role('button', name='打印预览').click()
    await page.wait_for_timeout(800)
    download_path = HERE / f'{page.viewport_size["width"]}-{tag}.docx'
    async with page.expect_download(timeout=120000) as info:
        await page.get_by_role('button', name='Word 预览').click()
    download = await info.value
    await download.save_as(str(download_path))
    await page.wait_for_timeout(1200)
    dialog_text = await page.locator('dialog[open]').first.inner_text()
    await page.screenshot(path=str(HERE / f'{page.viewport_size["width"]}-{tag}-done.png'))
    await page.get_by_label('关闭工具面板').click()
    await page.wait_for_timeout(400)
    return download, download_path, dialog_text


def docx_facts(path):
    document = Document(str(path))
    lines = [paragraph.text for paragraph in document.paragraphs]
    author = next((line for line in lines if line.startswith('命题人')), None)
    q1 = next((paragraph for paragraph in document.paragraphs if paragraph.text.startswith('1．')), None)
    return {'bytes': path.stat().st_size, 'author': author,
            'title_lines': lines[:4], 'question_paragraphs': len(lines),
            'q1_indent': str(q1.paragraph_format.left_indent) if q1 else None,
            'q1_space_before': str(q1.paragraph_format.space_before) if q1 else None,
            'q1_sizes': [run.font.size.pt if run.font.size else None for run in q1.runs] if q1 else None}


def server_job():
    import urllib.request
    with urllib.request.urlopen(API) as response:
        paper = json.loads(response.read())
    job = (paper.get('layout') or {}).get('job') or {}
    return {'header_revision': job.get('header_revision'), 'candidate_sha256': job.get('candidate_sha256'),
            'quality': (job.get('quality') or {}).get('status'),
            'checks_id': (job.get('quality') or {}).get('checks_id'),
            'stored_author': (((paper.get('spec') or {}).get('paper_header') or {}).get('author') or {})}


async def run_viewport(browser, width, height, branches):
    context = await browser.new_context(viewport={'width': width, 'height': height}, accept_downloads=True)
    page = await context.new_page()
    console, failed, network = [], [], []
    page.on('console', lambda message: console.append(message.text) if message.type == 'error' else None)
    page.on('requestfailed', lambda request: failed.append(request.url[:140]))
    page.on('response', lambda response: network.append({'method': response.request.method,
        'url': response.url.split('8000')[-1][:90], 'status': response.status})
        if '/v1/workbench' in response.url else None)
    await open_editor(page)
    result = {'viewport': [width, height], 'branches': {}, 'console_errors': console,
              'request_failed': failed}
    for mode in branches:
        text = await set_branch(page, mode, BRANCHES[mode])
        assert mode in text or '署名已保存' in text, text
        download, path, dialog_text = await generate_word(page, mode)
        facts = docx_facts(path)
        job = server_job()
        result['branches'][mode] = {'dialog_after_save': text[:220], 'dialog_after_generate': dialog_text[:220],
                                    'suggested': download.suggested_filename, 'docx': facts, 'server': job,
                                    'sha_matches': sha256(path.read_bytes()).hexdigest() == job['candidate_sha256']}
    await page.reload(wait_until='networkidle')
    await page.wait_for_timeout(2500)
    await page.get_by_text('编辑', exact=True).first.click()
    await page.wait_for_timeout(2000)
    dialog, state = await author_state(page)
    stored = server_job()['stored_author']
    result['refresh'] = {'text': state['text'][:220], 'stored_author': stored}
    result['persisted'] = bool(stored.get('mode'))
    await page.get_by_label('关闭工具面板').click()
    # read-only role: header panel and Word generation must be disabled with a reason.
    await page.get_by_label('当前角色视图').select_option('reviewer')
    await page.wait_for_timeout(1500)
    result['readonly'] = await readonly_state(page)
    result['network'] = [entry for entry in network if 'layout-jobs' in entry['url']
                         or 'paper-header' in entry['url']][-12:]
    result['overflow'] = await page.evaluate('document.documentElement.scrollWidth - window.innerWidth')
    await page.screenshot(path=str(HERE / f'{width}-readonly.png'))
    await context.close()
    return result


async def readonly_state(page):
    await page.get_by_role('button', name='卷头署名').click()
    await page.wait_for_timeout(1000)
    dialog = page.locator('dialog[open]').first
    disabled = []
    for label in ('沿用原卷署名', '填写新署名', '留空'):
        radio = dialog.get_by_role('radio').first
        disabled.append(await radio.is_disabled())
    save_disabled = await page.get_by_role('button', name='保存署名').is_disabled()
    reason = await dialog.inner_text() if await dialog.count() else ''
    await page.get_by_label('关闭工具面板').click()
    await page.wait_for_timeout(400)
    await page.get_by_role('button', name='打印预览').click()
    await page.wait_for_timeout(800)
    word_disabled = await page.get_by_role('button', name='Word 预览').is_disabled()
    preview_text = await page.locator('dialog[open]').first.inner_text() if await page.locator('dialog[open]').count() else ''
    return {'radio_disabled': any(disabled), 'save_disabled': save_disabled,
            'reason_visible': '只读' in reason or '教师' in reason,
            'word_disabled': word_disabled, 'preview_text': preview_text[:200]}


async def main():
    HERE.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(executable_path=CHROME, headless=True)
        desktop = await run_viewport(browser, 1440, 900, ('custom', 'blank', 'source'))
        narrow = await run_viewport(browser, 390, 844, ('custom',))
        await browser.close()
    (HERE / 'author-acceptance.json').write_text(json.dumps([desktop, narrow], ensure_ascii=False, indent=1))
    print('desktop persisted', desktop['persisted'], 'readonly', desktop['readonly'])
    print('branches', [item['docx']['author'] for item in desktop['branches'].values()])
    print('narrow', narrow['persisted'], narrow['branches']['custom']['docx']['author'], 'overflow', narrow['overflow'])


if __name__ == '__main__':
    asyncio.run(main())
