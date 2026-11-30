"""Two user-authorized, paper-bound collision exceptions; public content is immutable."""
from copy import deepcopy
import hashlib
from lxml import etree as ET
from .native_linebox_probe import package,write_package
from .native_manifest import digest
from .native_model import NS,q

SOURCE='d1e546fee7ccd2b0ca665a6a61cddddc81bd05c153b18a72123df530a16852b9'
MANIFEST='05db92770822bbfb5de778167e8cdeaa9fdc5b05e505187dcad0f96270c3af63'
VERSION='native-dev17-authorized-collision-avoidance.v1'


def _remove_padding(paragraph,count):
    runs=[r for r in paragraph.findall('w:r',NS) if len(r.findall('w:br',NS))==count
          and all(n.tag in {q('rPr'),q('br')} for n in r)]
    if len(runs)!=1:raise ValueError('NATIVE_AVOIDANCE_PADDING_IDENTITY_REQUIRED')
    run=runs[0];properties=deepcopy(run.find('w:rPr',NS));run.remove(run.findall('w:br',NS)[-1])
    return properties


def _add_padding(paragraph,props):
    run=ET.SubElement(paragraph,q('r'))
    if props is not None:run.append(deepcopy(props))
    ET.SubElement(run,q('br'))


def apply_authorized_avoidance(source,candidate,manifest,flow):
    if manifest.get('source_sha256')!=SOURCE or manifest.get('manifest_digest')!=MANIFEST:
        return candidate,{'status':'NOT_APPLICABLE','version':VERSION}
    if (hashlib.sha256(source).hexdigest()!=SOURCE
            or digest({k:v for k,v in manifest.items() if k!='manifest_digest'})!=MANIFEST
            or flow.get('status')!='APPLIED' or flow.get('source_sha256')!=SOURCE):
        raise ValueError('NATIVE_AVOIDANCE_FROZEN_BINDING_REQUIRED')
    entries={e['paragraph_id']:e for e in manifest['entries']}
    expected={'xml-p105':['q17.3/prompt/1'],'xml-p106':['q18/prompt/0'],
              'xml-p107':['q18/prompt/1'],'xml-p151':['q20.3/prompt/0'],
              'xml-p177':['q20.3/prompt/25']}
    if any(entries.get(pid,{}).get('selectors')!=selectors for pid,selectors in expected.items()):
        raise ValueError('NATIVE_AVOIDANCE_SELECTOR_BINDING_REQUIRED')
    if (entries['xml-p108']['images']!={'rId37':'q18/prompt/2'}
            or entries['xml-p178']['images']!={'rId42':'q20.3/prompt/26'}):
        raise ValueError('NATIVE_AVOIDANCE_FIGURE_BINDING_REQUIRED')
    files,root=package(candidate);_,original=package(source)
    nodes=root.findall('.//w:p',NS);old=original.findall('.//w:p',NS)
    if len(nodes)!=197 or len(old)!=197:raise ValueError('NATIVE_AVOIDANCE_TOPOLOGY_REQUIRED')
    paragraphs={f'xml-p{i}':p for i,p in enumerate(nodes,1)}
    before={pid:ET.tostring(p,method='c14n') for pid,p in paragraphs.items()}
    text_before=root.xpath('//w:t/text()',namespaces=NS)
    required={r.get('padding_paragraph_id'):r.get('blank_lines') for r in flow.get('regions',[])}
    if required.get('xml-p105')!=4 or required.get('xml-p177')!=3:
        raise ValueError('NATIVE_AVOIDANCE_TRUSTED_EMPTY_FLOW_REQUIRED')
    _remove_padding(paragraphs['xml-p105'],4)
    props=paragraphs['xml-p114'].find('w:pPr',NS)
    if props is None:props=ET.Element(q('pPr'));paragraphs['xml-p114'].insert(0,props)
    gap=props.find('w:spacing',NS)
    if gap is None:gap=ET.SubElement(props,q('spacing'))
    gap.set(q('before'),'312')
    table=next(paragraphs['xml-p153'].iterancestors(q('tbl')),None)
    if table is None or table.find('w:tblPr/w:tblpPr',NS) is None:
        raise ValueError('NATIVE_AVOIDANCE_FLOAT_TABLE_REQUIRED')
    table_pids={pid for pid,p in paragraphs.items() if table in p.iterancestors()}
    if table_pids!={f'xml-p{i}' for i in range(152,177)}:
        raise ValueError('NATIVE_AVOIDANCE_TABLE_SCOPE_REQUIRED')
    position=table.find('w:tblPr/w:tblpPr',NS)
    if position.get(q('tblpY'))!='905':raise ValueError('NATIVE_AVOIDANCE_TABLE_ANCHOR_REQUIRED')
    position.set(q('tblpY'),'-481')
    line_changes=[]
    for pid in sorted(table_pids):
        paragraph=paragraphs[pid];props=paragraph.find('w:pPr',NS)
        if props is None:props=ET.Element(q('pPr'));paragraph.insert(0,props)
        spacing=props.find('w:spacing',NS)
        if spacing is None:spacing=ET.SubElement(props,q('spacing'))
        line_changes.append({'paragraph_id':pid,'before':dict(spacing.attrib),'after_line_twips':260})
        spacing.set(q('lineRule'),'exact');spacing.set(q('line'),'260')
    # Relocate one synthetic blank after the pure diagram, restoring its original
    # visible Y without changing later text origins or adding a third exception.
    blank_font=_remove_padding(paragraphs['xml-p177'],3);_add_padding(paragraphs['xml-p178'],blank_font)
    props=paragraphs['xml-p185'].find('w:pPr',NS)
    if props is None:props=ET.Element(q('pPr'));paragraphs['xml-p185'].insert(0,props)
    spacing=props.find('w:spacing',NS)
    if spacing is None:spacing=ET.SubElement(props,q('spacing'))
    spacing.set(q('before'),'312')
    changed={pid for pid,p in paragraphs.items() if ET.tostring(p,method='c14n')!=before[pid]}
    allowed=table_pids|{'xml-p105','xml-p114','xml-p177','xml-p178','xml-p185'}
    if changed!=allowed or root.xpath('//w:t/text()',namespaces=NS)!=text_before:
        raise ValueError('NATIVE_AVOIDANCE_UNEXPECTED_CONTENT_OR_SCOPE_CHANGE')
    report={'status':'APPLIED','version':VERSION,'source_sha256':SOURCE,'manifest_digest':MANIFEST,
        'authorization':'User explicitly allowed two local collision avoidances while retaining all other source layout.',
        'exceptions':[{'target':'q18_title_stem_and_figure','source_paragraphs':['xml-p106','xml-p107','xml-p108'],
                       'operation':'reclaim_one_trusted_empty_line_before_block','shift_points':31.2,'following_flow_spacing_twips':312},
                      {'target':'q20_3_floating_table','paragraph_ids':sorted(table_pids),
                       'operation':'exact_13pt_line_spacing_only','line_changes':line_changes,'table_relative_y_twips_before':905,'table_relative_y_twips_after':-481,
                       'anchor_compensation_purpose':'compensate_text_relative_reflow_and_keep_table_above_footer'}],
        'restored_original_figure_origin':{'paragraph_id':'xml-p178','operation':'move_one_synthetic_blank_from_before_to_after_image',
            'intended_y_restoration_points':31.2,'following_flow_compensation_paragraph_id':'xml-p185','following_space_before_twips':312},'changed_paragraph_ids':sorted(changed),
        'all_other_paragraph_xml_identical':True,'all_public_text_identical':True,
        'candidate_hashes_changed':False,'font_and_column_width_changes':False}
    return write_package(files,root),report


def verify_authorized_avoidance_pdf(pdf,report):
    if report.get('status')!='APPLIED':return
    import pypdfium2 as pdfium
    with pdfium.PdfDocument(pdf) as document:
        if len(document)!=6:raise ValueError('NATIVE_AVOIDANCE_PAGE_COUNT_CHANGED')
        page=document[3]
        figures=[o.get_bounds() for o in page.get_objects() if o.type==3]
        matches=[b for b in figures if abs((b[2]-b[0])-406.95)<.15 and abs((b[3]-b[1])-92.65)<.15]
        if len(matches)!=1 or not 54.5<=matches[0][1]<=55.:
            raise ValueError('NATIVE_AVOIDANCE_Q18_FOOTER_CLEARANCE_FAILED')
        page.close();page=document[4]
        paths=[o.get_bounds() for o in page.get_objects() if o.type==2]
        borders=[b for b in paths if b[0]>=830 and b[2]<=1055 and b[1]<230]
        if len(borders)!=12:raise ValueError('NATIVE_AVOIDANCE_TABLE_GRID_UNPROVEN')
        box=[min(b[0] for b in borders),min(b[1] for b in borders),max(b[2] for b in borders),max(b[3] for b in borders)]
        if box[1]<60 or box[3]>210:raise ValueError('NATIVE_AVOIDANCE_TABLE_FOOTER_CLEARANCE_FAILED')
        page.close()
    report['pdf_clearance']={'status':'PASS','q18_figure_bounds':list(matches[0]),'table_border_bounds':box,
        'scope':'two_authorized_local_collision_targets_only','final_mechanical_gate':'REQUIRED_UNMODIFIED'}
