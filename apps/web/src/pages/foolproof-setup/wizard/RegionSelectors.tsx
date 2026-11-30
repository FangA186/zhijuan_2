import React from 'react';
import type { RegionCatalog } from '../../../types/regionalTemplate';
import { WorkbenchSelect } from '../../../components/WorkbenchSelect';

interface PairProps {
  label: string; catalog: RegionCatalog | null; province: string; city: string; optional?: boolean;
  onProvince: (value: string) => void; onCity: (value: string) => void;
}

export const RegionPair: React.FC<PairProps> = ({
  label, catalog, province, city, optional = false, onProvince, onCity,
}) => {
  const provinces = catalog?.provinces || [];
  const cities = provinces.find(item => item.code === province)?.cities || [];
  return <fieldset className="min-w-0 space-y-1">
    <legend className="text-xs font-semibold text-slate-700">{label}</legend>
    <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
      <WorkbenchSelect ariaLabel={`${label}省份`} value={province} onChange={onProvince}
        placeholder={optional ? '未知省份' : '请选择省份'}
        options={[{ value: '', label: optional ? '未知省份' : '请选择省份' }, ...provinces.map(item => ({ value: item.code, label: item.name }))]} />
      <WorkbenchSelect ariaLabel={`${label}城市`} value={city} disabled={!province} onChange={onCity}
        placeholder={optional ? '未知城市' : '请选择城市'}
        options={[{ value: '', label: optional ? '未知城市' : '请选择城市' }, ...cities.map(item => ({ value: item.code, label: item.name }))]} />
    </div>
  </fieldset>;
};
