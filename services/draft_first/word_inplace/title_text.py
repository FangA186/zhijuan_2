"""Replace simple title text in its original styled runs, retaining Word's inheritance."""
from docx.oxml.ns import qn


def replace_title(paragraph, value):
    from .render import set_paragraph_text
    runs = paragraph.findall(qn('w:r'))
    texts = [node for run in runs for node in run.findall(qn('w:t'))]
    simple_runs = all(child.tag in {qn('w:rPr'), qn('w:t')} for run in runs for child in run)
    if not texts or not simple_runs or any(child.tag not in {qn('w:pPr'), qn('w:r'), qn('w:bookmarkStart'), qn('w:bookmarkEnd'),
                                          qn('w:proofErr')} for child in paragraph):
        set_paragraph_text(paragraph, value)
        return
    # Keep the old font span boundaries. Any additional characters inherit the last
    # visible span. Empty runs (often proofing marks) never donate their formatting.
    visible = [node for node in texts if node.text] or texts[:1]
    remainder = value
    for node in visible[:-1]:
        width = len(node.text or '')
        node.text, remainder = remainder[:width], remainder[width:]
        node.set(qn('xml:space'), 'preserve')
    visible[-1].text = remainder
    visible[-1].set(qn('xml:space'), 'preserve')
