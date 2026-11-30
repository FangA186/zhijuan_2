"""Read the pinned local catalog; request-supplied names never establish identity."""
from collections.abc import Mapping
from copy import deepcopy
import json
from pathlib import Path

_CATALOG = json.loads(Path(__file__).with_name('mainland-2023.json').read_text())
DATA_VERSION = _CATALOG['data_version']
_REGIONS = {
    (province['code'], city['code']): {
        'province_code': province['code'], 'city_code': city['code'],
        'data_version': DATA_VERSION,
        'province_name': province['name'], 'city_name': city['name'],
    }
    for province in _CATALOG['provinces'] for city in province['cities']
}


def list_regions() -> dict:
    """Return a detached catalog so callers cannot mutate trusted validation data."""
    return deepcopy(_CATALOG)


def get_region(province_code: str, city_code: str) -> dict:
    if not isinstance(province_code, str) or not isinstance(city_code, str):
        raise ValueError('省市代码必须为字符串')
    region = _REGIONS.get((province_code, city_code))
    if region is None:
        raise ValueError('省市代码不存在或城市不属于所选省份')
    return dict(region)


def validate_region(region: Mapping) -> dict:
    if not isinstance(region, Mapping):
        raise ValueError('请先选择省份和城市')
    if set(region) != {'province_code', 'city_code', 'data_version'}:
        raise ValueError('地区必须包含省份、城市和数据版本')
    if region['data_version'] != DATA_VERSION:
        raise ValueError('地区数据版本已变化，请重新选择省市')
    trusted = get_region(region['province_code'], region['city_code'])
    return {key: trusted[key] for key in ('province_code', 'city_code', 'data_version')}
