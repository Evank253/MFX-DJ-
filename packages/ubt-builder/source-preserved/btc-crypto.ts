/**
 * Bitcoin cryptographic COMPUTATION layer.
 * Pure, deterministic. Never imports the interpretation layer.
 * Every hash is computed here via Web Crypto SHA-256; nothing is ever estimated.
 */

export type Hex = string;

export function isHex(s: string): boolean {
  return /^[0-9a-fA-F]*$/.test(s) && s.length % 2 === 0;
}

export function hexToBytes(hex: Hex): Uint8Array {
  const h = hex.trim();
  if (!isHex(h)) throw new Error("Malformed hex: odd length or non-hex characters");
  const out = new Uint8Array(h.length / 2);
  for (let i = 0; i < out.length; i++) out[i] = parseInt(h.slice(i * 2, i * 2 + 2), 16);
  return out;
}

export function bytesToHex(b: Uint8Array): Hex {
  return Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
}

export function reverseHex(hex: Hex): Hex {
  return bytesToHex(hexToBytes(hex).slice().reverse());
}

export function hexToBinary(hex: Hex): string {
  return Array.from(hexToBytes(hex), (x) => x.toString(2).padStart(8, "0")).join(" ");
}

export function binaryToHex(bin: string): Hex {
  const clean = bin.replace(/\s+/g, "");
  if (!/^[01]*$/.test(clean) || clean.length % 8 !== 0) throw new Error("Malformed binary: must be 0/1 in whole bytes");
  let out = "";
  for (let i = 0; i < clean.length; i += 8) out += parseInt(clean.slice(i, i + 8), 2).toString(16).padStart(2, "0");
  return out;
}

export async function sha256(bytes: Uint8Array): Promise<Uint8Array> {
  const buf = await crypto.subtle.digest("SHA-256", bytes as BufferSource);
  return new Uint8Array(buf);
}

export async function sha256d(bytes: Uint8Array): Promise<Uint8Array> {
  return sha256(await sha256(bytes));
}

function readLE32(b: Uint8Array, o: number): number {
  return (b[o] | (b[o + 1] << 8) | (b[o + 2] << 16) | (b[o + 3] << 24)) >>> 0;
}

export function compactToTarget(bits: number): bigint {
  const exp = bits >>> 24;
  const mant = BigInt(bits & 0x007fffff);
  if (bits & 0x00800000) throw new Error("Negative compact target (sign bit set) is invalid in consensus");
  return exp <= 3 ? mant >> BigInt(8 * (3 - exp)) : mant << BigInt(8 * (exp - 3));
}

const DIFF1 = compactToTarget(0x1d00ffff);

export function difficultyFromTarget(target: bigint): number {
  if (target === 0n) return Infinity;
  return Number((DIFF1 * 1_000_000n) / target) / 1_000_000;
}

export interface HeaderFields {
  version: number;
  prevBlockHash: Hex; // display (big-endian) order
  merkleRoot: Hex; // display order
  timestamp: number;
  bits: number;
  nonce: number;
}

export function parseHeader(hex: Hex): HeaderFields {
  const b = hexToBytes(hex);
  if (b.length !== 80) throw new Error(`Malformed header: expected 80 bytes, got ${b.length}`);
  return {
    version: readLE32(b, 0),
    prevBlockHash: bytesToHex(b.slice(4, 36).reverse()),
    merkleRoot: bytesToHex(b.slice(36, 68).reverse()),
    timestamp: readLE32(b, 68),
    bits: readLE32(b, 72),
    nonce: readLE32(b, 76),
  };
}

export interface VerificationResult {
  readonly id: string;
  readonly sourceHeaderHex: Hex;
  readonly fields: Readonly<HeaderFields>;
  readonly hashInternal: Hex; // raw sha256d output byte order
  readonly hashDisplay: Hex; // reversed, as shown by explorers
  readonly target: Hex; // 64-char display
  readonly difficulty: number;
  readonly meetsTarget: boolean;
  readonly computedAt: string;
}

/** Independently computes SHA-256d of an 80-byte header and checks it against its own nBits target. */
export async function verifyHeader(headerHex: Hex): Promise<VerificationResult> {
  const src = headerHex.trim().toLowerCase();
  const fields = parseHeader(src);
  const h = await sha256d(hexToBytes(src));
  const hashInternal = bytesToHex(h);
  const hashDisplay = reverseHex(hashInternal);
  const target = compactToTarget(fields.bits);
  const meets = BigInt("0x" + hashDisplay) <= target;
  return Object.freeze({
    id: hashDisplay.slice(0, 16),
    sourceHeaderHex: src,
    fields: Object.freeze(fields),
    hashInternal,
    hashDisplay,
    target: target.toString(16).padStart(64, "0"),
    difficulty: difficultyFromTarget(target),
    meetsTarget: meets,
    computedAt: new Date().toISOString(),
  });
}

/** Merkle root from txids in display order. Returns root (display) and every level for visualization. */
export async function merkleRoot(txidsDisplay: Hex[]): Promise<{ root: Hex; levels: Hex[][] }> {
  if (txidsDisplay.length === 0) throw new Error("Merkle tree needs at least one txid");
  for (const t of txidsDisplay) if (!isHex(t) || t.length !== 64) throw new Error(`Malformed txid: ${t.slice(0, 20)}…`);
  let level = txidsDisplay.map((t) => reverseHex(t.toLowerCase()));
  const levels: Hex[][] = [level.map(reverseHex)];
  while (level.length > 1) {
    if (level.length % 2) level = [...level, level[level.length - 1]];
    const next: Hex[] = [];
    for (let i = 0; i < level.length; i += 2) next.push(bytesToHex(await sha256d(hexToBytes(level[i] + level[i + 1]))));
    level = next;
    levels.push(level.map(reverseHex));
  }
  return { root: reverseHex(level[0]), levels };
}

export function compareHashes(a: Hex, b: Hex): { equal: boolean; firstDiff: number } {
  const x = a.trim().toLowerCase(), y = b.trim().toLowerCase();
  let i = 0;
  while (i < Math.min(x.length, y.length) && x[i] === y[i]) i++;
  return { equal: x === y, firstDiff: x === y ? -1 : i };
}

/** Minimal local nonce search (the "mining engine" data source). Never alters the provided prefix. */
export async function searchNonce(headerHex: Hex, start: number, count: number) {
  const base = hexToBytes(headerHex);
  if (base.length !== 80) throw new Error("Malformed header");
  const work = base.slice();
  let best: { nonce: number; hash: Hex } | null = null;
  for (let n = start; n < start + count; n++) {
    const nn = n >>> 0;
    work[76] = nn & 255; work[77] = (nn >>> 8) & 255; work[78] = (nn >>> 16) & 255; work[79] = (nn >>> 24) & 255;
    const disp = reverseHex(bytesToHex(await sha256d(work)));
    if (!best || disp < best.hash) best = { nonce: nn, hash: disp };
  }
  const bestHeader = bytesToHex(work.slice(0, 76)) + bytesToHex(new Uint8Array([best!.nonce & 255, (best!.nonce >>> 8) & 255, (best!.nonce >>> 16) & 255, (best!.nonce >>> 24) & 255]));
  return { tried: count, bestHeader, bestHash: best!.hash };
}

export const GENESIS_HEADER =
  "0100000000000000000000000000000000000000000000000000000000000000000000003ba3edfd7a7b12b27ac72c3e67768f617fc81bc3888a51323a9fb8aa4b1e5e4a29ab5f49ffff001d1dac2b7c";
