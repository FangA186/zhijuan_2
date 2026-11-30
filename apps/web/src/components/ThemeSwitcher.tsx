import { Monitor, Moon, Sun } from 'lucide-react';
import { useTheme, type ThemePreference } from '../lib/theme';
import './themeSwitcher.css';

const THEME_OPTIONS: ReadonlyArray<{
  value: ThemePreference;
  label: string;
  Icon: typeof Monitor;
}> = [
  { value: 'system', label: '跟随系统', Icon: Monitor },
  { value: 'light', label: '浅色', Icon: Sun },
  { value: 'dark', label: '深色', Icon: Moon },
];

export function ThemeSwitcher() {
  const { preference, setPreference } = useTheme();

  return (
    <div className="zj-theme-switcher" role="radiogroup" aria-label="界面主题">
      {THEME_OPTIONS.map(({ value, label, Icon }) => {
        const active = preference === value;
        return (
          <button
            key={value}
            type="button"
            role="radio"
            aria-checked={active}
            aria-label={label}
            title={label}
            data-theme-option={value}
            className={`zj-theme-btn${active ? ' is-active' : ''}`}
            onClick={() => setPreference(value)}
          >
            <Icon size={15} strokeWidth={1.8} aria-hidden="true" />
            <span className="zj-theme-tip" aria-hidden="true">{label}</span>
          </button>
        );
      })}
    </div>
  );
}
