import React from 'react';

interface PanelHeaderProps {
  title: string;
  icon?: React.ReactNode;
  actions?: React.ReactNode;
  className?: string;
}

export const PanelHeader: React.FC<PanelHeaderProps> = ({
  title,
  icon,
  actions,
  className = '',
}) => (
  <div className={`szm-panel-header ${className}`}>
    {icon && <span className="flex flex-shrink-0 items-center text-[var(--szm-accent)]" aria-hidden="true">{icon}</span>}
    <h2 className="szm-panel-title m-0 truncate">{title}</h2>
    {actions && <div className="ml-auto flex flex-shrink-0 items-center gap-1">{actions}</div>}
  </div>
);
