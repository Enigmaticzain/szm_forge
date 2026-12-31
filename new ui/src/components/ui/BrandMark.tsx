import React from 'react';

interface BrandMarkProps {
  size?: number;
  showWordmark?: boolean;
  className?: string;
}

/** Original SZM Forge mark: a cut-corner billet with three machining passes. */
export const BrandMark: React.FC<BrandMarkProps> = ({
  size = 28,
  showWordmark = true,
  className = '',
}) => (
  <div className={`flex items-center gap-2.5 ${className}`} aria-label="SZM Forge">
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      aria-hidden="true"
      className="flex-shrink-0"
    >
      <path d="M3 3h20l6 6v20H3V3Z" fill="var(--szm-accent)" />
      <path d="M23 3v6h6" fill="var(--szm-accent-strong)" />
      <path d="M9 10h14M9 16h10M9 22h14" stroke="var(--szm-accent-contrast)" strokeWidth="2" />
    </svg>
    {showWordmark && (
      <div className="flex flex-col leading-none">
        <span className="text-[13px] font750 tracking-[0.12em] text-[var(--szm-text)]">SZM FORGE</span>
        <span className="mt-1 text-[9px] font-medium tracking-[0.08em] text-[var(--szm-text-muted)]">
          ENGINEERING WORKBENCH
        </span>
      </div>
    )}
  </div>
);
