import { useEffect, useState } from 'react';
import { api } from '../../lib/api';
import type { RegionCatalog } from '../../types/regionalTemplate';
import { RegionPair } from '../foolproof-setup/wizard/RegionSelectors';
import { resolveRegionLabel } from './regionSelection';

export function ConversationRegionField({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const [catalog, setCatalog] = useState<RegionCatalog | null>(null);
  const [province, setProvince] = useState('');
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState(0);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    let disposed = false;
    setLoading(true); setError('');
    void api.getRegions().then(result => {
      if (!disposed) setCatalog(result);
    }).catch(() => {
      if (!disposed) setError('省市列表读取失败，请重试。');
    }).finally(() => { if (!disposed) setLoading(false); });
    return () => { disposed = true; };
  }, [attempt]);
  useEffect(() => {
    if (!catalog || !value) return;
    const selected = resolveRegionLabel(catalog, value);
    setProvince(selected.province);
    if (!selected.city) onChange('');
  }, [catalog, value]);
  const selectedProvince = catalog?.provinces.find(item => item.code === province);
  const selected = catalog ? resolveRegionLabel(catalog, value) : { province: '', city: '' };
  const city = selected.province === province ? selected.city : '';
  const chooseProvince = (code: string) => {
    setProvince(catalog?.provinces.some(item => item.code === code) ? code : '');
    onChange('');
  };
  const chooseCity = (code: string) => {
    const selectedCity = selectedProvince?.cities.find(item => item.code === code);
    onChange(selectedCity && selectedProvince ? selectedProvince.name + selectedCity.name : '');
  };
  return <div className="min-w-0">
    <RegionPair label="目标地区" catalog={catalog} province={province} city={city}
      onProvince={chooseProvince} onCity={chooseCity} />
    {loading && <p role="status" className="mt-1 text-zinc-500">正在加载省市…</p>}
    {!loading && !error && province && !city && <p className="mt-1 text-zinc-500">请选择该省份下的城市。</p>}
    {error && <div role="alert" className="mt-1 text-red-700">{error}
      <button type="button" onClick={() => setAttempt(old => old + 1)} className="ml-2 underline">重新读取省市</button>
    </div>}
  </div>;
}
