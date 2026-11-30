"""Desktop browser verification for the restyled 出题 step (mock: pie + inline style rows)."""
import asyncio, json
from pathlib import Path
from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent
CHROME = ('/Users/fangzengxing/Library/Caches/ms-playwright/chromium-1228/chrome-mac-arm64/'
          'Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing')
URL = 'http://localhost:3000/?session=e5b9cb5e-6ab3-537c-b2ca-8ee6a4c01e4c'


async def main():
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(executable_path=CHROME, headless=True)
        context = await browser.new_context(viewport={'width': 1440, 'height': 900})
        page = await context.new_page()
        console, failed = [], []
        page.on('console', lambda message: console.append(message.text) if message.type == 'error' else None)
        page.on('requestfailed', lambda request: failed.append(request.url[:120]))
        await page.goto(URL, wait_until='networkidle', timeout=90000)
        await page.wait_for_timeout(2500)
        await page.get_by_text('出题', exact=True).first.click()
        await page.wait_for_timeout(2000)
        result = {
            'pie': await page.locator('.six-style-pie').count(),
            'pie_labels': await page.locator('.six-pie-label').count(),
            'style_rows': await page.locator('.six-style-row').count(),
            'remove_buttons': await page.locator('button[aria-label^="移除风格"]').count(),
            'add_style': await page.locator('button[aria-label="添加风格"]').count(),
            'preference_textarea': await page.locator('textarea[aria-label="题目风格偏好"]').count(),
            'requirements': await page.locator('textarea[aria-label="具体要求"]').count(),
            'refine': await page.locator('input[aria-label="还想怎么调整"]').count(),
            'send': await page.locator('button', has_text='发送').count(),
            'unrestricted': await page.locator('button', has_text='不限风格').count(),
            'adopt': await page.locator('button', has_text='采用建议').count(),
            'start': await page.get_by_role('button', name='开始出题 →').count(),
            'start_disabled': await page.get_by_role('button', name='开始出题 →').is_disabled(),
            'adopt_enabled': await page.locator('button', has_text='采用建议').first.is_enabled(),
            'start_title': await page.get_by_role('button', name='开始出题 →').get_attribute('title'),
            'total_text': (await page.locator('.six-pie-total').inner_text()) if await page.locator('.six-pie-total').count() else None,
            'preference_row': await page.evaluate("""() => {
              const area = document.querySelector('textarea[aria-label="题目风格偏好"]');
              const button = [...document.querySelectorAll('button')].find(b => b.textContent.includes('让 AI 给建议'));
              if (!area || !button) return null;
              const a = area.getBoundingClientRect(), b = button.getBoundingClientRect();
              return { sameRow: Math.abs(a.top - b.top) < 80, buttonRight: b.left > a.right - 10 };
            }"""),
        }
        await page.screenshot(path=str(HERE / 'generation-stage-desktop-clean.png'), full_page=False)
        # local edits: percent change updates total without saving
        percent = page.locator('input[aria-label="风格1占比"]')
        await percent.fill('30')
        await page.wait_for_timeout(400)
        result['total_after_edit'] = await page.locator('.six-pie-total').inner_text()
        await page.locator('button[aria-label="添加风格"]').click()
        await page.wait_for_timeout(400)
        result['rows_after_add'] = await page.locator('.six-style-row').count()
        await page.locator('button[aria-label="移除风格5"]').click()
        await page.wait_for_timeout(400)
        result['rows_after_remove'] = await page.locator('.six-style-row').count()
        # hover a style row: matching slice/label should animate and row should elevate
        await page.locator('.six-style-row').nth(1).hover()
        await page.wait_for_timeout(400)
        result['hover_slice_opacity'] = await page.locator('.six-pie-slice').nth(1).evaluate('el => getComputedStyle(el).opacity')
        result['hover_label_transform'] = await page.locator('.six-pie-label').nth(1).evaluate('el => getComputedStyle(el).transform')
        result['hover_row_background'] = await page.locator('.six-style-row').nth(1).evaluate('el => getComputedStyle(el).backgroundColor')
        await page.screenshot(path=str(HERE / 'generation-stage-hover.png'), full_page=False)
        await page.mouse.move(10, 10)
        await page.wait_for_timeout(300)
        result['overflow'] = await page.evaluate('document.documentElement.scrollWidth - window.innerWidth')
        result['console_errors'] = console
        result['request_failed'] = failed
        await page.screenshot(path=str(HERE / 'generation-stage-desktop.png'), full_page=False)
        await page.locator('.six-stage').last.evaluate('el => el.scrollIntoView({block: "end"})')
        await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
        await page.locator('.six-suggestion-commit').scroll_into_view_if_needed()
        await page.wait_for_timeout(600)
        await page.screenshot(path=str(HERE / 'generation-stage-desktop-bottom.png'), full_page=False)
        (HERE / 'generation-ui.json').write_text(json.dumps(result, ensure_ascii=False, indent=1))
        await browser.close()
        print(json.dumps(result, ensure_ascii=False, indent=1)[:1600])


asyncio.run(main())
