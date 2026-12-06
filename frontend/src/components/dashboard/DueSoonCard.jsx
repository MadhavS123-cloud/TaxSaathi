import React, { useEffect, useState } from 'react';
import { CalendarDays } from 'lucide-react';
import { Link } from 'react-router-dom';
import { api } from '../../lib/api';

const dateLabel = new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', timeZone: 'UTC' });

export default function DueSoonCard() {
  const [items, setItems] = useState(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;
    api.deadlines.list(7)
      .then((deadlines) => { if (active) setItems(deadlines); })
      .catch(() => { if (active) setFailed(true); });
    return () => { active = false; };
  }, []);

  return (
    <section className="rounded-2xl border border-hairline bg-paper-raised p-6" aria-labelledby="due-soon-heading">
      <div className="flex items-center justify-between gap-3">
        <h2 id="due-soon-heading" className="flex items-center gap-2 font-serif text-xl text-ink">
          <CalendarDays size={17} aria-hidden="true" className="text-brass-deep" /> Due soon
        </h2>
        <Link to="/app/deadlines" className="text-xs text-brass-deep">View deadlines</Link>
      </div>
      <div className="mt-3 h-40 overflow-y-auto border-t border-hairline pt-2" aria-live="polite">
        {failed && <p className="py-2 text-sm text-ink-muted">Compliance deadlines are temporarily unavailable.</p>}
        {!failed && items === null && <p className="py-2 text-sm text-ink-muted">Loading deadlines…</p>}
        {items?.length === 0 && <p className="py-2 text-sm text-ink-muted">No deadlines in the next 7 days.</p>}
        {!!items?.length && (
          <ul className="divide-y divide-hairline">
            {items.map((item) => (
              <li key={item.id} className="flex items-start justify-between gap-3 py-2 text-sm">
                <div>
                  <span className="text-ink">{item.name}</span>
                  {!item.verified && <span className="ml-2 font-mono text-xs text-ink-muted">unverified</span>}
                </div>
                <span className="shrink-0 font-mono text-xs text-brass-deep">
                  {item.days_left === 0 ? 'Today' : dateLabel.format(new Date(item.due_date + 'T00:00:00Z'))}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
