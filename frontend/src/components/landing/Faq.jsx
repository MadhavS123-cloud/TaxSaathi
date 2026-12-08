import { ChevronDown } from 'lucide-react';

const questions = [
  [
    "Does it replace a CA?",
    "No. It prepares drafts and flags exceptions. A CA reviews and decides."
  ],
  [
    "Is this legal advice?",
    "No. It is a drafting aid for qualified professionals."
  ],
  [
    "What does Strongly sourced mean?",
    "That the answer is well supported by the statute text it found. It is not a guarantee that the answer is right."
  ],
  [
    "Does it file anything?",
    "No. It never submits anything to a portal."
  ],
  [
    "Which notices can it draft for?",
    "ASMT-10, ASMT-13 and DRC-01 today. For other notices it says it cannot identify the provision instead of guessing."
  ],
  [
    "Where is the data hosted?",
    "Records are stored on a server in India. Documents are processed by a third-party AI model provider."
  ]
];

export default function Faq() {
  return (
    <section id="faq" tabIndex={-1} aria-labelledby="landing-faq" className="scroll-mt-20 border-b border-hairline focus:outline-none">
      <div data-landing-reveal className="mx-auto grid max-w-[1200px] gap-8 px-5 py-16 sm:px-8 md:grid-cols-12 lg:py-24">
        <h2 id="landing-faq" className="font-serif text-4xl leading-[1.05] tracking-tight sm:text-5xl md:col-span-4">FAQ</h2>
        <div className="min-w-0 divide-y divide-hairline border-y border-hairline md:col-span-8">
          {questions.map(([question, answer]) => (
            <details key={question} className="group">
              <summary className="flex cursor-pointer list-none items-center justify-between gap-4 px-1 py-4 text-lg font-semibold [&::-webkit-details-marker]:hidden">
                {question}
                <ChevronDown aria-hidden="true" size={18} className="shrink-0 group-open:rotate-180" />
              </summary>
              <p className="px-1 pb-5 text-[17px] leading-[1.65] text-ink-muted">{answer}</p>
            </details>
          ))}
        </div>
      </div>
    </section>
  );
}
