import { Link } from 'react-router-dom';
import HeroVisual from './HeroVisual';

export function LandingActions({ contactEmail }) {
  return (
    <div className="flex flex-wrap items-center gap-3">
      <Link
        to="/login"
        data-landing-action
        className="border border-brass bg-brass px-5 py-3 text-sm font-semibold text-ink hover:underline focus-visible:outline-paper"
      >
        Sign in to the desk
      </Link>
      <a
        href={`mailto:${contactEmail}`}
        data-landing-action
        className="border border-paper px-5 py-3 text-sm font-semibold text-paper hover:underline"
      >
        Request a pilot
      </a>
    </div>
  );
}

export default function Hero({ contactEmail }) {
  return (
    <section aria-labelledby="landing-title" className="border-b border-hairline">
      <div className="mx-auto grid max-w-[1200px] items-center gap-10 px-5 py-16 sm:px-8 lg:grid-cols-12 lg:gap-12 lg:py-24">
        <div className="min-w-0 lg:col-span-7">
          <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-brass-deep">
            For chartered accountants in India
          </p>
          <h1 id="landing-title" className="mt-5 max-w-[16ch] font-serif text-[clamp(40px,6vw,72px)] leading-[1.05] tracking-tight">
            The exceptions, prepared before you sit down.
          </h1>
          <p className="mt-6 max-w-[54ch] text-[17px] leading-[1.65] text-ink-muted sm:text-lg">
            TaxSaathi is a virtual junior CA for Indian CA firms. It reads invoices, matches the
            ledger, answers from the statute with citations, and drafts the client reply. A CA
            reviews every output.
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-x-5 gap-y-4">
            <LandingActions contactEmail={contactEmail} />
            <a href="#how" className="text-sm font-semibold underline underline-offset-4">
              See how it works
            </a>
          </div>
          <p className="mt-5 font-mono text-xs leading-relaxed text-ink-muted">
            A CA reviews every output. Drafts, never filings.
          </p>
        </div>
        <div className="min-w-0 lg:col-span-5">
          <HeroVisual />
        </div>
      </div>
    </section>
  );
}
