import { AlertCircle, Check } from 'lucide-react';

const rows = [
  { reference: 'INV-041' },
  { reference: 'INV-042' },
  { reference: 'INV-043', exception: true },
  { reference: 'INV-044' },
  { reference: 'INV-045' },
];

export function SourceBadge() {
  return (
    <span className="inline-block border border-brass-deep px-2 py-1 font-mono text-[11px] leading-tight text-brass-deep">
      Strongly sourced
    </span>
  );
}

export default function HeroVisual() {
  return (
    <figure className="relative">
      <div className="border border-hairline bg-paper-raised">
        <div className="flex justify-between gap-4 border-b border-hairline px-4 py-3">
          <p className="font-serif text-xl">Reconciliation ledger</p>
          <svg aria-hidden="true" viewBox="0 0 48 16" width="48" height="16" className="shrink-0 self-center text-hairline">
            <path d="M1 15V1m8 14V7m8 8V7m8 8V1m8 14V7m8 8V7m6 8V1" stroke="currentColor" />
          </svg>
        </div>
        <ul className="divide-y divide-hairline">
          {rows.map(({ reference, exception }, index) => {
            const Icon = exception ? AlertCircle : Check;

            return (
              <li
                key={reference}
                data-ledger-row
                data-ledger-exception={exception ? '' : undefined}
                style={{ '--ledger-row-index': index }}
                className={`grid grid-cols-[5rem_minmax(0,1fr)] gap-2 px-4 py-3 ${
                  exception ? 'border-l-2 border-l-brass' : ''
                }`}
              >
                <span className="font-mono text-xs leading-5 text-ink-muted">{reference}</span>
                <div className="flex min-w-0 items-start gap-2 text-sm">
                  <Icon aria-hidden="true" className="mt-0.5 shrink-0" size={15} />
                  <div>
                    <p>{exception ? 'Exception: amount differs by ₹180.00' : 'Matched'}</p>
                    {exception && (
                      <span className="mt-2 inline-block border border-brass-deep px-2 py-1 font-mono text-[11px]">
                        Draft reply ready
                      </span>
                    )}
                  </div>
                </div>
              </li>
            );
          })}
        </ul>
      </div>
      <div className="relative -mt-3 ml-auto mr-3 hidden w-fit border border-hairline bg-paper-raised px-4 py-3 sm:block">
        <SourceBadge />
        <p className="mt-2 border border-hairline px-2 py-1 font-mono text-[11px]">
          CGST Act, 2017, Section 61
        </p>
      </div>
      <figcaption className="mt-3 font-mono text-xs text-ink-muted">Illustrative demo data</figcaption>
    </figure>
  );
}
