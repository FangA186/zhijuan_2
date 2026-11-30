import { useCallback, useEffect, useId, useRef, useState, type CSSProperties, type KeyboardEvent } from 'react';

export type SelectOption = {
  value: string;
  label: string;
  disabled?: boolean;
};

type Props = {
  id?: string;
  ariaLabel?: string;
  value: string;
  options: ReadonlyArray<SelectOption>;
  onChange: (value: string) => void;
  placeholder?: string;
  disabled?: boolean;
  className?: string;
  compact?: boolean;
};

export function WorkbenchSelect({
  id, ariaLabel, value, options, onChange, placeholder = '请选择', disabled = false, className = '', compact = false,
}: Props) {
  const listId = useId();
  const rootRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(-1);
  const [menuStyle, setMenuStyle] = useState<CSSProperties>({});

  const selected = options.find(opt => opt.value === value);
  const displayLabel = selected ? selected.label : placeholder;
  const isPlaceholder = !selected || (selected.value === '' && Boolean(selected.disabled));

  const reposition = useCallback(() => {
    const el = triggerRef.current;
    if (!el || typeof window === 'undefined') return;
    const rect = el.getBoundingClientRect();
    const width = Math.min(Math.max(rect.width, 136), window.innerWidth - 16);
    const left = Math.max(8, Math.min(rect.left, window.innerWidth - width - 8));
    const spaceBelow = window.innerHeight - rect.bottom - 12;
    const spaceAbove = rect.top - 12;
    const openUp = spaceBelow < 180 && spaceAbove > spaceBelow;
    const maxHeight = Math.min(264, Math.max(120, openUp ? spaceAbove : spaceBelow));
    setMenuStyle(openUp
      ? { position: 'fixed', left, width, bottom: window.innerHeight - rect.top + 4, maxHeight }
      : { position: 'fixed', left, width, top: rect.bottom + 4, maxHeight });
  }, []);

  useEffect(() => {
    if (!open || typeof document === 'undefined' || typeof window === 'undefined') return;
    reposition();
    const onPointerDown = (event: MouseEvent) => {
      const target = event.target as Node | null;
      if (rootRef.current?.contains(target) || menuRef.current?.contains(target)) return;
      setOpen(false);
    };
    const onKeyDown = (event: globalThis.KeyboardEvent) => {
      if (event.key !== 'Escape') return;
      event.preventDefault();
      event.stopPropagation();
      setOpen(false);
      triggerRef.current?.focus();
    };
    const onScrollOrResize = (event: Event) => {
      if (menuRef.current && event.target instanceof Node && menuRef.current.contains(event.target)) return;
      reposition();
    };
    document.addEventListener('mousedown', onPointerDown, true);
    window.addEventListener('keydown', onKeyDown, true);
    window.addEventListener('resize', onScrollOrResize);
    window.addEventListener('scroll', onScrollOrResize, true);
    return () => {
      document.removeEventListener('mousedown', onPointerDown, true);
      window.removeEventListener('keydown', onKeyDown, true);
      window.removeEventListener('resize', onScrollOrResize);
      window.removeEventListener('scroll', onScrollOrResize, true);
    };
  }, [open, reposition]);

  useEffect(() => {
    if (!open) return;
    const idx = options.findIndex(opt => opt.value === value && !opt.disabled);
    setActiveIndex(idx >= 0 ? idx : options.findIndex(opt => !opt.disabled));
  }, [open, value, options]);

  const choose = (opt: SelectOption) => {
    if (opt.disabled) return;
    setOpen(false);
    if (opt.value !== value) onChange(opt.value);
    triggerRef.current?.focus();
  };

  const move = (step: number) => {
    if (!options.length) return;
    let next = activeIndex;
    for (let i = 0; i < options.length; i += 1) {
      next = (next + step + options.length) % options.length;
      if (!options[next].disabled) { setActiveIndex(next); return; }
    }
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLButtonElement>) => {
    if (disabled) return;
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      if (!open) setOpen(true); else move(1);
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      if (!open) setOpen(true); else move(-1);
    } else if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      if (!open) setOpen(true);
      else if (activeIndex >= 0 && options[activeIndex]) choose(options[activeIndex]);
    } else if (event.key === 'Tab' && open) {
      setOpen(false);
    }
  };

  return <div ref={rootRef} className={`wb-select${compact ? ' is-compact' : ''}${className ? ` ${className}` : ''}`}>
    <button
      ref={triggerRef}
      id={id}
      type="button"
      role="combobox"
      aria-label={ariaLabel}
      aria-expanded={open}
      aria-haspopup="listbox"
      aria-controls={open ? listId : undefined}
      disabled={disabled}
      className={`wb-select-trigger${open ? ' is-open' : ''}${isPlaceholder ? ' is-placeholder' : ''}`}
      onClick={() => { if (!disabled) setOpen(prev => !prev); }}
      onKeyDown={handleKeyDown}
    >
      <span className="wb-select-value">{displayLabel}</span>
      <svg className="wb-select-chevron" width="14" height="14" viewBox="0 0 16 16" fill="none" aria-hidden="true">
        <path d="M4 6l4 4 4-4" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    </button>
    {open && !disabled && (
      <div
        ref={menuRef}
        id={listId}
        role="listbox"
        aria-label={ariaLabel}
        className="wb-select-menu"
        style={menuStyle}
        onClick={event => event.stopPropagation()}
      >
        {options.map((opt, idx) => {
          const isSelected = opt.value === value;
          const isActive = idx === activeIndex;
          return <button
            key={`${opt.value}-${idx}`}
            type="button"
            role="option"
            aria-selected={isSelected}
            disabled={opt.disabled}
            className={`wb-select-option${isSelected ? ' is-selected' : ''}${isActive ? ' is-active' : ''}`}
            onMouseEnter={() => { if (!opt.disabled) setActiveIndex(idx); }}
            onClick={() => choose(opt)}
          >
            <span className="wb-select-option-label">{opt.label}</span>
            {isSelected && <svg className="wb-select-check" width="14" height="14" viewBox="0 0 16 16" fill="none" aria-hidden="true">
              <path d="M3.5 8.5l3 3 6-6.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
            </svg>}
          </button>;
        })}
      </div>
    )}
  </div>;
}
