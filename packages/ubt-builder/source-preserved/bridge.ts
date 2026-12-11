import { hexToBinary, binaryToHex, type VerificationResult } from '@/lib/btc-crypto';
import { interpret, type Lang } from '@/lib/btc-interpret';

export const BUILDER_ID = 'UBT-BUILDER-001';
export function explainVerification(result: VerificationResult, language: Lang) {
  return Object.freeze({
    builderId: BUILDER_ID,
    language,
    source: Object.freeze({ header: result.sourceHeaderHex, verificationId: result.id, hashInternal: result.hashInternal, hashDisplay: result.hashDisplay, computedAt: result.computedAt, meetsEncodedTarget: result.meetsTarget }),
    explanations: Object.freeze(interpret(result, language).map(item => Object.freeze(item))),
  });
}

export function reconstructRepresentation(input: string, direction: 'hex-to-binary' | 'binary-to-hex') {
  if (!input.trim()) throw new Error('Enter a non-empty representation.');
  const output = direction === 'hex-to-binary' ? hexToBinary(input) : binaryToHex(input);
  const restored = direction === 'hex-to-binary' ? binaryToHex(output) : hexToBinary(output);
  const normalized = direction === 'hex-to-binary' ? input.trim().toLowerCase() : input.replace(/\s+/g, '');
  const roundTripMatches = (direction === 'hex-to-binary' ? restored : restored.replace(/\s+/g, '')) === normalized;
  return Object.freeze({ builderId: BUILDER_ID, source: input, direction, output, restored, roundTripMatches, verification: 'Byte-equivalence only; not proof-of-work verification.' });
}