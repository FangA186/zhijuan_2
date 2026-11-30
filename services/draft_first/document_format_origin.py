"""Find document styles explicitly applied through the teacher's edit history."""


def explicit_document_format(conn, sid, content):
    values = content.get('format') or {}
    if not values:
        return {}
    rows = conn.execute(
        "SELECT r.revision,r.base_revision,r.created_by,o.proposal->'operations' "
        "FROM draft_first_content_revisions r LEFT JOIN draft_first_operations o "
        "ON o.session_id=r.session_id AND r.created_by='edit_proposal:' || o.operation_id "
        "AND o.status='COMPLETED' WHERE r.session_id=%s AND r.revision<=%s",
        (sid, content['revision'])).fetchall()
    lineage = {row[0]: row[1:] for row in rows}
    current, explicit = content['revision'], {}
    while current in lineage:
        base, creator, operations = lineage[current]
        if creator.startswith('restore:'):
            current = int(creator.split(':', 1)[1])
            continue
        for operation in reversed(operations or []):
            if operation.get('op') != 'set_document_format':
                continue
            stated = operation['format']
            if not stated:
                return explicit
            for key, value in stated.items():
                if key not in explicit and key in values and value is not None and value == values[key]:
                    explicit[key] = value
        current = base
    return explicit
