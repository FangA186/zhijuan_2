"""Desktop teacher acceptance for the scoring number grid (2026-11-18 handoff).

Runs against the local dev server on :3000 and the local API on :8000. The
teacher's pending proposal is only read; apply/refresh runs on temporary clones
created by fixture.py and removed at the end of the run.
"""
import asyncio
import json
from pathlib import Path

from playwright.async_api import async_playwright

import fixture

CHROME = ('/Users/fangzengxing/Library/Caches/ms-playwright/chromium-1228/chrome-mac-arm64/'
          'Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing')
HERE = Path(__file__).resolve().parent
URL = 'http://127.0.0.1:3000/?session='
# Local fixtures reused across runs; created on first use, then retained.
DUAL_CLONE = '4a922450-bb99-4522-82ab-89b28c34c3b1'
EDGE_CLONE = 'd2ff9d75-3cad-4c73-abb6-23fad8174f1b'


def install(page, errors, requests):
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append('console: ' + msg.text) if msg.type == 'error' else None)
    page.on('request', lambda req: requests.append((req.method, req.url))
            if '/v1/' in req.url and req.method not in ('GET', 'HEAD', 'OPTIONS') else None)


async def open_check(page, session):
    await page.goto(URL + session, wait_until='networkidle', timeout=60000)
    await page.wait_for_timeout(1400)
    await page.get_by_role('button', name='检查').first.click()
    await page.wait_for_timeout(1400)


async def cells(page, scope='.score-proposal'):
    labels = await page.locator(f'{scope} .score-cell-number').all_inner_texts()
    points = await page.locator(f'{scope} .score-cell-points').all_inner_texts()
    return list(zip(labels, points))


async def scroll_to(page, selector, offset=170):
    await page.evaluate("""([sel, off]) => {
      const target = document.querySelector(sel);
      if (!target) return;
      let el = target;
      while (el) {
        if (el.scrollHeight > el.clientHeight + 4 && getComputedStyle(el).overflowY !== 'visible') {
          el.scrollTop += target.getBoundingClientRect().top - el.getBoundingClientRect().top - off;
          return;
        }
        el = el.parentElement;
      }
      target.scrollIntoView({block: 'start'});
    }""", [selector, offset])


async def main():
    result = {'environment': {'url': 'http://127.0.0.1:3000', 'api': 'http://127.0.0.1:8000/v1',
                              'viewport': '1440x1000', 'role': 'teacher'},
              'pending_teacher_session': fixture.PENDING_SESSION, 'checks': {}, 'errors': {}}
    conn = fixture.connect()
    clones = []
    pending_before = None
    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=CHROME, headless=True)
        context = await browser.new_context(viewport={'width': 1440, 'height': 1000})

        # 1. Teacher's existing pending proposal: preview only, no writes.
        errors, requests = [], []
        page = await context.new_page()
        install(page, errors, requests)
        await open_check(page, fixture.PENDING_SESSION)
        card = page.locator('.score-proposal')
        await scroll_to(page, '.score-proposal')
        await page.wait_for_timeout(400)
        await page.screenshot(path=str(HERE / 'pending-proposal.png'))
        pending_cells = await cells(page)
        result['checks']['pending'] = {
            'title': await page.locator('.score-proposal-title').inner_text(),
            'sections': [text.replace('\n', ' ') for text in await page.locator('.score-section h4').all_inner_texts()],
            'cells': pending_cells, 'total': (await page.locator('.score-grid-total').inner_text()).replace('\n', ' '),
            'apply_buttons': await page.get_by_text('应用评分方案', exact=True).count(),
            'issues': await page.locator('.score-grid-issues li').all_inner_texts(),
            'question_text_absent': '观察营的报名卡' not in await card.inner_text(),
            'scrollable_inside': await page.evaluate("""() => {
              const card = document.querySelector('.score-proposal'); const out = [];
              const walk = el => { for (const child of el.children) {
                if (child.scrollHeight > child.clientHeight + 2) out.push(child.className); walk(child); } };
              walk(card); return out; }"""),
            'non_get_requests': [r for r in requests if not r[1].endswith('/paper')],
        }
        errors_pending = list(errors)
        conn2 = fixture.connect()
        cur = conn2.cursor()
        cur.execute("SELECT status FROM draft_first_operations WHERE operation_id=%s", (fixture.PENDING_OPERATION,))
        pending_before = {'status': cur.fetchone()[0]}
        conn2.close()

        # 2. Existing applied plan (subquestions, independent item, applied cells locate to draft).
        errors, requests = [], []
        page2 = await context.new_page()
        install(page2, errors, requests)
        await open_check(page2, fixture.APPLIED_SESSION)
        await page2.screenshot(path=str(HERE / 'applied-existing.png'))
        applied_cells = await cells(page2, '.score-grid')
        applied = {
            'sections': [text.replace('\n', ' ') for text in await page2.locator('.score-section h4').all_inner_texts()],
            'cells': applied_cells,
            'total': (await page2.locator('.score-grid-total').all_inner_texts())[0].replace('\n', ' '),
            'issues': await page2.locator('.score-grid-issues li').all_inner_texts(),
        }
        await page2.get_by_role('button', name='定位第16（2）题').click()
        await page2.wait_for_timeout(1000)
        applied['locate_returns_to_editor'] = '初稿编辑' in await page2.locator('body').inner_text()
        applied['page_errors'] = errors
        result['checks']['applied_existing'] = applied

        # 3. Apply + refresh on a clone of the teacher's pending proposal.
        apply_clone = fixture.clone(conn, fixture.PENDING_SESSION, copy_operation=fixture.PENDING_OPERATION)
        clones.append(apply_clone)
        errors, requests = [], []
        page3 = await context.new_page()
        install(page3, errors, requests)
        await open_check(page3, apply_clone)
        await page3.get_by_text('应用评分方案', exact=True).click()
        await page3.wait_for_timeout(3000)
        await scroll_to(page3, '.draft-stage-panel', 16)
        await page3.screenshot(path=str(HERE / 'apply-after.png'))
        after = {
            'proposal_cards': await page3.locator('.score-proposal').count(),
            'sections': [text.replace('\n', ' ') for text in await page3.locator('.score-section h4').all_inner_texts()],
            'total': (await page3.locator('.score-grid-total').inner_text()).replace('\n', ' '),
            'issues': await page3.locator('.score-grid-issues li').all_inner_texts(),
        }
        await page3.reload(wait_until='networkidle')
        await page3.wait_for_timeout(1800)
        await page3.get_by_role('button', name='检查').first.click()
        await page3.wait_for_timeout(1400)
        await page3.evaluate("() => { const el = document.querySelector('.six-flow-viewport'); if (el) el.scrollTop = 0; }")
        await page3.screenshot(path=str(HERE / 'apply-refresh.png'))
        after['after_refresh'] = {
            'proposal_cards': await page3.locator('.score-proposal').count(),
            'sections': [text.replace('\n', ' ') for text in await page3.locator('.score-section h4').all_inner_texts()],
            'total': (await page3.locator('.score-grid-total').inner_text()).replace('\n', ' '),
        }
        after['apply_posts'] = [url for _, url in requests if url.endswith('/apply')]
        after['page_errors'] = errors
        result['checks']['apply_and_refresh'] = after

        # 4. Adjustment: applied plan plus a distinct pending proposal (clone).
        plan = fixture.copy_pending_plan(conn, fixture.APPLIED_SESSION)
        for item in plan['items']:
            if item['item_id'] == 'q-01':
                item['points_x100'] = 700
            if item['item_id'] == 'q-18':
                item['points_x100'] = 2600
        plan['content_revision'] = 3
        dual_clone, _ = fixture.ensure(conn, DUAL_CLONE, fixture.APPLIED_SESSION, pending_plan=plan)
        errors, requests = [], []
        page4 = await context.new_page()
        install(page4, errors, requests)
        await open_check(page4, dual_clone)
        await scroll_to(page4, '.score-proposal', 40)
        await page4.wait_for_timeout(400)
        await page4.screenshot(path=str(HERE / 'dual-applied-pending.png'))
        grids = page4.locator('.score-grid')
        result['checks']['dual_state'] = {
            'headings': await page4.locator('.draft-scoring-section h3').all_inner_texts(),
            'proposal_title': await page4.locator('.score-proposal-title').inner_text(),
            'grid_count': await grids.count(),
            'applied_first_cell': (await page4.locator('.score-grid').nth(0).locator('.score-cell-points').all_inner_texts())[0],
            'pending_first_cell': (await page4.locator('.score-grid').nth(1).locator('.score-cell-points').all_inner_texts())[0],
            'applied_clickable_cells': await grids.nth(0).locator('button').count(),
            'pending_clickable_cells': await grids.nth(1).locator('button').count(),
            'page_errors': errors,
        }

        # 5. Special displays: merged questions, bonus, unresolved, no-number item.
        edge_clone, _ = fixture.ensure(conn, EDGE_CLONE, fixture.PENDING_SESSION, pending_plan=fixture.edge_plan())
        errors, requests = [], []
        page5 = await context.new_page()
        install(page5, errors, requests)
        await open_check(page5, edge_clone)
        await scroll_to(page5, '.score-proposal', 150)
        await page5.wait_for_timeout(400)
        await page5.screenshot(path=str(HERE / 'edge-merged-bonus.png'))
        first_section = page5.locator('.score-proposal .score-section').nth(0)
        result['checks']['edge_cases'] = {
            'first_cells': list(zip(await first_section.locator('.score-cell-number').all_inner_texts(),
                                    await first_section.locator('.score-cell-points').all_inner_texts())),
            'sections': [text.replace('\n', ' ') for text in await page5.locator('.score-section h4').all_inner_texts()],
            'total': (await page5.locator('.score-grid-total').inner_text()).replace('\n', ' '),
            'page_errors': errors,
        }

        await browser.close()

    conn2 = fixture.connect()
    cur = conn2.cursor()
    cur.execute("SELECT status FROM draft_first_operations WHERE operation_id=%s", (fixture.PENDING_OPERATION,))
    result['pending_teacher_untouched'] = {'status_before': pending_before, 'status_after': cur.fetchone()[0]}
    conn2.close()
    retained = clones + [DUAL_CLONE, EDGE_CLONE]
    fixture.label(conn, retained)
    result['fixtures'] = {'created_this_run': clones, 'retained': retained,
                          'note': '初稿内容/评分修订为 append-only，验收克隆保留并标记为临时会话；教师会话未被修改'}
    (HERE / 'browser-result.json').write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({key: (value if key != 'checks' else list(value)) for key, value in result.items()},
                     ensure_ascii=False, indent=1))


asyncio.run(main())
