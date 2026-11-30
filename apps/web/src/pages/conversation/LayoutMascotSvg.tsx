export function LayoutMascotSvg({ busy = false, open = false }: { busy?: boolean; open?: boolean }) {
  return (
    <svg viewBox="0 0 72 72" width="60" height="60" aria-hidden="true"
      className={`layout-mascot-svg${busy ? ' is-busy' : ''}${open ? ' is-open' : ''}`}>
      <defs>
        <linearGradient id="lmBody" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#138a63" />
          <stop offset="100%" stopColor="#086547" />
        </linearGradient>
        <linearGradient id="lmFace" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#fffdf8" />
          <stop offset="100%" stopColor="#f2f7f4" />
        </linearGradient>
      </defs>
      <ellipse cx="36" cy="66" rx="18" ry="4" fill="#08654726" className="lm-shadow" />
      <g className="lm-float">
        {/* Little graduation / scholar cap */}
        <path d="M18 22 L36 13 L54 22 L36 30 Z" fill="#0f4c38" />
        <rect x="25" y="23" width="22" height="5" rx="2.5" fill="#0a3b2b" />
        <g className="lm-tassel">
          <path d="M51 23 L56 32" stroke="#f5b942" strokeWidth="2.2" strokeLinecap="round" />
          <circle cx="56.5" cy="33.5" r="2.6" fill="#f5b942" />
        </g>
        {/* Head */}
        <rect x="19" y="24" width="34" height="26" rx="13" fill="url(#lmBody)" />
        <rect x="23" y="28" width="26" height="18" rx="9" fill="url(#lmFace)" />
        {/* Blinking eyes */}
        <g className="lm-eyes">
          <circle cx="31" cy="36.5" r="2.5" fill="#133a2c" />
          <circle cx="41" cy="36.5" r="2.5" fill="#133a2c" />
          <circle cx="31.8" cy="35.6" r="0.8" fill="#ffffff" />
          <circle cx="41.8" cy="35.6" r="0.8" fill="#ffffff" />
        </g>
        {/* Cheeks & smile */}
        <ellipse cx="26.8" cy="40" rx="2.4" ry="1.4" fill="#f7a8a8" opacity="0.7" />
        <ellipse cx="45.2" cy="40" rx="2.4" ry="1.4" fill="#f7a8a8" opacity="0.7" />
        <path d="M32.5 41 Q36 44.5 39.5 41" fill="none" stroke="#133a2c" strokeWidth="1.8" strokeLinecap="round" />
        {/* Body cloak */}
        <path d="M24 49 C24 46 48 46 48 49 L51 60 C51 62 21 62 21 60 Z" fill="url(#lmBody)" />
        {/* Tiny paper sheet emblem */}
        <rect x="31" y="51" width="10" height="8" rx="1.5" fill="#ffffff" opacity="0.92" />
        <line x1="33" y1="54" x2="39" y2="54" stroke="#086547" strokeWidth="1.2" strokeLinecap="round" />
        <line x1="33" y1="56.8" x2="37.5" y2="56.8" stroke="#086547" strokeWidth="1.2" strokeLinecap="round" />
        {/* Waving right hand holding mini pen */}
        <g className="lm-hand">
          <circle cx="54" cy="49" r="4" fill="#138a63" />
          <path d="M55 47 L62 40" stroke="#f5b942" strokeWidth="2.4" strokeLinecap="round" />
          <circle cx="62.5" cy="39.5" r="1.3" fill="#fff7d6" />
        </g>
        <circle cx="18" cy="52" r="3.6" fill="#138a63" />
      </g>
    </svg>
  );
}
