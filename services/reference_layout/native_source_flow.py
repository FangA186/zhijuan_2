"""Retain frozen question regions by measured empty flow, never by smaller text."""
from copy import deepcopy
import re
from lxml import etree as ET
import pypdfium2 as pdfium
from .native_model import NS,q
from .native_linebox_probe import package,write_package
from .native_linebox_flow import document_columns
from .native_linebox_pdf import unchanged_probe
from .native_source_flow_probe import make_flow_probe,flow_line_facts,exact_flow_steps,image_flow_failures
from .native_selectors import flatten_selectors
from .native_flow_spacing import add_measured_after,padding_paragraph

VERSION='native-source-question-flow.v1'


class SourceFlowError(ValueError):
    def __init__(self,report,candidate_docx=None):
        report['status']='FAIL'
        self.report=report
        self.candidate_docx=candidate_docx
        super().__init__('NATIVE_SOURCE_FLOW_REGION_UNSUPPORTED')


def _restore(source,actual):
    changed=0
    for left,right in zip(source.findall('.//w:p',NS),actual.findall('.//w:p',NS),strict=True):
        for tag in ('keepNext','pageBreakBefore'):
            old=right.find('w:pPr/w:'+tag,NS);wanted=left.find('w:pPr/w:'+tag,NS)
            if (ET.tostring(old) if old is not None else None)==(ET.tostring(wanted) if wanted is not None else None):continue
            if old is not None:old.getparent().remove(old)
            if wanted is not None:
                props=right.find('w:pPr',NS)
                if props is None:props=ET.Element(q('pPr'));right.insert(0,props)
                props.append(deepcopy(wanted))
            changed+=1
    for left,right in zip(source.findall('.//w:tr',NS),actual.findall('.//w:tr',NS),strict=True):
        old=right.find('w:trPr/w:tblHeader',NS);wanted=left.find('w:trPr/w:tblHeader',NS)
        if old is not None:old.getparent().remove(old)
        if wanted is not None:
            props=right.find('w:trPr',NS)
            if props is None:props=ET.Element(q('trPr'));right.insert(0,props)
            props.append(deepcopy(wanted))
    return changed


def _add_empty_lines(paragraph,count):
    if not count:return
    run=ET.Element(q('r'));properties=paragraph.find('w:r/w:rPr',NS)
    if properties is None:properties=paragraph.find('w:pPr/w:rPr',NS)
    if properties is not None:run.append(deepcopy(properties))
    for _ in range(count):ET.SubElement(run,q('br'))
    paragraph.append(run)


from .native_source_regions import regions as _regions


def preserve_question_flow(source,candidate,manifest,ids,converter):
    sf,sr=package(source);files,root=package(candidate)
    from .native_source_flow_frames import frame_facts
    frame_binding=frame_facts(source,candidate,ids)
    columns=document_columns(sf,sr)
    if document_columns(files,root)!=columns:raise ValueError('NATIVE_SOURCE_FLOW_COLUMNS_CHANGED')
    report={'version':VERSION,'status':'REVIEW','restored_source_pagination':_restore(sr,root),
            'regions':[],'table_rows':[],'failures':[],'probe_ink_unchanged':True,'frozen_frames':frame_binding}
    candidate=write_package(files,root)
    def measure(data):
        marked,allowed=make_flow_probe(data,ids);pdf=converter(data);probe=converter(marked)
        unchanged_probe(pdf,probe)
        if data==source and frame_binding.get('source_frames'):
            from .native_image_probe import image_annotations
            frame_binding['source_pdf_image_anchors']=image_annotations(probe)
        steps=exact_flow_steps(data,ids)
        measured=flow_line_facts(probe,allowed,columns,steps)
        missing=sorted(allowed-set(measured))
        if missing:
            refined,refined_ids=make_flow_probe(data,ids,missing)
            refined_pdf=converter(refined);unchanged_probe(pdf,refined_pdf)
            measured=flow_line_facts(refined_pdf,refined_ids,columns,steps)
            report.setdefault('character_probe_refinements',[]).append({'paragraph_ids':missing,'ink_unchanged':True})
            missing=sorted(allowed-set(measured))
        if missing:
            from .native_source_flow_glyphs import locate_whole_paragraphs
            try:
                fallback=locate_whole_paragraphs(data,pdf,missing,ids,columns,steps)
                measured.update(fallback)
                report.setdefault('glyph_fallbacks',[]).append(fallback)
                missing=sorted(allowed-set(measured))
            except (ValueError,pdfium.PdfiumError) as exc:
                code=str(exc) if str(exc).startswith('NATIVE_') else 'NATIVE_SOURCE_FLOW_GLYPH_PDF_UNREADABLE'
                report['failures'].append({'code':code,'paragraph_ids':missing})
        if missing or not measured:
            report['failures'].append({'code':'SOURCE_FLOW_MEASUREMENT_MISSING','paragraph_ids':missing})
            raise SourceFlowError(report)
        return measured
    before,actual=measure(source),measure(candidate)
    sources=dict(zip(ids,sr.findall('.//w:p',NS),strict=True))
    targets=dict(zip(ids,root.findall('.//w:p',NS),strict=True))
    index={node:pid for pid,node in sources.items()}
    facts=lambda mapping,pid:mapping.get(pid,{'line_count':1,'height':None,'uniform_height':True})
    for row_index,row in enumerate(sr.findall('.//w:tr',NS)):
        pids=[index[p] for p in row.findall('.//w:p',NS)]
        original=max(facts(before,p)['line_count'] for p in pids)
        current=max(facts(actual,p)['line_count'] for p in pids)
        if current>original:
            report['failures'].append({'code':'TABLE_ROW_CAPACITY','row':row_index,'source_lines':original,'actual_lines':current});continue
        changes=[]
        for pid in pids:
            delta=facts(before,pid)['line_count']-facts(actual,pid)['line_count']
            if delta>0:_add_empty_lines(targets[pid],delta);changes.append({'paragraph_id':pid,'blank_lines':delta})
        report['table_rows'].append({'row':row_index,'source_max_lines':original,'actual_max_lines':current,'padding':changes})
    regions=_regions(ids,manifest,before,sources)
    blanked={entry['paragraph_id'] for entry in manifest['entries'] if entry.get('action')=='blank'}
    for region_index,region in enumerate(regions):
        body=[pid for pid in region['paragraph_ids'] if sources[pid].getparent().tag==q('body')]
        delta=0.;steps=[];unsupported=[];blank_padding=[]
        for pid in body:
            a,b=facts(before,pid),facts(actual,pid)
            if pid in blanked:
                missing=a['line_count']-b['line_count']
                if missing>0:
                    _add_empty_lines(targets[pid],missing);blank_padding.append({'paragraph_id':pid,'blank_lines':missing})
                continue
            if a['line_count']==b['line_count']:continue
            source_lines=a.get('estimated_line_count') or a['line_count']
            if (b['line_count'] < source_lines and a.get('height') and b.get('height')
                    and abs(a['height']-b['height'])<=.25):
                # 候选更短时只需补白；估计行数只用于补白，不会掩盖溢出。
                delta+=(source_lines-b['line_count'])*a['height'];continue
            if (not a['uniform_height'] or not b['uniform_height']) and all(
                    x.get('measured_extent') is not None and x['height'] is not None for x in (a,b)) and abs(a['height']-b['height'])<=.25:
                delta+=a['measured_extent']-b['measured_extent'];continue
            if (a['height'] is None or b['height'] is None or not a['uniform_height'] or not b['uniform_height']
                    or abs(a['height']-b['height'])>.25):unsupported.append({'paragraph_id':pid,'source':a,'actual':b});continue
            step=a['height'];delta+=(a['line_count']-b['line_count'])*step;steps.append(step)
        item={**region,'net_empty_flow_points':round(delta,3),'blank_lines':0,**({'blank_padding':blank_padding} if blank_padding else {})}
        margin=sr.find('w:body/w:sectPr/w:pgMar',NS);bottom=float(margin.get(q('bottom'),'0'))/20 if margin is not None else 0
        last_fact=before.get(body[-1],{}) if body else {};next_flow=regions[region_index+1]['source_flow'] if region_index+1<len(regions) else region['source_flow']
        slack=max(0,last_fact.get('last_bottom',bottom)-bottom)
        uses_slack=(delta<-.5 and next_flow!=region['source_flow'] and -delta<=slack+.5)
        if uses_slack:item['used_source_column_slack_points']=round(-delta,3)
        if unsupported or (delta<-.5 and not uses_slack):
            report['failures'].append({'code':'QUESTION_REGION_CAPACITY','owner':region['owner'],'paragraph_ids':unsupported,'net_points':round(delta,3)})
        elif delta>.5:
            last=padding_paragraph(body,before,actual,delta)
            height=facts(actual,last)['height'] if last else None
            count=round(delta/height) if height else 0
            if not height or abs(delta-count*height)>.5 or count>100:
                if last:
                    item['measured_spacing']=add_measured_after(files,targets[last],delta)
                    item['padding_paragraph_id']=last
                else:report['failures'].append({'code':'QUESTION_REGION_GRID_UNSUPPORTED','owner':region['owner'],'net_points':delta})
            else:
                _add_empty_lines(targets[last],count);item.update(blank_lines=count,padding_paragraph_id=last)
        report['regions'].append(item)
    if report['failures']:raise SourceFlowError(report)
    output=write_package(files,root);final=measure(output)
    from .native_flow_alignment import align_question_starts
    output,final,alignment=align_question_starts(output,before,final,regions,ids,measure)
    _,aligned_root=package(output)
    targets=dict(zip(ids,aligned_root.findall('.//w:p',NS),strict=True))
    report['position_alignment']=alignment
    report['failures'].extend(alignment['failures'])
    for region in regions:
        common=[p for p in region['paragraph_ids'] if p in before and p in final]
        if not common:
            if all(not sources[p].xpath('.//w:t|.//a:blip',namespaces=NS) and
                   ET.tostring(sources[p])==ET.tostring(targets[p]) for p in region['paragraph_ids']):
                region['unchanged_empty_source_flow']=True;continue
            entries=[e for e in manifest['entries'] if e['paragraph_id'] in region['paragraph_ids']]
            has_images=any(e.get('images') for e in entries)
            text_empty=all(not ''.join(node.xpath('./w:r/w:t/text()',namespaces=NS)).strip()
                for pid in region['paragraph_ids'] for node in (sources[pid],targets[pid])
                if node.getparent().tag in {q('body'),q('tc')})
            occurrences=sum(frame_binding['occurrences_by_paragraph'].get(pid,0) for pid in region['paragraph_ids'])
            if has_images and text_empty and occurrences:
                region['frozen_image_only_region']=True;continue
            report['failures'].append({'code':'SOURCE_REGION_ANCHOR_MISSING','owner':region['owner']});continue
        pid=common[0]
        if before[pid]['first_flow']!=final[pid]['first_flow']:
            report['failures'].append({'code':'QUESTION_REGION_FLOW_CHANGED','owner':region['owner'],
                'paragraph_id':pid,'source_flow':before[pid]['first_flow'],'actual_flow':final[pid]['first_flow']})
    for pid,node in sources.items():
        if node.getparent().tag==q('tc') and pid in before:
            if pid not in final or before[pid]['first_flow']!=final[pid]['first_flow']:
                report['failures'].append({'code':'SOURCE_TABLE_CELL_FLOW_CHANGED','paragraph_id':pid})
    report['failures']+=image_flow_failures(converter(source),converter(output),columns,frame_binding)
    for region in regions:
        if not region.get('frozen_image_only_region'):continue
        proof=[p for p in frame_binding.get('verified_pdf_crop_occurrences',[])+frame_binding.get('verified_pdf_occurrences',[]) if p['paragraph_id'] in region['paragraph_ids']]
        if proof:region['image_occurrence_measurements']=proof
        else:report['failures'].append({'code':'SOURCE_IMAGE_REGION_PROOF_MISSING','owner':region['owner']})
    report['status']='FAIL' if report['failures'] else 'APPLIED'
    if report['failures']:raise SourceFlowError(report,output)
    return output,report
