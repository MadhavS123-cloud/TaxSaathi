import React from 'react';

export default function ConfidenceBadge({ level, reason }) {
  if (!level) return null;

  const isLow = level === 'Low';
  const colors = isLow ? 'border-brass text-brass-deep' : 'border-hairline text-ink';

  return (
    <span
      className={`inline-flex rounded-full border bg-paper px-2.5 py-1 font-mono text-xs ${colors}`}
      title={reason || undefined}
    >
      {{
        High: 'Strongly sourced',
        Medium: 'Partly sourced',
        Low: 'Weakly sourced - verify carefully',
      }[level]}
    </span>
  );
}
