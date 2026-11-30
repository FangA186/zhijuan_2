"""Native-only figure presentation from public primitives and frozen Word extents."""
import hashlib
import json
from services import diagram_assets
from services.reference_layout.native_model import own_nodes, R
from services.reference_layout.native_graphic_renderer import native_scientific_png, VERSION
from .native_private_image_geometry import occurrence_geometry


def figure_transform(report,grid_proofs=None,public_values=None,selector_aliases=None):
    report.update(version=VERSION, items=[])
    def transform(data, block, paragraph, rid, paragraph_id):
        asset_id, alt = block['asset_id'], block['alt']
        if asset_id.startswith('system-form-'): return data
        original = diagram_assets.load_native_diagram_png(asset_id, alt)
        if data != original or hashlib.sha256(data).hexdigest() != asset_id:
            raise ValueError('NATIVE_FIGURE_ORIGINAL_ASSET_CHANGED')
        metadata = json.loads((diagram_assets.ASSET_DIR/(asset_id+'.json')).read_text())
        spec = metadata['spec']
        proof=(grid_proofs or {}).get((paragraph_id,rid))
        if proof:
            from services.reference_layout.native_blank_grids import hanzi_grid_spec,render_blank_grid
            alias=(selector_aliases or {}).get(proof['paired_selector'])
            pair=(public_values or {}).get(alias)
            if not pair or pair[0]!='text':raise ValueError('NATIVE_BLANK_GRID_PUBLIC_PAIR_MISSING')
            text=pair[1]
            if proof.get('paired_numbering'):
                from services.reference_layout.native_numbering_roles import check_generated_numbering
                text=check_generated_numbering(text,proof['paired_numbering'])
            if (proof['kind']=='hanzi' and spec!=hanzi_grid_spec() or proof['kind']=='pinyin'
                    and (spec.get('kind')!='pinyin' or spec.get('syllables')!=text.split() or spec.get('blank_count')!=proof['columns'])):
                raise ValueError('NATIVE_BLANK_GRID_PUBLIC_VALUES_CHANGED')
            output=render_blank_grid(proof)
            report['items'].append({'paragraph_id':paragraph_id,'relationship_id':rid,'asset_id':asset_id,
                'presentation':'source_proven_empty_writing_grid','kind':proof['kind'],
                'public_phonetic_prompt_retained_at':alias,'public_content_preserved':True,
                'output_sha256':hashlib.sha256(output).hexdigest()})
            return output
        if spec.get('kind') != 'scientific': return data
        blips = own_nodes(paragraph, './/a:blip')
        candidates = [b for b in blips if b.get('{'+R+'}embed') == rid]
        if len(candidates) != 1: raise ValueError('NATIVE_FIGURE_OCCURRENCE_AMBIGUOUS')
        geometry = occurrence_geometry(paragraph, candidates[0], blips)
        extent = geometry['display_extent_emu']
        from services.reference_layout.native_image_window import visible_top_ratio
        from services.reference_layout.native_visible_figure import visible_scientific_png
        frame=(extent['cx']/12700,extent['cy']/12700)
        output, item = visible_scientific_png(data,spec,frame,visible_top_ratio(paragraph,rid,frame))
        report['items'].append({**item,'asset_id':asset_id,'paragraph_id':paragraph_id,'relationship_id':rid})
        return output
    return transform
