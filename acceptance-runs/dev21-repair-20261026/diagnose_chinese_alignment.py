from pathlib import Path
import json,runpy
from services.reference_layout import native_flow_alignment as alignment
from services.reference_layout.native_model import NS
old=alignment.add_measured_after

def inspect(files,paragraph,points,*,following=None):
    try:return old(files,paragraph,points,following=following)
    except ValueError:
        out={'points':points,'before_text':''.join(paragraph.xpath('.//w:t/text()',namespaces=NS)),
            'following_text':''.join(following.xpath('.//w:t/text()',namespaces=NS)) if following is not None else None,
            'before_parent':paragraph.getparent().tag,'next_tag':paragraph.getnext().tag if paragraph.getnext() is not None else None,
            'following_parent':following.getparent().tag if following is not None else None}
        Path(__file__).with_name('chinese-alignment-boundary.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));print(out);raise
alignment.add_measured_after=inspect
runpy.run_path(str(Path(__file__).with_name('render_chinese.py')),run_name='__main__')
