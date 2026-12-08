const principles = [
  [
    "The CA decides.",
    "Every output is a draft for a CA to review and approve."
  ],
  [
    "Every answer shows its source.",
    "The citation identifies the statute text supporting the answer."
  ],
  [
    "Weakly sourced answers are flagged.",
    "The sourcing badge shows when the supporting text is weak."
  ],
  [
    "Drafts, never filings.",
    "TaxSaathi never submits anything to a portal."
  ],
  [
    "Stored in India.",
    "Records are stored on a server in India. AI processing uses a third-party model provider."
  ]
];

export default function Trust() {
  return (
    <section id="trust" tabIndex={-1} aria-labelledby="landing-trust" className="scroll-mt-20 bg-ink text-paper focus:outline-none">
      <div data-landing-reveal className="mx-auto max-w-[1200px] px-5 py-16 sm:px-8 lg:py-24">
        <h2 id="landing-trust" className="font-serif text-4xl leading-[1.05] tracking-tight sm:text-5xl">Trust</h2>
        <ul className="mt-9 grid gap-7 sm:grid-cols-2 lg:grid-cols-3">
          {principles.map(([title, description]) => (
            <li key={title} className="border-t border-paper/25 pt-5">
              <h3 className="font-serif text-2xl">{title}</h3>
              <p className="mt-2 text-[17px] leading-[1.65]">{description}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
