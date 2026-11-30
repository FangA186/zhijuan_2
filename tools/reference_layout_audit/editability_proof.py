"""Edit a dedicated copy of real student DOCX; never modify the delivered source."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from docx import Document

from .docx_facts import inventory


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    copy_path = args.output / 'student-editability-copy.docx'
    if args.source.resolve() == copy_path.resolve():
        raise ValueError('Proof must use a copy, never the source student DOCX')
    source_hash = digest(args.source)
    before = inventory(args.source)
    shutil.copy2(args.source, copy_path)
    document = Document(copy_path)
    edit = None
    for index, paragraph in enumerate(document.paragraphs):
        if index < 3 or not paragraph.text.strip() or '答案' in paragraph.text:
            continue
        for run in paragraph.runs:
            for old, new in [('下列', '以下'), ('词语', '词句'), ('句子', '语句'), ('阅读', '研读')]:
                if old in run.text:
                    original = paragraph.text
                    run.text = run.text.replace(old, new, 1)
                    edit = {'paragraph_index': index, 'old_word': old, 'new_word': new,
                            'before': original, 'after': paragraph.text}
                    break
            if edit:
                break
        if edit:
            break
    if edit is None:
        raise RuntimeError('No eligible existing student-body word found; no synthetic append used')
    document.save(copy_path)
    reopened = Document(copy_path)
    assert reopened.paragraphs[edit['paragraph_index']].text == edit['after']
    after = inventory(copy_path)
    assert len(before['tables']) == len(after['tables']) == 3
    assert len(before['drawings']) == len(after['drawings']) == 6
    assert before['package_media_sha256'] == after['package_media_sha256']
    assert digest(args.source) == source_hash, 'Formal source changed during proof'
    result = {'status': 'PASS', 'scope': 'Existing native body text edited, saved and reread in dedicated copy',
              'source': str(args.source), 'source_sha256_before_and_after': source_hash,
              'copy': str(copy_path), 'copy_sha256': digest(copy_path), 'edit': edit,
              'tables_before_after': [3, 3], 'drawings_before_after': [6, 6],
              'all_six_media_bytes_preserved': True, 'formal_student_unchanged': True,
              'limits': ['No Word/WPS interactive editing or re-render of proof copy.',
                         'Text inside the six raster images remains noneditable image content.']}
    (args.output / 'editability-proof.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(json.dumps({'status': 'PASS', 'paragraph_index': edit['paragraph_index'],
                      'edit': edit['old_word'] + ' -> ' + edit['new_word'], 'tables': 3, 'drawings': 6}, ensure_ascii=False))


if __name__ == '__main__':
    main()
