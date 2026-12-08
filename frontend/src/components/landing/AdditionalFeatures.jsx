import { Reveal } from './motion';

const walkthroughs = {
  itc: {
    title: 'ITC Check',
    description:
      'Compare a purchase register with a GSTR-2B export. The result shows entries missing from either side, amount mismatches, and the input tax credit at risk so a CA can review the discrepancies.',
  },
  ask: {
    title: 'Ask your data',
    description:
      'Ask questions about your firm’s clients, cases, and documents. For example, ask which cases have documents on file. The tool is read-only and limited to your firm.',
  },
  notice: {
    title: 'Notice reply drafter',
    description:
      'For ASMT-10, ASMT-13, and DRC-01 notices, see the key facts, deadline countdown, and documents checklist. The tool prepares a draft with blanks for the client’s facts and flags the provision for a CA to verify.',
  },
  deadlines: {
    title: 'Compliance deadlines',
    description:
      'See upcoming due dates across the firm. Each entry is marked verified or unverified, so you can see which dates still need checking as you plan the work.',
  },
  practice: {
    title: 'Practice view',
    description:
      'See the practice’s monthly estimate of hours and rupees saved. The assumptions are shown alongside the estimates so you can judge how well they reflect your firm’s work.',
  },
};

export default function FeatureWalkthrough({ feature }) {
  const { title, description } = walkthroughs[feature];
  const headingId = `${feature}-walkthrough-title`;

  return (
    <section
      id={feature}
      aria-labelledby={headingId}
      className="mx-auto max-w-6xl scroll-mt-24 px-6 py-16 md:py-24"
    >
      <Reveal>
        <div className="border-t border-[#C9A96E]/25 pt-8 md:grid md:grid-cols-2 md:gap-12">
          <h2 id={headingId} className="font-serif text-4xl font-light md:text-5xl">
            {title}
          </h2>
          <p className="mt-5 max-w-prose text-base leading-relaxed text-[#B7AFA3] md:mt-0">
            {description}
          </p>
        </div>
      </Reveal>
    </section>
  );
}
