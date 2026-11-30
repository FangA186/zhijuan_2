"""Browser verification: simplified topbar chrome on desktop and narrow viewports."""
import asyncio, json
from pathlib import Path
from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent
CHROME = ('/Users/fangzengxing/Library/Caches/ms-playwright/chromium-1228/chrome-mac-arm64/'
          'Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing')
SID = '4058bcab-da02-5c69-81f9-35cd8015309c'
URL = 'http://localhost:3000/?session=' + SID


async def check(page, width, height):
    console, failed, network = [], [], []
    page.on('console', lambda m: console.append(m.text) if m.type == 'error' else None)
    page.on('requestfailed', lambda r: failed.append(r.url[:120]))
    page.on('response', lambda r: network.append({'url': r.url.split('8000')[-1][:70], 'status': r.status})
            if '8000' in r.url else None)
    await page.goto(URL, wait_until='networkidle', timeout=90000)
    await page.wait_for_timeout(2500)
    # stale reviewer role from an earlier session must not lock the page
    await page.evaluate("sessionStorage.setItem('workbench-role','reviewer')")
    await page.reload(wait_until='networkidle')
    await page.wait_for_timeout(2500)
    result = {
        'viewport': [width, height],
        'topbar_new_paper': await page.locator('button[aria-label="新建试卷"]').count(),
        'topbar_role_select': await page.locator('select[aria-label="当前角色视图"]').count(),
        'topbar_history': await page.locator('button[aria-label="历史试卷"]').count(),
        'topbar_refresh': await page.locator('button[aria-label="重新读取工作台状态"]').count(),
        'utilities_trigger': await page.locator('button[aria-label="操作与记录"]').count(),
        'utilities_icon_svg': await page.locator('button[aria-label="操作与记录"] svg').count(),
        'new_paper_plus_icon_in_topbar': await page.locator('.wb-top-actions svg.lucide-plus').count(),
        'readonly_visible': await page.get_by_text('只读').count(),
        'disabled_primary_fieldset': await page.locator('fieldset[disabled]').count(),
        'role_storage_after_load': await page.evaluate("sessionStorage.getItem('workbench-role')"),
    }
    await page.get_by_role('button', name='历史试卷').click()
    await page.wait_for_timeout(800)
    result['history_dialog'] = await page.get_by_label('试卷列表和历史记录').is_visible()
    result['history_new_paper'] = await page.get_by_role('button', name='新建试卷', exact=True).count()
    await page.screenshot(path=str(HERE / ('%d-history.png' % width)))
    await page.get_by_role('button', name='收起试卷列表').click()
    await page.wait_for_timeout(600)
    await page.screenshot(path=str(HERE / ('%d-topbar.png' % width)))
    result['overflow'] = await page.evaluate('document.documentElement.scrollWidth - window.innerWidth')
    result['console_errors'] = console
    result['request_failed'] = failed
    result['network'] = network[-6:]
    return result


async def main():
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(executable_path=CHROME, headless=True)
        results = []
        for width, height in ((1440, 900), (390, 844)):
            context = await browser.new_context(viewport={'width': width, 'height': height})
            page = await context.new_page()
            results.append(await check(page, width, height))
            await context.close()
        await browser.close()
        (HERE / 'chrome-acceptance.json').write_text(json.dumps(results, ensure_ascii=False, indent=1))
        for item in results:
            print(item['viewport'], {k: item[k] for k in ('topbar_new_paper', 'topbar_role_select',
                  'topbar_history', 'utilities_trigger', 'readonly_visible', 'history_new_paper',
                  'overflow')}, 'console', len(item['console_errors']))


asyncio.run(main())
