"""Two-stage (draft + scoring) trusted parallel-paper comparison repository."""
from copy import deepcopy
import json
from uuid import uuid4
from services.draft_first.repository_base import DraftRepositoryBase
from .auth import assert_owner
from .comparison_rules import _verdict, compare_draft_papers, compare_scoring_papers
from .dedup_summary import extract_public_questions


class BatchComparisonRepository(DraftRepositoryBase):
    def _load_papers(self, conn, run_id: str, owner_id: str):
        run = conn.execute(
            'SELECT owner_id, mode, shared_blueprint, frozen_manifest FROM exam_batch_runs WHERE run_id=%s', (run_id,),
        ).fetchone()
        if not run:
            raise ValueError('多卷批次不存在')
        assert_owner(run[0], owner_id)
        frows = (run[3] or {}).get('rows') if isinstance(run[3], dict) else []
        gmode_by_row = {r.get('row_id'): r.get('group_mode') for r in (frows or []) if r.get('row_id')}
        rows = conn.execute(
            'SELECT item_id, row_id, group_id, title, variant_label, child_session_id FROM exam_batch_run_items '
            'WHERE run_id=%s ORDER BY position', (run_id,),
        ).fetchall()
        papers, revisions = [], {}
        for item_id, row_id, group_id, title, variant, child_sid in rows:
            ds = conn.execute(
                'SELECT content_revision, scoring_revision FROM draft_first_sessions WHERE session_id=%s', (child_sid,),
            ).fetchone()
            crev, srev = (ds[0], ds[1]) if ds else (0, 0)
            revisions[item_id] = {'child_session_id': child_sid, 'content_revision': crev, 'scoring_revision': srev}
            doc_row = conn.execute(
                'SELECT document FROM draft_first_content_revisions WHERE session_id=%s AND revision=%s', (child_sid, crev),
            ).fetchone() if crev > 0 else None
            score_row = conn.execute(
                'SELECT plan FROM draft_first_scoring_revisions WHERE session_id=%s AND revision=%s', (child_sid, srev),
            ).fetchone() if srev > 0 else None
            papers.append({
                'item_id': item_id, 'group_id': group_id, 'group_mode': gmode_by_row.get(row_id),
                'title': title, 'variant_label': variant, 'child_session_id': child_sid,
                'content_revision': crev, 'scoring_revision': srev,
                'questions': extract_public_questions(doc_row[0] if doc_row else None),
                'scoring_plan': score_row[0] if score_row else None,
            })
        return run[1], run[2], papers, revisions

    def run_comparison(self, run_id: str, owner_id: str, stage: str = 'draft', *, group_id: str | None = None) -> dict:
        if stage not in {'draft', 'scoring'}:
            raise ValueError('比较阶段必须为 draft 或 scoring')
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            mode, blueprint, papers, revisions = self._load_papers(conn, run_id, owner_id)
            ready = [p for p in papers if p['content_revision'] > 0]
            if group_id:
                groups = [[p for p in ready if p['group_id'] == group_id]]
            elif mode == 'mixed_groups':
                by_gid: dict[str, list[dict]] = {}
                for p in ready:
                    if p['group_id'] and p.get('group_mode') == 'parallel':
                        by_gid.setdefault(p['group_id'], []).append(p)
                groups = [gp for gp in by_gid.values() if len(gp) >= 2]
            else:
                groups = [ready]
            compared = [p for gp in groups for p in gp]
            if len(compared) < 2 or not any(len(gp) >= 2 for gp in groups):
                raise ValueError('至少需要同一平行卷组内两张已出稿试卷才能执行跨卷比较')
            findings = []
            for gp in groups:
                if len(gp) < 2:
                    continue
                _st, f_part = compare_draft_papers(gp, blueprint) if stage == 'draft' else compare_scoring_papers(gp, blueprint)
                findings.extend(f_part)
            status = _verdict(findings)
            scoped_revs = {p['item_id']: revisions[p['item_id']] for p in compared}
            cid = f'bcmp_{uuid4().hex[:16]}'
            summary = {'compared_count': len(compared), 'finding_count': len(findings)}
            conn.execute(
                'INSERT INTO exam_batch_comparisons(comparison_id,run_id,group_id,owner_id,stage,status,item_revisions,findings,summary) '
                'VALUES (%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s::jsonb)',
                (cid, run_id, group_id, owner_id, stage, status, json.dumps(scoped_revs, ensure_ascii=False),
                 json.dumps(findings, ensure_ascii=False), json.dumps(summary, ensure_ascii=False)),
            )
            return {
                'comparison_id': cid, 'run_id': run_id, 'group_id': group_id, 'stage': stage, 'status': status,
                'stale': False, 'stale_item_ids': [], 'item_revisions': scoped_revs,
                'findings': findings, 'summary': summary,
            }

    def list_comparisons(self, run_id: str, owner_id: str) -> list[dict]:
        with self.psycopg.connect(self.dsn) as conn:
            _mode, _bp, _papers, current_revs = self._load_papers(conn, run_id, owner_id)
            rows = conn.execute(
                'SELECT comparison_id, group_id, stage, status, item_revisions, findings, summary, created_at '
                'FROM exam_batch_comparisons WHERE run_id=%s ORDER BY created_at DESC LIMIT 10',
                (run_id,),
            ).fetchall()
        result = []
        for cid, gid, stage, status, saved_revs, findings, summary, created_at in rows:
            stale_ids = []
            for item_id, expected in (saved_revs or {}).items():
                cur = current_revs.get(item_id) or {}
                if (cur.get('content_revision'), cur.get('scoring_revision')) != (
                    expected.get('content_revision'), expected.get('scoring_revision'),
                ):
                    stale_ids.append(item_id)
            result.append({
                'comparison_id': cid, 'run_id': run_id, 'group_id': gid, 'stage': stage, 'status': status,
                'stale': bool(stale_ids), 'stale_item_ids': stale_ids,
                'item_revisions': deepcopy(saved_revs), 'findings': deepcopy(findings),
                'summary': deepcopy(summary), 'created_at': created_at.isoformat(),
            })
        return result
