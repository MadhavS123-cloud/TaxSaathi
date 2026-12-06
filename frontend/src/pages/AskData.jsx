import React, { useState } from 'react';
import { Search } from 'lucide-react';
import DeskPageHeader from '../components/layout/DeskPageHeader';
import PrimaryButton from '../components/ui/PrimaryButton';
import { api } from '../lib/api';

const QUESTION_LIMIT = 500;
const EXAMPLES = [
  'List clients added last month',
  'Show pending cases',
  'List failed document uploads',
  'Show pending review items',
];

export default function AskData() {
  const [question, setQuestion] = useState('');
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setResult(null);
    setError('');
    setLoading(true);
    try {
      setResult(await api.askData.ask(question.trim()));
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto max-w-[1400px]">
      <DeskPageHeader title="Ask your data" subtitle="Find clients, cases, documents and review items in your records." />
      <form onSubmit={submit} className="space-y-4 rounded-2xl border border-hairline bg-paper-raised p-5">
        <label htmlFor="data-question" className="block font-serif text-lg text-ink">What would you like to find?</label>
        <div className="flex flex-wrap gap-3">
          <input id="data-question" value={question} onChange={(event) => setQuestion(event.target.value)}
            disabled={loading} maxLength={QUESTION_LIMIT} required
            className="min-w-0 flex-1 rounded-xl border border-hairline bg-paper px-4 py-2 text-sm text-ink" />
          <PrimaryButton type="submit" disabled={loading || !question.trim()}>
            <Search size={14} className="mr-1.5 inline" aria-hidden="true" />
            {loading ? 'Searching…' : 'Ask'}
          </PrimaryButton>
        </div>
        <div className="flex flex-wrap gap-2">
          {EXAMPLES.map((example) => (
            <button key={example} type="button" disabled={loading} onClick={() => setQuestion(example)}
              className="rounded-full border border-hairline px-3 py-1 text-xs text-brass-deep disabled:opacity-50">
              {example}
            </button>
          ))}
        </div>
      </form>
      {error && <p role="alert" className="mt-4 text-sm text-rust">{error}</p>}
      {result && (
        <section className="mt-5 space-y-3 rounded-2xl border border-hairline bg-paper-raised p-5" aria-label="Query results" aria-live="polite">
          <p className="font-mono text-xs text-brass-deep">{result.review_label}</p>
          <p className="text-sm text-ink">Interpreted as: {result.interpreted_as}</p>
          {result.columns.length > 0 && (
            <>
              <p className="font-mono text-xs text-ink-muted">{result.count} of {result.total_matches} matching rows</p>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm text-ink">
                  <thead className="border-b border-hairline text-xs text-ink-muted">
                    <tr>{result.columns.map((column) => <th key={column} scope="col" className="p-2 capitalize">{column.replaceAll('_', ' ')}</th>)}</tr>
                  </thead>
                  <tbody>
                    {result.rows.map((row, index) => (
                      <tr key={index} className="border-b border-hairline last:border-0">
                        {result.columns.map((column) => <td key={column} className="p-2">{row[column] ?? '—'}</td>)}
                      </tr>
                    ))}
                    {result.count === 0 && <tr><td colSpan={result.columns.length} className="p-2 text-ink-muted">No matching records</td></tr>}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </section>
      )}
    </div>
  );
}
