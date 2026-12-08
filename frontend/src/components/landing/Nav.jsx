import { useRef } from 'react';
import { Menu } from 'lucide-react';
import { Link } from 'react-router-dom';
import BrandLogo from '../ui/BrandLogo';

export const sectionLinks = [
  ['#how', 'How it works'],
  ['#features', 'Features'],
  ['#trust', 'Trust'],
  ['#faq', 'FAQ'],
];

export default function Nav() {
  const menuRef = useRef(null);

  function handleMenuKeyDown(event) {
    if (event.key !== 'Escape' || !menuRef.current.open) return;

    menuRef.current.open = false;
    menuRef.current.querySelector('summary').focus();
  }

  function followSection(event) {
    const section = document.getElementById(event.currentTarget.hash.slice(1));
    menuRef.current.open = false;
    section?.focus({ preventScroll: true });
  }

  return (
    <header className="sticky top-0 z-40 border-b border-hairline bg-paper">
      <div className="relative mx-auto flex min-h-16 max-w-[1200px] items-center justify-between gap-4 px-5 sm:px-8">
        <Link to="/" aria-label="TaxSaathi home" className="shrink-0">
          <BrandLogo tone="cream" />
        </Link>
        <nav aria-label="Primary" className="hidden items-center gap-6 text-sm md:flex">
          {sectionLinks.map(([href, label]) => (
            <a key={href} href={href} className="hover:underline">{label}</a>
          ))}
        </nav>
        <div className="flex items-center gap-3">
          <Link to="/login" className="whitespace-nowrap border border-paper px-3 py-2 text-sm font-semibold hover:underline">
            Sign in
          </Link>
          <details ref={menuRef} onKeyDown={handleMenuKeyDown} className="md:hidden">
            <summary className="flex cursor-pointer list-none items-center gap-1 px-1 py-2 text-sm [&::-webkit-details-marker]:hidden">
              <Menu aria-hidden="true" size={18} />
              Menu
            </summary>
            <nav aria-label="Mobile primary" className="absolute inset-x-0 top-full grid border-b border-hairline bg-paper px-5 py-3">
              {sectionLinks.map(([href, label]) => (
                <a key={href} href={href} onClick={followSection} className="px-2 py-3 text-sm hover:underline">
                  {label}
                </a>
              ))}
            </nav>
          </details>
        </div>
      </div>
    </header>
  );
}
