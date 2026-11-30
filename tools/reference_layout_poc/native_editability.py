"""Edit actual native question and table objects in a separate non-delivery copy."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from docx import Document


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--source',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    source,target=Path(args.source),Path(args.output)
    target.parent.mkdir(parents=True,exist_ok=True)
    before=hashlib.sha256(source.read_bytes()).hexdigest()
    document=Document(source)
    question=document.paragraphs[3]
    question.runs[-1].text+='（题干编辑验证）'
    cell=document.tables[0].cell(2,1)
    cell.paragraphs[0].runs[-1].text+='（表格编辑验证）'
    document.save(target)
    reopened=Document(target)
    assert '（题干编辑验证）' in reopened.paragraphs[3].text
    assert '（表格编辑验证）' in reopened.tables[0].cell(2,1).text
    with ZipFile(source) as original,ZipFile(target) as edited:
        media=[name for name in original.namelist() if name.startswith('word/media/')]
        assert len(media)==6 and all(original.read(name)==edited.read(name) for name in media)
    assert hashlib.sha256(source.read_bytes()).hexdigest()==before
    report={'actual_question_object_edited_saved_reread':True,'actual_table_cell_edited_saved_reread':True,
            'six_new_figure_bytes_unchanged':True,'source_unchanged':True,
            'source_sha256':before,'probe_sha256':hashlib.sha256(target.read_bytes()).hexdigest(),
            'probe_is_not_delivery_or_layout_acceptance':True}
    target.with_suffix('.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
