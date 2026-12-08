import { useEffect, useRef } from 'react';
import { SourceBadge } from './HeroVisual';

const results = [
  ['ITC at risk', 150180],
  ['Matched', 24],
  ['In books but missing in 2B', 3],
  ['In 2B but missing in books', 1],
  ['Amount mismatch', 2],
];

const deadlines = [
  ['Client documents', 'in 3 days'],
  ['Notice review', 'in 5 days'],
  ['Return preparation', 'in 8 days'],
];

const rupees = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  minimumFractionDigits: 2,
});

function formatResult(value, index) {
  return index === 0 ? rupees.format(value) : String(value);
}

function ItcResults() {
  const resultsRef = useRef(null);

  useEffect(() => {
    const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
    if (motion.matches || !('IntersectionObserver' in window)) return;

    const list = resultsRef.current;
    let disposed = false;
    let stopCountUp;

    const observer = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) return;

      observer.disconnect();
      if (motion.matches) return;

      import('./animateDemoNumbers').then(({ animateDemoNumbers }) => {
        if (!disposed && !motion.matches) {
          stopCountUp = animateDemoNumbers(list, results, formatResult, motion);
        }
      }).catch(() => {
        // The preview already displays its final values.
      });
    }, { rootMargin: '0px 0px 240px' });

    observer.observe(list);
    return () => {
      disposed = true;
      observer.disconnect();
      stopCountUp?.();
    };
  }, []);

  return (
    <dl ref={resultsRef} className="mt-5 divide-y divide-hairline">
      {results.map(([label, value], index) => {
        const formatted = formatResult(value, index);

        return (
          <div key={label} className="flex justify-between gap-3 py-2">
            <dt className="min-w-0 text-sm">{label}</dt>
            <dd className={`shrink-0 text-right font-mono text-sm ${index === 0 ? 'text-brass-deep' : ''}`}>
              <span className="sr-only">{formatted}</span>
              <span aria-hidden="true" data-demo-number className="inline-block" style={{ minWidth: `${formatted.length}ch` }}>
                {formatted}
              </span>
            </dd>
          </div>
        );
      })}
    </dl>
  );
}

function PreviewPanel({ title, children }) {
  return (
    <figure className="min-w-0 border border-hairline bg-paper-raised p-5 sm:p-6">
      <h3 className="font-serif text-2xl">{title}</h3>
      {children}
      <figcaption className="mt-5 border-t border-hairline pt-3 font-mono text-xs text-ink-muted">
        Illustrative demo data
      </figcaption>
    </figure>
  );
}

export default function ProductPreview() {
  return (
    <section aria-labelledby="landing-preview" className="border-b border-hairline">
      <div data-landing-reveal className="mx-auto max-w-[1200px] px-5 py-16 sm:px-8 lg:py-24">
        <h2 id="landing-preview" className="font-serif text-4xl leading-[1.05] tracking-tight sm:text-5xl">
          Product preview
        </h2>
        <div className="mt-9 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          <PreviewPanel title="ITC Check">
            <ItcResults />
          </PreviewPanel>
          <PreviewPanel title="Statute answer">
            <div className="mt-5"><SourceBadge /></div>
            <blockquote className="mt-4 text-[17px] leading-[1.65] text-ink-muted">
              This example points to the provision a CA can review before drafting a response.
            </blockquote>
            <p className="mt-3 font-mono text-xs">CGST Act, 2017, Section 61</p>
          </PreviewPanel>
          <PreviewPanel title="Upcoming deadlines">
            <ul className="mt-4 divide-y divide-hairline">
              {deadlines.map(([label, remaining]) => (
                <li key={label} className="flex justify-between gap-3 py-2 text-sm">
                  <span>{label}</span>
                  <span className="shrink-0 text-right font-mono text-xs">
                    {remaining}
                    <span className="block text-ink-muted">unverified</span>
                  </span>
                </li>
              ))}
            </ul>
          </PreviewPanel>
        </div>
      </div>
    </section>
  );
}
