import React from 'react';

interface ToolButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  label: string;
  icon?: React.ReactNode;
  active?: boolean;
  variant?: 'default' | 'primary' | 'ghost';
  showLabel?: boolean;
}

/** Shared compact toolbar control; labels remain available to assistive tech. */
export const ToolButton = React.forwardRef<HTMLButtonElement, ToolButtonProps>(function ToolButton({
  label,
  icon,
  active = false,
  variant = 'default',
  showLabel = true,
  className = '',
  type = 'button',
  children,
  ...props
}, ref) {
  return (
    <button
      ref={ref}
      type={type}
      className={`szm-tool-button ${className}`}
      data-active={active}
      data-variant={variant}
      aria-label={showLabel ? undefined : label}
      title={props.title ?? label}
      {...props}
    >
      {icon && <span className="flex flex-shrink-0 items-center" aria-hidden="true">{icon}</span>}
      {showLabel && <span>{label}</span>}
      {children}
    </button>
  );
});
