"""Keep immutable uploaded bytes separately from converted/normalized Word input."""
from hashlib import sha256
from functools import lru_cache
import subprocess


@lru_cache(maxsize=1)
def converter_identity():
    from .source_conversion import _soffice
    try:
        result = subprocess.run([_soffice(), '--version'],capture_output=True,text=True,timeout=10,check=True)
        return 'legacy_to_docx-v1; ' + result.stdout.strip()[:160]
    except (OSError,subprocess.SubprocessError):
        return None


def save_input_refs(store, template_id, files, prepared, repairs=None):
    refs=[]
    for (original_name, original_bytes), item in zip(files,prepared,strict=True):
        ref={**store.save(template_id,item['filename'],item['bytes'],item['media_type']), 'role':'original'}
        if item.get('converted_from'):
            ref['converted_from']=item['converted_from']
            ref['converter_version']=converter_identity()
        if (repairs or {}).get(item['filename']):
            ref['docx_repairs']=repairs[item['filename']]
        if sha256(original_bytes).hexdigest()==ref['sha256']:
            origin={k:ref[k] for k in ('asset_id','storage_key','filename','media_type','sha256')}
        else:
            origin=store.save(template_id,original_name,original_bytes)
        ref['original_input_ref']=origin
        ref['original_sha256']=origin['sha256']
        refs.append(ref)
    return refs
