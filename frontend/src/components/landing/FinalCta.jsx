import { LandingActions } from './Hero';

export default function FinalCta({ contactEmail }) {
  return (
    <section aria-labelledby="landing-final" className="bg-ink text-paper">
      <div data-landing-reveal className="mx-auto max-w-[1200px] px-5 py-16 sm:px-8 lg:py-24">
        <h2 id="landing-final" className="max-w-[20ch] font-serif text-[clamp(40px,6vw,72px)] leading-[1.05] tracking-tight">
          Bring us the week before the deadline.
        </h2>
        <div className="mt-8">
          <LandingActions contactEmail={contactEmail} />
        </div>
      </div>
    </section>
  );
}
