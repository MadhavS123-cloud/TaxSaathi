import React, { useState } from 'react';
import { Download, UploadCloud } from 'lucide-react';
import DeskPageHeader from '../components/layout/DeskPageHeader';
import PrimaryButton from '../components/ui/PrimaryButton';
import { api } from '../lib/api';

const GROUPS = [
  ['matched', 'Matched'],
  ['books_only', 'In books but missing in 2B', 'Credit at risk'],
  ['gstr2b_only', 'In 2B but missing in books', 'Possible unclaimed credit'],
  ['amount_mismatch', 'Amount mismatch', 'Total absolute tax difference'],
];
const fields = ['gstin', 'invoice_number', 'invoice_date', 'taxable_value', 'igst', 'cgst', 'sgst', 'total_tax', 'duplicate_in_file'];
const rupees = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' });

function csvCell(value, protectFormula = false) {
  const text = String(value ?? '');
  const safe = protectFormula && /^[\s]*[=+@-]/.test(text) ? `'${text}` : text;
  return `"${safe.replaceAll('"', '""')}"`;
}

function downloadMismatches(report) {
  const headers = ['review_label', 'group', ...['books', 'gstr2b'].flatMap((source) => fields.map((field) => `${source}_${field}`)), 'tax_difference_books_minus_2b'];
  const lines = [headers.map((value) => csvCell(value)).join(',')];
  for (const [key, title] of GROUPS.slice(1)) {
    for (const row of report.groups[key]) {
      const sources = ['books', 'gstr2b'].flatMap((source) =>
        fields.map((field) => csvCell(row[source]?.[field], field === 'gstin' || field === 'invoice_number')));
      lines.push([csvCell(report.review_label), csvCell(title), ...sources, csvCell(row.tax_difference)].join(','));
    }
  }
  const url = URL.createObjectURL(new Blob([lines.join('\r\n')], { type: 'text/csv;charset=utf-8' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'itc-mismatches.csv';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 0);
}

function TaxDetails({ invoice }) {
  if (!invoice) return '—';
  return (
    <>
      <div>{rupees.format(invoice.total_tax)} total tax</div>
      <div className="text-xs text-ink-muted">{invoice.invoice_date} · Taxable {rupees.format(invoice.taxable_value)}</div>
      <div className="text-xs text-ink-muted">IGST {rupees.format(invoice.igst)} · CGST {rupees.format(invoice.cgst)} · SGST {rupees.format(invoice.sgst)}</div>
      {invoice.duplicate_in_file && <div className="text-xs text-brass-deep">Duplicate in file</div>}
    </>
  );
}

export default function ItcCheck() {
  const [files, setFiles] = useState({});
  const [report, setReport] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setError('');
    setReport(null);
    setLoading(true);
    try {
      setReport(await api.itc.match(files.books, files.gstr2b));
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto max-w-[1400px] space-y-6">
      <DeskPageHeader title="ITC Check" subtitle="Compare a purchase register against a GSTR-2B export." />
      <form className="space-y-4" onSubmit={submit}>
        <div className="grid gap-4 sm:grid-cols-2">
          {[['books', 'Purchase register'], ['gstr2b', 'GSTR-2B export']].map(([key, title]) => (
            <label key={key} className="flex flex-col gap-2 rounded-2xl border border-hairline bg-paper-raised p-5">
              <span className="flex items-center gap-2 font-serif text-lg text-ink"><UploadCloud size={17} aria-hidden="true" />{title}</span>
              <span className="text-xs text-ink-muted">CSV or .xlsx</span>
              <input type="file" accept=".csv,.xlsx" required disabled={loading} className="w-full text-sm text-ink"
                onChange={(event) => {
                  setFiles({ ...files, [key]: event.target.files[0] });
                  setReport(null);
                  setError('');
                }}
              />
            </label>
          ))}
        </div>
        <p className="text-sm text-ink-muted">
          Required columns are supplier GSTIN, invoice number, invoice date, taxable value, IGST, CGST, and SGST.
          Upload a CSV or table-style .xlsx file. Raw GST-portal GSTR-2B workbooks are unsupported.
        </p>
        <PrimaryButton type="submit" disabled={loading || !files.books || !files.gstr2b}>
          {loading ? 'Checking…' : 'Find mismatches'}
        </PrimaryButton>
      </form>
      {error && <p role="alert" className="text-sm text-rust">{error}</p>}
      {report && (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="font-mono text-sm text-brass-deep">{report.review_label}</p>
            <button type="button" onClick={() => downloadMismatches(report)} className="inline-flex items-center gap-2 rounded-full border border-hairline px-4 py-2 text-sm text-ink">
              <Download size={15} aria-hidden="true" /> Download mismatches as CSV
            </button>
          </div>
          <dl className="grid grid-cols-2 gap-4 rounded-2xl border border-hairline bg-paper-raised p-5 xl:grid-cols-5">
            <div><dt className="text-sm text-brass-deep">ITC at risk</dt><dd className="font-mono text-xl text-ink">{rupees.format(report.totals.itc_at_risk)}</dd></div>
            {GROUPS.map(([key, title]) => (
              <div key={key}><dt className="text-sm text-ink-muted">{title}</dt><dd className="font-mono text-xl text-ink">{report.counts[key]}</dd></div>
            ))}
          </dl>
          {GROUPS.map(([key, title, totalLabel]) => (
            <section key={key} className="rounded-2xl border border-hairline bg-paper-raised p-5">
              <h3 className="font-serif text-xl text-ink">{title}</h3>
              {totalLabel && <p className="mt-1 text-sm text-brass-deep">{totalLabel} · {rupees.format(report.totals[key])}</p>}
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-sm text-ink">
                  <thead className="border-b border-hairline text-xs text-ink-muted">
                    <tr>{['Supplier GSTIN', 'Invoice number', 'Books', 'GSTR-2B', 'Tax difference (books − 2B)'].map((heading) => <th key={heading} scope="col" className="px-2 py-2">{heading}</th>)}</tr>
                  </thead>
                  <tbody>
                    {report.groups[key].map((row) => {
                      const invoice = row.books || row.gstr2b;
                      return (
                        <tr key={`${invoice.gstin}:${invoice.invoice_number}`} className="border-b border-hairline last:border-0">
                          <td className="p-2 font-mono">{invoice.gstin}</td>
                          <td className="p-2 font-mono">{invoice.invoice_number}</td>
                          <td className="p-2"><TaxDetails invoice={row.books} /></td>
                          <td className="p-2"><TaxDetails invoice={row.gstr2b} /></td>
                          <td className="p-2 font-mono">{row.tax_difference === null ? '—' : rupees.format(row.tax_difference)}</td>
                        </tr>
                      );
                    })}
                    {!report.groups[key].length && <tr><td colSpan={5} className="p-2 text-ink-muted">No entries</td></tr>}
                  </tbody>
                </table>
              </div>
            </section>
          ))}
        </div>
      )}
    </div>
  );
}
