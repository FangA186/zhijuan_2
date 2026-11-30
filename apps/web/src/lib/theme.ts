import { useSyncExternalStore } from 'react';

export type ThemePreference = 'system' | 'light' | 'dark';
export type ResolvedTheme = 'light' | 'dark';

const STORAGE_KEY = 'zhijuan.theme.v1';
const DARK_QUERY = '(prefers-color-scheme: dark)';
const listeners = new Set<() => void>();

let currentPreference: ThemePreference = readStoredPreference();
let currentResolved: ResolvedTheme = resolvePreference(currentPreference);
let initialized = false;

function isValidPreference(value: unknown): value is ThemePreference {
  return value === 'system' || value === 'light' || value === 'dark';
}

function readStoredPreference(): ThemePreference {
  if (typeof window === 'undefined') return 'system';
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    return isValidPreference(raw) ? raw : 'system';
  } catch {
    return 'system';
  }
}

function systemPrefersDark(): boolean {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return false;
  return window.matchMedia(DARK_QUERY).matches;
}

function resolvePreference(pref: ThemePreference): ResolvedTheme {
  if (pref === 'dark' || pref === 'light') return pref;
  return systemPrefersDark() ? 'dark' : 'light';
}

function applyToDocument(pref: ThemePreference, resolved: ResolvedTheme): void {
  if (typeof document === 'undefined') return;
  const root = document.documentElement;
  root.dataset.themePref = pref;
  root.dataset.theme = resolved;
  root.classList.toggle('dark', resolved === 'dark');
  root.style.colorScheme = resolved;
}

function notify(): void {
  listeners.forEach((listener) => listener());
}

function syncFromState(pref: ThemePreference): void {
  currentPreference = pref;
  currentResolved = resolvePreference(pref);
  applyToDocument(currentPreference, currentResolved);
  notify();
}

export function initTheme(): void {
  if (initialized || typeof window === 'undefined') return;
  initialized = true;
  syncFromState(readStoredPreference());

  if (typeof window.matchMedia === 'function') {
    const media = window.matchMedia(DARK_QUERY);
    const onMediaChange = () => {
      if (currentPreference === 'system') syncFromState('system');
    };
    if (typeof media.addEventListener === 'function') {
      media.addEventListener('change', onMediaChange);
    } else if (typeof media.addListener === 'function') {
      media.addListener(onMediaChange);
    }
  }

  window.addEventListener('storage', (event) => {
    if (event.key !== STORAGE_KEY) return;
    syncFromState(isValidPreference(event.newValue) ? event.newValue : 'system');
  });
}

export function setThemePreference(next: ThemePreference): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, next);
  } catch {
    // Ignore storage quota or privacy-mode errors; still apply in memory.
  }
  syncFromState(next);
}

function subscribe(listener: () => void): () => void {
  initTheme();
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function useTheme(): {
  preference: ThemePreference;
  resolved: ResolvedTheme;
  setPreference: (next: ThemePreference) => void;
} {
  const preference = useSyncExternalStore<ThemePreference>(
    subscribe,
    () => currentPreference,
    () => 'system',
  );
  const resolved = useSyncExternalStore<ResolvedTheme>(
    subscribe,
    () => currentResolved,
    () => 'light',
  );
  return { preference, resolved, setPreference: setThemePreference };
}
