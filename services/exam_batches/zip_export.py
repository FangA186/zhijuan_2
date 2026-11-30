"""Role-separated, byte-verified ZIP export for confirmed batch papers."""
from hashlib import sha256
from io import BytesIO
import json
import re
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile
from services.draft_first.repository_base import DraftRepositoryBase
from services.template_search.storage import TemplateFileStore
from services.workbench.repository import WorkbenchConflict
from .auth import assert_owner

STUDENT_KINDS = {
    'student_docx': ('学生卷', 'docx'),
    'student_pdf': ('学生卷', 'pdf'),
    'answer_sheet_docx': ('独立答题卡', 'docx'),
    'answer_sheet_pdf': ('独立答题卡', 'pdf'),
}
TEACHER_KINDS = {
    'teacher_answers_docx': ('参考答案与评分标准', 'docx'),
    'teacher_answers_pdf': ('参考答案与评分标准', 'pdf'),
}
_UNSAFE_CHARS_RE = re.compile(r'[\\/:*?"<>|\x00-\x1f]+')


def sanitize_zip_title(title: str, max_len: int = 60) -> str:
    cleaned = _UNSAFE_CHARS_RE.sub('_', str(title or '').strip()).strip('._ ')
    return (cleaned or '试卷')[:max_len]


def make_zip_entry_name(position: int, title: str, kind: str) -> str:
    meta = STUDENT_KINDS.get(kind) or TEACHER_KINDS.get(kind)
    if not meta:
        raise ValueError(f'不支持打包的产物类型: {kind}')
    label, ext = meta
    return f'{position + 1:02d}_{sanitize_zip_title(title)}_{label}.{ext}'


class BatchDeliveryRepository(DraftRepositoryBase):
    def get_delivery_overview(self, run_id: str, owner_id: str) -> dict:
        with self.psycopg.connect(self.dsn) as conn:
            run = conn.execute(
                'SELECT owner_id, mode, frozen_manifest FROM exam_batch_runs WHERE run_id=%s', (run_id,),
            ).fetchone()
            if not run:
                raise ValueError('多卷批次不存在')
            assert_owner(run[0], owner_id)
            rows = conn.execute(
                'SELECT item_id, position, title, child_session_id, status FROM exam_batch_run_items '
                'WHERE run_id=%s ORDER BY position', (run_id,),
            ).fetchall()
            items = []
            for item_id, position, title, child_sid, item_status in rows:
                conf = conn.execute(
                    "SELECT confirmation_id, content_revision, scoring_revision, scoring_not_applicable "
                    "FROM draft_first_confirmations WHERE session_id=%s AND status='CONFIRMED' "
                    'ORDER BY created_at DESC LIMIT 1',
                    (child_sid,),
                ).fetchone()
                conf_id = conf[0] if conf else None
                artifacts = []
                if conf_id:
                    art_rows = conn.execute(
                        'SELECT artifact_id, kind, audience, status, content_revision, scoring_revision, '
                        'confirmation_id, byte_length, sha256 FROM draft_first_artifacts '
                        'WHERE session_id=%s AND confirmation_id=%s ORDER BY created_at DESC',
                        (child_sid, conf_id),
                    ).fetchall()
                    seen_kinds = set()
                    for aid, kind, aud, astat, crev, srev, cid, blen, digest in art_rows:
                        if kind in seen_kinds or (kind not in STUDENT_KINDS and kind not in TEACHER_KINDS):
                            continue
                        seen_kinds.add(kind)
                        matches_ver = (crev == conf[1] and (srev or 0) == (conf[2] or 0))
                        effective_status = 'READY' if (astat == 'READY' and matches_ver) else ('STALE' if astat == 'READY' else astat)
                        artifacts.append({
                            'artifact_id': aid, 'kind': kind, 'audience': aud,
                            'status': effective_status, 'confirmation_id': cid,
                            'byte_length': blen, 'sha256': digest,
                        })
                items.append({
                    'item_id': item_id, 'position': position, 'title': title,
                    'child_session_id': child_sid, 'status': item_status,
                    'confirmed': bool(conf_id), 'confirmation_id': conf_id,
                    'content_revision': conf[1] if conf else None,
                    'scoring_revision': conf[2] if conf else None,
                    'artifacts': artifacts,
                })
        return {'run_id': run_id, 'mode': run[1], 'items': items}

    def build_role_zip(
        self, run_id: str, owner_id: str, audience: str, selections: list[dict], *, store=None,
    ) -> tuple[bytes, dict]:
        if audience not in {'student', 'teacher'}:
            raise ValueError('下载角色必须为 student 或 teacher')
        allowed_kinds = STUDENT_KINDS if audience == 'student' else TEACHER_KINDS
        if not selections:
            raise ValueError('请至少选择一份已就绪文件')
        file_store = store or TemplateFileStore()

        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            run = conn.execute('SELECT owner_id FROM exam_batch_runs WHERE run_id=%s', (run_id,)).fetchone()
            if not run:
                raise ValueError('多卷批次不存在')
            assert_owner(run[0], owner_id)
            item_map = {
                r[0]: {'position': r[1], 'title': r[2], 'child_session_id': r[3]}
                for r in conn.execute(
                    'SELECT item_id, position, title, child_session_id FROM exam_batch_run_items WHERE run_id=%s',
                    (run_id,),
                ).fetchall()
            }
            buf = BytesIO()
            manifest_entries, used_names = [], set()
            with ZipFile(buf, 'w', compression=ZIP_DEFLATED) as zf:
                for sel in selections:
                    item_id = sel.get('item_id')
                    artifact_id = sel.get('artifact_id')
                    expected_conf = sel.get('confirmation_id')
                    meta = item_map.get(item_id)
                    if not meta:
                        raise ValueError('所选试卷不属于当前批次')
                    child_sid = meta['child_session_id']
                    art = conn.execute(
                        'SELECT artifact_id, kind, audience, status, content_revision, scoring_revision, '
                        'confirmation_id, storage_key, byte_length, sha256 FROM draft_first_artifacts '
                        'WHERE session_id=%s AND artifact_id=%s',
                        (child_sid, artifact_id),
                    ).fetchone()
                    if not art:
                        raise WorkbenchConflict(f'「{meta["title"]}」所选文件不存在或尚未生成，请前往该卷生成后重试')
                    aid, kind, art_aud, astat, crev, srev, conf_id, storage_key, blen, expected_sha = art
                    if kind not in allowed_kinds or art_aud != audience:
                        raise PermissionError(f'文件类型 {kind} 不允许通过 {audience} 通道打包下载')
                    if expected_conf and conf_id != expected_conf:
                        raise WorkbenchConflict(f'「{meta["title"]}」确认版本已变化，请刷新清单后重新选择')
                    conf = conn.execute(
                        "SELECT status, content_revision, scoring_revision FROM draft_first_confirmations "
                        'WHERE session_id=%s AND confirmation_id=%s',
                        (child_sid, conf_id),
                    ).fetchone() if conf_id else None
                    if not conf or conf[0] != 'CONFIRMED' or (crev, srev or 0) != (conf[1], conf[2] or 0):
                        raise WorkbenchConflict(f'「{meta["title"]}」版本已变更，原确认文件已过期，可先取消勾选该卷或重新确认')
                    if astat != 'READY' or not storage_key:
                        raise WorkbenchConflict(f'「{meta["title"]}」文件尚未就绪，请先前往该卷生成')
                    try:
                        raw = file_store.read(storage_key)
                    except OSError as exc:
                        raise WorkbenchConflict(f'「{meta["title"]}」文件读取失败，请重建该文件') from exc
                    if len(raw) != blen or sha256(raw).hexdigest() != expected_sha:
                        raise WorkbenchConflict(f'「{meta["title"]}」文件完整性校验失败，请重建后再下载')
                    entry_name = make_zip_entry_name(meta['position'], meta['title'], kind)
                    if entry_name in used_names:
                        raise ValueError(f'重复选择文件：{entry_name}')
                    used_names.add(entry_name)
                    zf.writestr(entry_name, raw)
                    manifest_entries.append({
                        'item_id': item_id, 'child_session_id': child_sid, 'confirmation_id': conf_id,
                        'artifact_id': aid, 'kind': kind, 'sha256': expected_sha, 'entry_name': entry_name,
                    })
            zip_bytes = buf.getvalue()
            zip_sha = sha256(zip_bytes).hexdigest()
            bundle_id = f'bzip_{uuid4().hex[:16]}'
            conn.execute(
                'INSERT INTO exam_batch_download_bundles(bundle_id,run_id,owner_id,audience,selected_items,zip_sha256,byte_length) '
                'VALUES (%s,%s,%s,%s,%s::jsonb,%s,%s)',
                (bundle_id, run_id, owner_id, audience, json.dumps(manifest_entries, ensure_ascii=False), zip_sha, len(zip_bytes)),
            )
        return zip_bytes, {'bundle_id': bundle_id, 'audience': audience, 'entries': manifest_entries, 'sha256': zip_sha}
