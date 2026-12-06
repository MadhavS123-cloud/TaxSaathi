import React, { useEffect, useState } from 'react';
import DeskPageHeader from '../components/layout/DeskPageHeader';
import { api } from '../lib/api';

const dateLabel = new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
const windows = [30, 60, 90];

function FilterChip({ label, selected, onClick }) {
  return (
    <button type="button" aria-pressed={selected} onClick={onClick}
      className={`rounded-full border px-3 py-1.5 text-xs ${selected ? 'border-brass text-brass-deep' : 'border-hairline text-ink'}`}>
      {label}
    </button>
  );
}

export default function Deadlines() {
  const [days, setDays] = useState(30);
  const [category, setCategory] = useState(null);
  const [items, setItems] = useState(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;
    api.deadlines.list(days)
      .then((deadlines) => { if (active) setItems(deadlines); })
      .catch(() => { if (active) setFailed(true); });
    return () => { active = false; };
  }, [days]);

  function changeWindow(next) {
    if (next === days) return;
    setItems(null);
    setFailed(false);
    setCategory(null);
    setDays(next);
  }

  const categories = [...new Set(items?.map((item) => item.category))].sort();
  const grouped = new Map();
  for (const item of items ?? []) {
    if (category && item.category !== category) continue;
    if (!grouped.has(item.due_date)) grouped.set(item.due_date, []);
    grouped.get(item.due_date).push(item);
  }

  return (
    <div className="mx-auto max-w-[1400px]">
      <DeskPageHeader title="Compliance deadlines" subtitle="Dates are indicative. Verify against the latest government notification." />
      <div className="mb-4 flex flex-wrap gap-2" role="group" aria-label="Deadline window">
        {windows.map((window) => <FilterChip key={window} label={`Next ${window} days`} selected={window === days} onClick={() => changeWindow(window)} />)}
      </div>
      {!!categories.length && (
        <div className="mb-5 flex flex-wrap gap-2" role="group" aria-label="Filter by category">
          <FilterChip label="All categories" selected={category === null} onClick={() => setCategory(null)} />
          {categories.map((name) => <FilterChip key={name} label={name} selected={category === name} onClick={() => setCategory(name)} />)}
        </div>
      )}
      <div className="space-y-4" aria-live="polite">
        {failed && <p className="text-sm text-ink-muted">Compliance deadlines are temporarily unavailable.</p>}
        {!failed && items === null && <p className="text-sm text-ink-muted">Loading deadlines…</p>}
        {items !== null && grouped.size === 0 && <p className="text-sm text-ink-muted">No deadlines in this view.</p>}
        {[...grouped].map(([dueDate, deadlines]) => (
          <section key={dueDate} className="rounded-2xl border border-hairline bg-paper-raised p-5">
            <h2 className="font-serif text-lg text-ink">{dateLabel.format(new Date(dueDate + 'T00:00:00Z'))}</h2>
            <ul className="mt-2 divide-y divide-hairline">
              {deadlines.map((item) => (
                <li key={item.id} className="flex items-start justify-between gap-4 py-3 text-sm">
                  <div>
                    <p className="font-medium text-ink">{item.name} {!item.verified && <span className="ml-1 font-mono text-xs text-ink-muted">unverified</span>}</p>
                    <p className="text-xs text-ink-muted">{item.form} · {item.category}</p>
                    <p className="mt-1 text-xs text-ink-muted">{item.source_note}</p>
                    {item.override_note && <p className="mt-1 text-xs text-ink">Extension · {item.override_note}</p>}
                  </div>
                  <span className={`shrink-0 font-mono text-xs ${item.days_left < 7 ? 'text-brass-deep' : 'text-ink'}`}>
                    {item.days_left === 0 ? 'Today' : `${item.days_left} ${item.days_left === 1 ? 'day' : 'days'} left`}
                  </span>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </div>
  );
}
