import { Link } from 'react-router-dom';
import BrandLogo from '../ui/BrandLogo';
import { sectionLinks } from './Nav';

export default function Footer() {
  return (
    <footer className="border-t border-hairline">
      <div className="mx-auto max-w-[1200px] px-5 py-10 sm:px-8">
        <div className="flex flex-wrap items-center justify-between gap-6">
          <Link to="/" aria-label="TaxSaathi home">
            <BrandLogo tone="cream" />
          </Link>
          <nav aria-label="Footer" className="flex flex-wrap gap-x-5 gap-y-3 text-sm">
            <Link to="/login" className="hover:underline">Sign in</Link>
            {sectionLinks.filter(([href]) => href !== '#trust').map(([href, label]) => (
              <a key={href} href={href} className="hover:underline">{label}</a>
            ))}
          </nav>
        </div>
        <div className="mt-6 flex flex-wrap justify-between gap-3 border-t border-hairline pt-5 text-sm text-ink-muted">
          <p>TaxSaathi is a drafting aid for qualified professionals. It does not give legal advice or file anything.</p>
          <p className="font-mono text-xs">© 2026 TaxSaathi</p>
        </div>
      </div>
    </footer>
  );
}
