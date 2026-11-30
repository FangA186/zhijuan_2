"""Source-owner regions retain empty structural paragraphs and flow barriers."""
import re
from .native_model import q
from .native_selectors import flatten_selectors

def regions(ids,manifest,facts,sources):
    entries={e['paragraph_id']:e for e in manifest['entries']};regions=[];owner=None;flow=None;barrier=False
    for pid in ids:
        entry=entries.get(pid)
        if entry is None:
            from .native_model import own_nodes
            if own_nodes(sources[pid], './/w:t|.//a:blip|.//w:txbxContent'):
                raise ValueError('NATIVE_SOURCE_FLOW_CONTENT_UNMAPPED')
            entry={}  # Source-only empty/break paragraphs retain their exact XML.
        selectors=flatten_selectors(entry.get('selectors',[]))+flatten_selectors(list(entry.get('images',{}).values()))
        normalize=lambda value:re.sub(r'^mat_','',value).split('.')[0]
        owners={normalize(s.split('/')[0]) for s in selectors if not s.startswith('context/')}
        if entry.get('answer_space_for'):owners.add(normalize(entry['answer_space_for']))
        selected='|'.join(sorted(owners)) if owners else owner
        measured=facts.get(pid,{})
        current_flow=tuple(measured.get('first_flow',flow or ()))
        cross=measured.get('flow_count',0)>1 and sources[pid].getparent().tag==q('body')
        if not regions or selected!=owner or current_flow!=flow or cross or barrier:
            regions.append({'owner':selected,'source_flow':list(current_flow),'paragraph_ids':[]})
        regions[-1]['paragraph_ids'].append(pid)
        owner,flow,barrier=selected,current_flow,cross
    return regions

