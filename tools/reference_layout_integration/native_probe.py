"""Read-only integration feasibility: service negatives + public-only fixture adapter."""
import argparse
import hashlib
import json
from pathlib import Path

from .native_probe_core import render_native_probe
from .native_probe_fixture import bundle
from .native_probe_services import run_service_cases


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    output=Path(args.output)
    output.mkdir(parents=True,exist_ok=True)
    if (output/'results.json').exists():
        raise ValueError('Use a new probe evidence directory')
    fixture=bundle()
    cases=run_service_cases(fixture)
    artifacts,report=render_native_probe(**fixture)
    saved=[]
    for audience,name,media,data in artifacts:
        target=output/name
        target.write_bytes(data)
        saved.append({'audience':audience,'name':name,'media_type':media,
                      'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)})
    result={'phase':'ISOLATED_FEASIBILITY_ONLY','db_writes':False,'model_calls':0,
            'created_locked_or_completed_state':False,'existing_services_modified':False,
            'service_cases':cases,'public_fixture_adapter':{'fit_report':report,'artifacts':saved},
            'fixture_boundary':'20 synthetic short_answer public objects with pre-exploded fragments and six local PNG fixtures; NOT actual Hermes plan/rows or a complete exam',
            'production_ready':False}
    (output/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    manifest={'source':fixture['source_manifest'],'bindings':fixture['bindings'],
              'public_projection':fixture['public_projection'],
              'public_assets':{key:{'sha256':value['sha256'],'media_type':value['media_type'],
                  'bytes':len(value['data'])} for key,value in fixture['public_assets'].items()},
              'synthetic_fixture':True}
    (output/'fixture-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
    print(json.dumps({'source_reuse':cases['actual_source_reuse'],
                      'adapter_report':report,'production_ready':False},ensure_ascii=False))


if __name__=='__main__':
    main()
