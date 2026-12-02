import React from 'react';
import { LogoMark } from './BrandLogo';

export default function BrandWatermark({ opacity = 0.03, position = 'bottom-right' }) {
  const baseClasses = 'absolute pointer-events-none z-[-1]';

  let positionClasses = '';
  if (position === 'bottom-right') {
    positionClasses = 'bottom-0 right-0 translate-x-[20%] translate-y-[20%]';
  } else if (position === 'center') {
    positionClasses = 'top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2';
  }

  return (
    <div
      className={`${baseClasses} ${positionClasses}`}
      style={{ opacity }}
      aria-hidden="true"
      tabIndex="-1"
    >
      <LogoMark className="h-[65vh] w-auto" tone="ink" title="" />
    </div>
  );
}
