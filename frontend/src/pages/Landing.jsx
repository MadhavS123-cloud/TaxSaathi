import { useEffect, useRef } from 'react';
import Nav from '../components/landing/Nav';
import Hero from '../components/landing/Hero';
import Problem from '../components/landing/Problem';
import HowItWorks from '../components/landing/HowItWorks';
import Features from '../components/landing/Features';
import ProductPreview from '../components/landing/ProductPreview';
import Trust from '../components/landing/Trust';
import Scope from '../components/landing/Scope';
import Faq from '../components/landing/Faq';
import FinalCta from '../components/landing/FinalCta';
import Footer from '../components/landing/Footer';

const CONTACT_EMAIL = '[YOUR EMAIL]';

export default function Landing() {
  const mainRef = useRef(null);

  useEffect(() => {
    const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
    if (motion.matches || !('IntersectionObserver' in window)) return;

    const sections = mainRef.current.querySelectorAll('[data-landing-reveal]');
    const observer = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        if (!motion.matches) entry.target.setAttribute('data-landing-entering', '');
        observer.unobserve(entry.target);
      }
    });

    sections.forEach((section) => observer.observe(section));
    return () => observer.disconnect();
  }, []);

  return (
    <div data-taxsaathi-landing className="min-h-screen bg-ink font-sans text-paper [&_:is(a,summary):focus-visible]:outline-2 [&_:is(a,summary):focus-visible]:outline-offset-4">
      <a
        href="#landing-main"
        className="sr-only z-[60] bg-paper px-4 py-2 text-ink focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
      >
        Skip to content
      </a>
      <Nav />
      <style>{`
        [data-taxsaathi-landing] .font-serif {
          font-family: Fraunces, "Source Serif 4", serif;
        }

        [data-taxsaathi-landing] :is(header, header .bg-paper, .bg-paper-raised) {
          background-color: color-mix(in srgb, var(--ink) 94%, var(--paper));
        }

        [data-taxsaathi-landing] :is(.border-hairline, .divide-hairline > :not(:last-child)) {
          border-color: color-mix(in srgb, var(--paper) 24%, var(--ink));
        }

        [data-taxsaathi-landing] .text-ink-muted {
          color: color-mix(in srgb, var(--paper) 78%, var(--ink));
        }

        [data-taxsaathi-landing] .text-brass-deep {
          color: color-mix(in srgb, var(--brass) 90%, var(--paper));
        }

        [data-taxsaathi-landing] .border-brass-deep {
          border-color: var(--brass);
        }

        [data-taxsaathi-landing] [data-ledger-exception] {
          background-color: color-mix(in srgb, var(--brass) 10%, var(--ink));
          color: var(--paper);
        }

        [data-taxsaathi-landing] :is(#trust, [aria-labelledby="landing-final"]) {
          border-block: 1px solid color-mix(in srgb, var(--paper) 24%, var(--ink));
          background-color: color-mix(in srgb, var(--ink) 94%, var(--paper));
        }

        @keyframes taxsaathi-landing-reveal {
          from { opacity: 0; transform: translateY(8px); }
          to { opacity: 1; transform: translateY(0); }
        }

        @media (prefers-reduced-motion: no-preference) {
          [data-landing-reveal][data-landing-entering] {
            animation: taxsaathi-landing-reveal 320ms ease-out;
          }

          [data-ledger-row] {
            animation: taxsaathi-landing-reveal 300ms ease-out both;
            animation-delay: calc(var(--ledger-row-index) * 25ms);
          }

          [data-taxsaathi-landing] [data-landing-action] {
            transition: transform 180ms ease-out;
          }

          [data-taxsaathi-landing] #faq summary svg {
            transition: rotate 180ms ease-out;
          }

          [data-taxsaathi-landing] #faq details[open] > p {
            animation: taxsaathi-landing-reveal 220ms ease-out;
          }
        }

        @media (hover: hover) and (prefers-reduced-motion: no-preference) {
          [data-taxsaathi-landing] [data-landing-action]:hover {
            transform: translateY(-2px);
          }

          [data-taxsaathi-landing] #features li {
            transition: border-color 180ms ease-out, transform 180ms ease-out;
          }

          [data-taxsaathi-landing] #features li:hover {
            border-color: var(--brass);
            transform: translateY(-2px);
          }
        }
      `}</style>
      <main
        id="landing-main"
        ref={mainRef}
        tabIndex={-1}
        className="scroll-mt-24 focus:outline-none"
        onAnimationEnd={(event) => {
          if (event.animationName === 'taxsaathi-landing-reveal') {
            event.target.removeAttribute('data-landing-entering');
          }
        }}
      >
        <Hero contactEmail={CONTACT_EMAIL} />
        <Problem />
        <HowItWorks />
        <Features />
        <ProductPreview />
        <Trust />
        <Scope />
        <Faq />
        <FinalCta contactEmail={CONTACT_EMAIL} />
      </main>
      <Footer />
    </div>
  );
}
