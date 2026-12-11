import { describe, expect, it } from 'vitest';
import { GENESIS_HEADER, verifyHeader } from '@/lib/btc-crypto';
import { explainVerification, reconstructRepresentation } from '@/lib/ubt-builder/bridge';

describe('UBT immutable representation bridge', () => {
  it('retains exact consensus data and full lineage in both languages', async () => {
    const result = await verifyHeader(GENESIS_HEADER);
    const before = JSON.stringify(result);
    for (const language of ['en', 'es', 'fr'] as const) {
      const report = explainVerification(result, language);
      expect(report.source.header).toBe(GENESIS_HEADER);
      expect(report.source.hashDisplay).toBe('000000000019d6689c085ae165831e934ff763ae46a2a6c172b3f1b60a8ce26f');
      expect(report.explanations.find(item => item.field === 'nonce')?.value).toBe('2083236893');
      expect(report.explanations.find(item => item.field === 'hash')?.value).toBe(result.hashDisplay);
      expect(report.source.verificationId).toBe(result.id);
      expect(JSON.stringify(result)).toBe(before);
    }
    expect(explainVerification(result, 'es').explanations.find(item => item.field === 'hash')?.text).toContain('encabezado');
    expect(explainVerification(result, 'fr').explanations.find(item => item.field === 'hash')?.text).toContain('en-tête');
  });
  it('builds both representations without losing leading zeroes or submitted source', () => {
    const forward = reconstructRepresentation('00FF1d', 'hex-to-binary');
    expect(forward.source).toBe('00FF1d');
    expect(forward.output).toBe('00000000 11111111 00011101');
    expect(forward.roundTripMatches).toBe(true);
    const reverse = reconstructRepresentation(forward.output, 'binary-to-hex');
    expect(reverse.output).toBe('00ff1d');
    expect(reverse.roundTripMatches).toBe(true);
  });
  it('rejects malformed representations rather than silently repairing them', () => {
    expect(() => reconstructRepresentation('abc', 'hex-to-binary')).toThrow();
    expect(() => reconstructRepresentation('00000002', 'binary-to-hex')).toThrow();
    expect(() => reconstructRepresentation('', 'hex-to-binary')).toThrow();
  });
});