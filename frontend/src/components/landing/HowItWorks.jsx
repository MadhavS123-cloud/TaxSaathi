const steps = [
  [
    "Read",
    "Upload invoices and statements. TaxSaathi extracts supplier, GSTIN, dates and every tax line. You correct anything beside the scan."
  ],
  [
    "Match",
    "Deterministic matching by reference, then amount and date, then tolerance and part payments. Only the exceptions reach you."
  ],
  [
    "Review",
    "Every output is a draft in a review queue. You approve it, and the audit trail records it."
  ]
];

export default function HowItWorks() {
  return (
    <section id="how" tabIndex={-1} aria-labelledby="landing-how" className="scroll-mt-20 border-b border-hairline focus:outline-none">
      <div data-landing-reveal className="mx-auto max-w-[1200px] px-5 py-16 sm:px-8 lg:py-24">
        <h2 id="landing-how" className="font-serif text-4xl leading-[1.05] tracking-tight sm:text-5xl">How it works</h2>
        <ol className="mt-9 grid gap-8 md:grid-cols-3">
          {steps.map(([title, description], index) => (
            <li key={title} className="border-t border-hairline pt-5">
              <span aria-hidden="true" className="font-mono text-xs text-brass-deep">
                {String(index + 1).padStart(2, '0')}
              </span>
              <h3 className="mt-3 font-serif text-3xl">{title}</h3>
              <p className="mt-3 text-[17px] leading-[1.65] text-ink-muted">{description}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
