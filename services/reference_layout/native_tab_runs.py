"""Lossless output-only run splitting; no source geometry or XML bytes are mutated."""
import copy
from lxml import etree as ET
from .native_model import own_nodes, q


def tab_runs(paragraph):
    result=[]
    for tab in own_nodes(paragraph,'.//w:r/w:tab|.//w:r/w:lastRenderedPageBreak'):
        run=tab.getparent()
        if (run.getparent() is not paragraph or len(run.findall(q('rPr'))) > 1
                or any(n.tag not in {q('rPr'),q('t'),q('tab'),q('lastRenderedPageBreak')} for n in run)):
            raise ValueError('NATIVE_SOURCE_TAB_RUN_UNSUPPORTED')
        for node in run:
            if node.tag in {q('tab'),q('lastRenderedPageBreak')} and (node.attrib or len(node) or (node.text or '').strip()):
                raise ValueError('NATIVE_SOURCE_TAB_RUN_UNSUPPORTED')
        if run not in result: result.append(run)
    return result


def split_tab_runs(paragraph):
    for run in tab_runs(paragraph):
        content=[n for n in run if n.tag != q('rPr')]
        if len(content)<2: continue
        properties=run.find(q('rPr'))
        position=paragraph.index(run)
        for child in content:
            replacement=ET.Element(q('r'),dict(run.attrib))
            if properties is not None: replacement.append(copy.deepcopy(properties))
            replacement.append(copy.deepcopy(child))
            paragraph.insert(position,replacement);position+=1
        paragraph.remove(run)
