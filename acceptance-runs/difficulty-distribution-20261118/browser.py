"""Exercise the desktop workbench with a read-only source fixture and intercepted settings save."""
import asyncio
import json
import re
from copy import deepcopy
from pathlib import Path
from urllib.request import urlopen

from playwright.async_api import async_playwright, expect

HERE = Path(__file__).parent
SID = 'e5b9cb5e-6ab3-537c-b2ca-8ee6a4c01e4c'
ROOT = f'/v1/workbench/sessions/{SID}'
API = 'http://127.0.0.1:8000' + ROOT
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
DISTRIBUTION = {'basic': 0, 'medium': 45, 'advanced': 55}


def read(suffix=''):
    with urlopen(API + suffix, timeout=10) as response:
        return json.load(response)


async def main():
    snapshot, paper = read(), read('/paper')
    working = deepcopy(paper)
    working['setup']['values'].pop('difficulty_distribution', None)
    working['setup']['values']['difficulty_level'] = 'medium'
    working['setup']['stale'] = False
    errors, console, denied, submitted = [], [], [], []
    statuses = []

    async def intercept(route):
        request = route.request
        path = request.url.split('?')[0]
        if request.method == 'GET' and path.endswith(ROOT + '/paper'):
            await route.fulfill(json=working)
        elif request.method == 'GET' and path.endswith(ROOT):
            await route.fulfill(json=snapshot)
        elif request.method == 'POST' and path.endswith(ROOT + '/preparation/settings'):
            payload = request.post_data_json
            values = payload['values']
            submitted.append({key: values[key] for key in ('difficulty_level', 'difficulty_distribution')})
            working['setup'].update(values=values, setup_id='difficulty-browser-simulated')
            await route.fulfill(status=200, json=working)
        elif request.method not in ('GET', 'HEAD', 'OPTIONS'):
            denied.append([request.method, path])
            await route.abort()
        else:
            await route.continue_()

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(executable_path=CHROME, headless=True)
        page = await browser.new_page(viewport={'width': 1440, 'height': 1000})
        await page.route('**/*', intercept)
        page.set_default_timeout(7000)
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('console', lambda msg: console.append(msg.text) if msg.type == 'error' else None)
        page.on('response', lambda response: statuses.append(response.status)
                if response.url.endswith('/preparation/settings') else None)
        await page.goto(f'http://localhost:3000/?session={SID}', wait_until='domcontentloaded')
        async def settings():
            await page.get_by_role('button', name=re.compile('考试设置')).first.click()
            await expect(page.get_by_role('heading', name='考试设置', exact=True)).to_be_visible()

        await settings()
        difficulty = page.get_by_label('试卷难度', exact=True)
        await expect(difficulty).to_have_value('medium')
        await expect(page.get_by_text('按题数 · 基础 50% · 中档 30% · 困难 20%')).to_be_visible()
        await page.get_by_label('目标地区省份', exact=True).select_option(label='福建省')
        await page.get_by_label('目标地区城市', exact=True).select_option(label='泉州市')
        await page.get_by_label('作答方式', exact=True).select_option('separate')
        presets = {'easy': (70, 25, 5), 'medium': (50, 30, 20),
                   'hard': (30, 40, 30), 'competition': (10, 30, 60)}
        for level, (basic, medium, advanced) in presets.items():
            await difficulty.select_option(level)
            await expect(page.get_by_text(f'按题数 · 基础 {basic}% · 中档 {medium}% · 困难 {advanced}%')).to_be_visible()
        await difficulty.select_option('hard')
        await page.locator('.six-stage').screenshot(path=str(HERE / 'desktop-preset.png'))
        await difficulty.select_option('custom')

        basic, medium, advanced = (page.get_by_label(f'{label}（%）', exact=True)
                                   for label in ('基础', '中档', '困难'))
        for field, value in zip((basic, medium, advanced), ('30', '40', '30')):
            await expect(field).to_have_value(value)
        save = page.get_by_role('button', name='保存并继续 →', exact=True)
        await expect(save).to_be_enabled()
        await basic.fill('0')
        await expect(page.get_by_text('按题数 · 合计 70% · 还差 30%')).to_be_visible()
        await expect(save).to_be_disabled()
        await page.locator('.six-stage').screenshot(path=str(HERE / 'desktop-invalid.png'))
        await advanced.fill('70')
        await expect(page.get_by_text('按题数 · 合计 110% · 超出 10%')).to_be_visible()
        await expect(save).to_be_disabled()
        for invalid in ('', '40.5', '101', '-1'):
            await medium.fill(invalid)
            await expect(page.get_by_text('每项须为 0–100 的整数')).to_be_visible()
            await expect(save).to_be_disabled()
        assert not submitted

        await medium.fill('45')
        await advanced.fill('55')
        await expect(save).to_be_enabled()
        await page.reload(wait_until='domcontentloaded')
        await expect(difficulty).to_have_value('custom')
        await expect(basic).to_have_value('0')
        await expect(medium).to_have_value('45')
        await expect(advanced).to_have_value('55')
        await page.get_by_label('作答方式', exact=True).select_option('separate')
        await expect(save).to_be_enabled()
        await save.click()
        heading = page.get_by_role('heading', name='开始出题', exact=True)
        await expect(heading).to_be_visible()
        summary = page.get_by_text('基础 0% · 中档 45% · 困难 55%', exact=True)
        await expect(summary).to_be_visible()
        await page.locator('.six-stage').screenshot(path=str(HERE / 'desktop-saved.png'))
        await page.reload(wait_until='domcontentloaded')
        await expect(summary).to_be_visible()
        await page.get_by_role('button', name='修改设置', exact=True).click()
        await expect(difficulty).to_have_value('custom')
        await expect(basic).to_have_value('0')
        await expect(medium).to_have_value('45')
        await expect(advanced).to_have_value('55')
        assert await page.evaluate('document.documentElement.scrollWidth === innerWidth')
        await browser.close()

    assert statuses == [200], statuses
    assert submitted == [{'difficulty_level': 'custom', 'difficulty_distribution': DISTRIBUTION}], submitted
    assert not denied and not errors and not console, (denied, errors, console)
    after, paper_after = read(), read('/paper')
    checked_keys = ('version', 'spec', 'curriculum_selection', 'material_understanding', 'files', 'draft_first')
    for key in checked_keys:
        assert snapshot.get(key) == after.get(key), key
    for key in ('setup', 'spec', 'content', 'content_history'):
        assert paper.get(key) == paper_after.get(key), key
    result = {'desktop': '1440×1000', 'settings_response_statuses': statuses,
              'intercepted_save': submitted, 'blocked_unexpected_mutations': denied,
              'console_errors': console, 'page_errors': errors, 'server_fixture_unchanged': True}
    (HERE / 'browser.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    asyncio.run(main())
