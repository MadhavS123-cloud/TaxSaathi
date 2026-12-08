const scope = [
  [
    "Today",
    [
      "ITC Check reads CSV and table-style Excel exports.",
      "Notice drafting for ASMT-10, ASMT-13 and DRC-01 forms, with the provision flagged for a CA to verify."
    ]
  ],
  [
    "Next",
    [
      "GST-portal file import.",
      "Tally and Excel export.",
      "More notice forms.",
      "WhatsApp document intake."
    ]
  ]
];

export default function Scope() {
  return (
    <section aria-labelledby="landing-scope" className="border-b border-hairline">
      <div data-landing-reveal className="mx-auto max-w-[1200px] px-5 py-16 sm:px-8 lg:py-24">
        <h2 id="landing-scope" className="sr-only">Today and next</h2>
        <div className="grid gap-9 md:grid-cols-2">
          {scope.map(([title, items]) => (
            <div key={title} className="border-t border-hairline pt-5">
              <h3 className="font-serif text-4xl leading-[1.05] tracking-tight">{title}</h3>
              <ul className="mt-5 space-y-3 text-[17px] leading-[1.65] text-ink-muted">
                {items.map((item) => (
                  <li key={item} className="border-l border-hairline pl-4">{item}</li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
