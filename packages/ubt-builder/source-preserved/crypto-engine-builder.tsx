import { createFileRoute, Link } from '@tanstack/react-router';
import { useState } from 'react';
import { ArrowRightLeft, Download, Play } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { verifyHeader, GENESIS_HEADER, type VerificationResult } from '@/lib/btc-crypto';
import { type Lang } from '@/lib/btc-interpret';
import { explainVerification, reconstructRepresentation, BUILDER_ID } from '@/lib/ubt-builder/bridge';

export const Route = createFileRoute('/crypto-engine-builder')({
  component: BuilderWorkspace,
  head: () => ({ meta: [
    { title: 'Universal Translator & Builder — Ketchum Quantum Physics Labs' },
    { name: 'description', content: 'Read-only bilingual Bitcoin explanations and reversible binary/hex reconstruction with source lineage.' },
    { property: 'og:title', content: 'Ketchum Universal Translator & Builder' },
    { property: 'og:description', content: 'Independent Bitcoin hashing, bilingual interpretation, and byte-preserving representation reconstruction.' },
    { property: 'og:type', content: 'website' }, { name: 'twitter:card', content: 'summary' },
  ] }),
});

function BuilderWorkspace() {
  const [header, setHeader] = useState(GENESIS_HEADER);
  const [result, setResult] = useState<VerificationResult | null>(null);
  const [language, setLanguage] = useState<Lang>('es');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [input, setInput] = useState('00ff1d');
  const [direction, setDirection] = useState<'hex-to-binary' | 'binary-to-hex'>('hex-to-binary');
  const [representation, setRepresentation] = useState<ReturnType<typeof reconstructRepresentation> | null>(null);
  const report = result ? explainVerification(result, language) : null;
  const english = result ? explainVerification(result, 'en') : null;
  const field = 'w-full rounded-md border border-input bg-background p-3 font-mono text-xs text-foreground';

  async function compute() {
    setBusy(true); setError(''); setResult(null);
    try { setResult(await verifyHeader(header)); }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Verification failed.'); }
    finally { setBusy(false); }
  }
  function exportReport() {
    if (!report) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify({ ...report, submittedHeader: header, representation }, null, 2)], { type: 'application/json' }));
    const link = document.createElement('a'); link.href = url; link.download = 'ubt-verification-lineage.json'; link.click(); URL.revokeObjectURL(url);
  }
  return <main className="mx-auto max-w-5xl space-y-8 p-4 text-foreground sm:p-8">
    <header className="space-y-3 border-b border-border pb-6">
      <p className="font-mono text-xs text-muted-foreground">{BUILDER_ID} · CLONED WORKSPACE</p>
      <h1 className="text-3xl font-semibold">Universal Translator & Builder</h1>
      <p className="text-sm text-muted-foreground">Bitcoin representation adapter · English ↔ Español / Français</p>
      <Button asChild variant="outline"><Link to="/crypto-engine">Original crypto engine</Link></Button>
    </header>
    <section className="space-y-3">
      <h2 className="text-xl font-semibold">Block header → verified values → bilingual meaning</h2>
      <label htmlFor="ubt-header" className="text-sm">Source header · 80 bytes</label>
      <textarea id="ubt-header" className={field} rows={4} value={header} disabled={busy} onChange={event => { setHeader(event.target.value); setResult(null); }} />
      <div className="flex flex-wrap items-center gap-3">
        <Button onClick={compute} disabled={busy}><Play />{busy ? 'Computing…' : 'Compute & explain'}</Button>
        <label className="text-sm">Paired language <select aria-label="Paired language" className="ml-2 rounded-md border border-input bg-background p-2" value={language} onChange={event => setLanguage(event.target.value as Lang)}><option value="es">Español</option><option value="fr">Français</option><option value="en">English</option></select></label>
        <Button variant="outline" disabled={!report} onClick={exportReport}><Download />Export lineage</Button>
      </div>
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
      {report && english && <>
        <p role="status" className="text-sm">{report.source.meetsEncodedTarget ? 'Hash meets the encoded target.' : 'Hash exceeds the encoded target.'} Full Bitcoin network consensus is not checked.</p>
        <div className="space-y-3">{report.explanations.map((item, index) => <article key={item.field} className="rounded-md border border-border p-4">
          <h3 className="font-mono text-xs text-muted-foreground">{item.field}</h3>
          <p data-field={item.field} className="my-2 break-all font-mono text-xs">{item.value}</p>
          <div className="grid gap-3 sm:grid-cols-2"><p lang="en" className="text-sm">{english.explanations[index]?.text}</p><p lang={language} className="text-sm">{item.text}</p></div>
        </article>)}</div>
        <details className="border-b border-border py-3"><summary>Complete source and verification lineage</summary><pre className="mt-3 whitespace-pre-wrap break-all text-xs">{JSON.stringify(report.source, null, 2)}</pre></details>
      </>}
    </section>
    <section className="space-y-3 border-t border-border pt-6">
      <h2 className="text-xl font-semibold">Bidirectional representation builder</h2>
      <p className="text-sm text-muted-foreground">Hex ↔ binary: byte-equivalent reconstruction. A hash cannot be translated back into its original message.</p>
      <select aria-label="Representation direction" className="rounded-md border border-input bg-background p-2 text-sm" value={direction} onChange={event => { setDirection(event.target.value as typeof direction); setRepresentation(null); }}><option value="hex-to-binary">Hex → binary</option><option value="binary-to-hex">Binary → hex</option></select>
      <textarea aria-label="Representation source" className={field} rows={3} value={input} onChange={event => { setInput(event.target.value); setRepresentation(null); }} />
      <Button variant="secondary" onClick={() => { setError(''); try { setRepresentation(reconstructRepresentation(input, direction)); } catch (cause) { setRepresentation(null); setError(cause instanceof Error ? cause.message : 'Malformed representation.'); } }}><ArrowRightLeft />Build representation</Button>
      {representation && <div className="space-y-2"><pre className="whitespace-pre-wrap break-all font-mono text-xs">{representation.output}</pre><p className="text-sm">Round-trip byte equivalence: {representation.roundTripMatches ? 'verified' : 'failed'}</p><details><summary>Representation lineage</summary><pre className="whitespace-pre-wrap break-all text-xs">{JSON.stringify(representation, null, 2)}</pre></details></div>}
    </section>
    <footer className="border-t border-border pt-4 text-sm text-muted-foreground">Adapter status: Bitcoin explanations and hex/binary reconstruction operational. Universal mathematics, code, signals, and technology construction: not implemented. URSIE persistence: not connected.</footer>
  </main>;
}