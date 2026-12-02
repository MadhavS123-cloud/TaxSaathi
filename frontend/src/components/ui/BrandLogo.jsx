import React from 'react';

const LOCKUP = {
  cream: '/brand/logo-lockup.png',
  gold: '/brand/logo-lockup.png',
  ink: '/brand/logo-lockup-on-light.png',
};

const MARK = {
  cream: '/brand/logo-mark.png',
  gold: '/brand/logo-mark.png',
  ink: '/brand/logo-mark-on-light.png',
};

const SIZE = {
  sm: { lockup: 'h-8', mark: 'h-8' },
  md: { lockup: 'h-11', mark: 'h-11' },
  lg: { lockup: 'h-14', mark: 'h-14' },
};

export function LogoMark({ className = 'h-8 w-auto', tone = 'cream', title = 'TaxSaathi' }) {
  return (
    <img
      src={MARK[tone] || MARK.cream}
      alt={title}
      className={`${className} w-auto select-none`}
      draggable="false"
    />
  );
}

/** @deprecated Use LogoMark. Kept so existing imports keep working. */
export const ColumnMark = LogoMark;

export default function BrandLogo({
  variant = 'lockup',
  tone = 'cream',
  size = 'sm',
  className = '',
}) {
  const scale = SIZE[size] || SIZE.sm;

  if (variant === 'mark') {
    return <LogoMark className={`${scale.mark} ${className}`} tone={tone} />;
  }

  return (
    <img
      src={LOCKUP[tone] || LOCKUP.cream}
      alt="TaxSaathi"
      className={`${scale.lockup} w-auto select-none ${className}`}
      draggable="false"
    />
  );
}
