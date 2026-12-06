import React from 'react';
import { CircleHelp } from 'lucide-react';

const numberFormat = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 });
const rupeeFormat = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' });
const monthFormat = new Intl.DateTimeFormat('en-IN', {
  month: 'long',
  year: 'numeric',
  timeZone: 'UTC',
});

export default function RoiCard({ summary, error }) {
  const assumptions = summary?.assumptions;
  const metrics = summary && [
    ['Invoices processed', numberFormat.format(summary.invoices_processed)],
    ['Entries reconciled', numberFormat.format(summary.entries_reconciled)],
    ['Mismatches caught', numberFormat.format(summary.mismatches_caught)],
    ['Estimated hours saved', numberFormat.format(summary.estimated_hours_saved)],
    ['Estimated value saved', rupeeFormat.format(summary.estimated_value_saved)],
  ];

  return (
    <section className="rounded-2xl border border-hairline bg-paper-raised p-6" aria-label="Monthly ROI">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="font-serif text-xl text-ink">Monthly ROI</h2>
          {summary && (
            <p className="mt-1 font-mono text-xs text-ink-muted">
              {monthFormat.format(new Date(`${summary.month}-01T00:00:00Z`))}
            </p>
          )}
        </div>
        {assumptions && (
          <details className="relative">
            <summary className="flex cursor-pointer list-none items-center gap-1.5 text-xs text-brass-deep">
              <CircleHelp size={14} aria-hidden="true" />
              How is this calculated?
            </summary>
            <div className="absolute left-0 z-10 mt-2 w-56 rounded-lg border border-hairline bg-paper p-3 text-xs leading-relaxed text-ink sm:left-auto sm:right-0">
              <p>
                Each invoice saves {assumptions.minutes_per_invoice} min, each reconciled entry saves{' '}
                {assumptions.minutes_per_reconciled_entry} min, and each notice draft saves{' '}
                {assumptions.minutes_per_notice_draft} min.
              </p>
              <p className="mt-2">
                We divide total minutes by 60 and multiply the hours by{' '}
                {rupeeFormat.format(assumptions.rupees_per_hour)} per hour.
              </p>
            </div>
          </details>
        )}
      </div>
      {metrics ? (
        <dl className="mt-4 grid grid-cols-2 gap-4 border-t border-hairline pt-4 sm:grid-cols-3 xl:grid-cols-5">
          {metrics.map(([label, value]) => (
            <div key={label}>
              <dt className="text-xs text-ink-muted">{label}</dt>
              <dd className="mt-1 font-mono text-2xl text-ink">{value}</dd>
            </div>
          ))}
        </dl>
      ) : (
        <p className="mt-4 text-sm text-ink-muted" role="status">
          {error ? 'Monthly ROI is unavailable.' : 'Loading monthly ROI…'}
        </p>
      )}
    </section>
  );
}
