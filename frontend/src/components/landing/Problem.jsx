const problems = [
  [
    "Typing, not thinking.",
    "Hours go to reading invoices and keying fields that a machine can read."
  ],
  [
    "Matching by eye.",
    "Bank lines, invoices and GST returns checked against each other by hand."
  ],
  [
    "Chasing at the deadline.",
    "Clients, notices and due dates all arrive in the same week."
  ]
];

export default function Problem() {
  return (
    <section aria-labelledby="landing-problem" className="border-b border-hairline">
      <div data-landing-reveal className="mx-auto max-w-[1200px] px-5 py-16 sm:px-8 lg:py-24">
        <h2 id="landing-problem" className="sr-only">The work before review</h2>
        <ul className="grid gap-8 md:grid-cols-3">
          {problems.map(([title, description]) => (
            <li key={title} className="border-t border-hairline pt-5">
              <h3 className="font-serif text-2xl">{title}</h3>
              <p className="mt-2 text-[17px] leading-[1.65] text-ink-muted">{description}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
