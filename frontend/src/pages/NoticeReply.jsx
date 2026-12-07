import { useState } from 'react';
import { AlertTriangle, Copy, FileText } from 'lucide-react';
import DeskPageHeader from '../components/layout/DeskPageHeader';
import { api } from '../lib/api';

const BANNER = 'Draft only - CA must review before sending';
const DOCUMENTS_HEADING = 'Documents the CA may need to collect';
const NOTICE_FIELDS = [
  ['notice_type', 'Notice type'],
  ['notice_reference', 'Notice reference'],
  ['notice_date', 'Notice date'],
  ['section_cited', 'Section cited in notice'],
  ['assessment_period', 'Assessment period'],
  ['issue_summary', 'Issue summary'],
  ['amount_demanded', 'Amount demanded'],
  ['reply_deadline', 'Reply deadline'],
];

export default function NoticeReply() {
  const [file, setFile] = useState(null);
  const [result, setResult] = useState(null);
  const [draft, setDraft] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [copyStatus, setCopyStatus] = useState('');

  const unverified = new Set(result?.unverified_sections ?? []);
  const unverifiedMentions = [...new Set(
    Array.from(draft.matchAll(/\b(?:Section|Sec\.)\s+(\d+[a-z]{0,4})\b/gi))
      .filter((match) => unverified.has(match[1].toUpperCase()))
      .map((match) => match[0]),
  )];

  async function generate(event) {
    event.preventDefault();
    if (!file || busy) return;
    setBusy(true);
    setResult(null);
    setDraft('');
    setError('');
    setCopyStatus('');
    try {
      const response = await api.notice.draft(file);
      setResult(response);
      if (response.draft) {
        const { letter_body: letter, documents_to_collect: documents } = response.draft;
        setDraft([letter, '', DOCUMENTS_HEADING, ...documents.map((item) => `- ${item}`)].join('\n'));
      }
    } catch (error) {
      setError(error.message || 'Could not generate the draft. Please try again.');
    } finally {
      setBusy(false);
    }
  }

  async function copyDraft() {
    try {
      await navigator.clipboard.writeText(`${BANNER}\n\n${draft}`);
      setCopyStatus('Draft copied.');
    } catch {
      setCopyStatus('Clipboard unavailable. Select and copy the draft text.');
    }
  }

  return (
    <div className="mx-auto max-w-6xl pb-12">
      <DeskPageHeader
        eyebrow="Your practice / Tax notices"
        title="Notice reply drafter"
        subtitle="Upload one PDF, PNG or JPG notice up to 10 MB."
      />

      <form onSubmit={generate} className="mb-6 flex flex-wrap items-end gap-3 border border-hairline bg-paper-raised p-4">
        <label className="flex min-w-0 flex-col gap-1 text-sm text-ink">
          Notice file
          <input
            type="file"
            accept=".pdf,.png,.jpg,.jpeg"
            required
            disabled={busy}
            onChange={(event) => {
              setFile(event.target.files[0] ?? null);
              setResult(null);
              setDraft('');
              setError('');
              setCopyStatus('');
            }}
            className="max-w-full rounded border border-hairline bg-paper p-2 text-sm"
          />
        </label>
        <button
          type="submit"
          disabled={!file || busy}
          className="inline-flex items-center gap-2 rounded-full bg-[#1C1915] px-4 py-2 text-sm text-[#F4F1EA] disabled:opacity-50"
        >
          <FileText size={16} aria-hidden="true" />
          {busy ? 'Generating draft…' : 'Generate draft'}
        </button>
      </form>

      {error && <p role="alert" className="mb-4 border border-red-300 bg-red-50 p-3 text-red-900">{error}</p>}
      {result && (
        <div className="space-y-4">
          {result.warnings.map((warning) => (
            <p key={warning} className="border border-amber-300 bg-amber-50 p-3 text-amber-950">{warning}</p>
          ))}
          {result.message && <p role="status" className="border border-hairline bg-paper-raised p-3">{result.message}</p>}

          <div className="grid gap-4 md:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
            <section className="border border-hairline bg-paper-raised p-4">
              <h2 className="mb-3 text-lg font-semibold text-ink">Extracted fields</h2>
              <dl className="space-y-2">
                {NOTICE_FIELDS.map(([key, label]) => (
                  <div key={key} className={key === 'reply_deadline' ? 'border border-amber-300 bg-amber-50 p-2 text-amber-950' : 'border-b border-hairline pb-2'}>
                    <dt className="text-sm font-medium">{label}</dt>
                    <dd className="break-words text-sm">{result.fields[key] ?? 'Not found'}</dd>
                    {key === 'reply_deadline' && result.days_left != null && (
                      <dd className="text-sm font-semibold">
                        {result.days_left < 0 ? 'Deadline has passed' :
                          result.days_left === 0 ? 'Due today' : `${result.days_left} days left`}
                      </dd>
                    )}
                  </div>
                ))}
              </dl>
            </section>

            {!result.draft && result.documents_to_collect?.length > 0 && (
              <section className="min-w-0 border border-hairline bg-paper-raised p-4">
                <h2 className="mb-3 text-lg font-semibold text-ink">{DOCUMENTS_HEADING}</h2>
                <ul className="list-disc space-y-1 pl-5 text-sm text-ink">
                  {result.documents_to_collect.map((document) => <li key={document}>{document}</li>)}
                </ul>
              </section>
            )}

            {result.draft && (
              <section className="min-w-0 border border-hairline bg-paper-raised p-4">
                <label htmlFor="notice-reply-draft" className="mb-3 block text-lg font-semibold text-ink">Draft reply</label>
                <textarea
                  id="notice-reply-draft"
                  rows={16}
                  value={draft}
                  onChange={(event) => {
                    setDraft(event.target.value);
                    setCopyStatus('');
                  }}
                  className="w-full resize-y border border-hairline bg-paper p-3 text-sm leading-relaxed text-ink focus:border-brass focus:outline-none"
                />
                <div className="mt-3 flex flex-wrap items-center gap-3">
                  <button
                    type="button"
                    onClick={copyDraft}
                    className="inline-flex items-center gap-2 rounded-full border border-hairline px-4 py-2 text-sm text-ink"
                  >
                    <Copy size={16} aria-hidden="true" />
                    Copy draft
                  </button>
                  <span role="status" className="text-sm text-ink-muted">{copyStatus}</span>
                </div>
              </section>
            )}
          </div>

          {result.draft && (
            <section className="border border-hairline bg-paper-raised p-4">
              <h2 className="text-lg font-semibold text-ink">Citations</h2>
              {result.draft.cited_sections.length > 0 ? (
                <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
                  {result.draft.cited_sections.map((citation) => <li key={citation}>{citation}</li>)}
                </ul>
              ) : <p className="mt-2 text-sm text-ink-muted">No verified citations in the draft.</p>}
              {unverified.size > 0 && (
                <div role="alert" className="mt-3 rounded border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950">
                  <p className="font-semibold">Unverified section references</p>
                  <ul className="mt-2 flex flex-wrap gap-2">
                    {(unverifiedMentions.length ? unverifiedMentions : [...unverified].map((section) => `Section ${section}`))
                      .map((mention) => <li key={mention}><mark className="rounded bg-amber-200 px-2 py-1">{mention}</mark></li>)}
                  </ul>
                </div>
              )}
            </section>
          )}
        </div>
      )}

      <p className="mt-4 flex items-center gap-2 border border-amber-300 bg-amber-50 p-3 text-sm font-semibold text-amber-950">
        <AlertTriangle size={16} aria-hidden="true" />
        {result?.banner ?? BANNER}
      </p>
    </div>
  );
}
