import {
  BookOpen, CalendarDays, FileCheck, FileText, FolderKanban,
  MessageCircle, Scale, Search, Users,
} from 'lucide-react';

const features = [
  [FileText, 'Document extraction', 'Invoices and receipts become structured fields, reviewed beside the scan.'],
  [Scale, 'Ledger reconciliation', 'Invoices against bank entries. Exceptions first.'],
  [BookOpen, 'Advice from the statute', 'Answers cite the Income Tax Act 2025 and the CGST and IGST Acts, with a Strongly, Partly or Weakly sourced badge.'],
  [FileCheck, 'ITC Check', 'Purchase register against a GSTR-2B export. See the credit at risk in seconds.'],
  [FolderKanban, 'Notice reply drafter', "Key facts, a deadline countdown, a documents checklist and a neutral draft with blanks for the client's facts."],
  [CalendarDays, 'Compliance deadlines', 'A firm-wide list of upcoming due dates, each marked verified or unverified.'],
  [Search, 'Ask your data', 'Ask about your own clients, cases and documents. Read-only and limited to your firm.'],
  [MessageCircle, 'Client communication', 'Draft client messages for your review.'],
  [Users, 'Practice view', 'A monthly ROI card with its assumptions on show: hours and rupees saved.'],
];

export default function Features() {
  return (
    <section id="features" tabIndex={-1} aria-labelledby="landing-features" className="scroll-mt-20 border-b border-hairline focus:outline-none">
      <div data-landing-reveal className="mx-auto max-w-[1200px] px-5 py-16 sm:px-8 lg:py-24">
        <h2 id="landing-features" className="font-serif text-4xl leading-[1.05] tracking-tight sm:text-5xl">Features</h2>
        <ul className="mt-9 grid gap-3 sm:grid-cols-2 lg:grid-cols-12">
          {features.map(([Icon, title, description], index) => (
            <li
              key={title}
              className={`border border-hairline bg-paper-raised p-6 ${
                index === 2 ? 'lg:col-span-6' : index < 2 ? 'lg:col-span-3' : 'lg:col-span-4'
              }`}
            >
              <Icon aria-hidden="true" size={22} className="text-brass-deep" />
              <h3 className="mt-4 font-serif text-2xl leading-tight">{title}</h3>
              <p className="mt-2 text-[17px] leading-[1.65] text-ink-muted">{description}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
