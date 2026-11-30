"""Restore measured question starts by adding proven missing whitespace only."""
from .native_linebox_probe import package,write_package
from .native_model import NS,q
from .native_flow_spacing import add_measured_after


def _table_follows(paragraph,target,targets,before,actual,flow,delta,cumulative):
    table=next((n for n in target.iterancestors(q('tbl')) if n.getparent().tag==q('body')),None)
    if table is None or paragraph.getnext() is not table:return False
    descendants=set(table.findall('.//w:p',NS));checked=[]
    for pid,node in targets.items():
        if node not in descendants or pid not in before or pid not in actual:continue
        a,b=before[pid],actual[pid]
        if a.get('first_top') is None or b.get('first_top') is None:continue
        if a['first_flow']!=b['first_flow'] or tuple(a['first_flow'])!=flow:return False
        shift=b['first_top']-a['first_top']-cumulative
        if abs(shift-delta)>.5:return False
        checked.append(pid)
    return bool(checked)


def align_question_starts(output, before, actual, regions, ids, measure):
    corrections=[]
    for attempt in range(2):
        files,root=package(output)
        targets=dict(zip(ids,root.findall('.//w:p',NS),strict=True))
        cumulative={};previous=None;changed=False
        for region in regions:
            common=[pid for pid in region['paragraph_ids'] if pid in before and pid in actual]
            if not common:
                continue
            pid=common[0];a,b=before[pid],actual[pid]
            flow=tuple(a['first_flow'])
            if (a.get('first_top') is not None and b.get('first_top') is not None
                    and a['first_flow']==b['first_flow'] and a['flow_count']==b['flow_count']==1):
                delta=b['first_top']-a['first_top']-cumulative.get(flow,0)
                if delta>.5 and previous and previous['flow']==flow:
                    anchor=previous['paragraph_id']
                    if targets[anchor].getnext() is targets[pid]:
                        correction=add_measured_after(files,targets[anchor],delta,following=targets[pid])
                    elif _table_follows(targets[anchor],targets[pid],targets,before,actual,flow,delta,cumulative.get(flow,0)):
                        correction=add_measured_after(files,targets[anchor],delta)
                        correction['scope']='uniform_adjacent_table_translation'
                    else:raise ValueError('NATIVE_SOURCE_SPACING_NONADJACENT')
                    cumulative[flow]=cumulative.get(flow,0)+correction['added_flow_twips']/20
                    corrections.append({'pass':attempt+1,'question_anchor':pid,'source_top':a['first_top'],
                        'prior_actual_top':b['first_top'],'padding_paragraph_id':anchor,**correction})
                    changed=True
            body=[p for p in region['paragraph_ids'] if targets[p].getparent().tag in {q('body'),q('tc')}]
            if body:
                previous={'flow':tuple(before[common[-1]]['last_flow']),'paragraph_id':body[-1]}
        if not changed:
            break
        output=write_package(files,root);actual=measure(output)
    mismatches=[];checked=[]
    for region in regions:
        common=[pid for pid in region['paragraph_ids'] if pid in before and pid in actual]
        if not common:continue
        pid=common[0];a,b=before[pid],actual[pid]
        if (a.get('first_top') is None or b.get('first_top') is None
                or a['first_flow']!=b['first_flow'] or a['flow_count']!=1 or b['flow_count']!=1):continue
        delta=b['first_top']-a['first_top'];checked.append(pid)
        if abs(delta)>.5:
            mismatches.append({'code':'QUESTION_REGION_POSITION_CHANGED','paragraph_id':pid,'delta_points':round(delta,3)})
    return output,actual,{'corrections':corrections,'checked_anchors':checked,'failures':mismatches}
