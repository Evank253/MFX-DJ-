/**
 * Cryptographic INTERPRETATION layer (translator).
 * Read-only: receives frozen VerificationResult objects and produces text.
 * It never computes, edits, or re-encodes hashes, nonces, headers or targets.
 */
import type { VerificationResult } from "./btc-crypto";

export type Lang = "en" | "es" | "fr";

export interface Explanation {
  field: string;
  value: string; // exact original value, copied verbatim
  text: string;
  sourceRef: string; // verification id + source header
  verified: boolean;
}

const T: Record<Lang, Record<string, (v: string) => string>> = {
  en: {
    version: (v) => `Block version ${v}: signals which consensus rules / soft-fork bits the miner supports.`,
    prev: () => `Hash of the previous block. Links this header into the chain.`,
    merkle: () => `Merkle root: a single SHA-256d fingerprint committing to every transaction in the block.`,
    time: (v) => `Timestamp: ${v} (UTC), as claimed by the miner.`,
    bits: (v) => `Compact target (nBits) ${v}: exponent + mantissa encoding the difficulty target.`,
    nonce: (v) => `Nonce ${v}: the 32-bit counter miners vary to search for a valid hash.`,
    hash: () => `Block hash = SHA-256(SHA-256(header)), shown byte-reversed as explorers display it.`,
    target: () => `Decoded target. The hash, read as a 256-bit number, must be ≤ this value.`,
    ok: () => `Verified: the independently computed hash is at or below the target. Proof-of-work is valid for this header.`,
    bad: () => `Not valid: the computed hash is above the target. This header does not satisfy proof-of-work.`,
  },
  es: {
    version: (v) => `Versión de bloque ${v}: indica qué reglas de consenso / bits de soft-fork admite el minero.`,
    prev: () => `Hash del bloque anterior. Enlaza este encabezado con la cadena.`,
    merkle: () => `Raíz de Merkle: una huella SHA-256d que compromete todas las transacciones del bloque.`,
    time: (v) => `Marca de tiempo: ${v} (UTC), declarada por el minero.`,
    bits: (v) => `Objetivo compacto (nBits) ${v}: exponente + mantisa que codifican la dificultad.`,
    nonce: (v) => `Nonce ${v}: contador de 32 bits que el minero varía para buscar un hash válido.`,
    hash: () => `Hash del bloque = SHA-256(SHA-256(encabezado)), mostrado con bytes invertidos.`,
    target: () => `Objetivo decodificado. El hash, como número de 256 bits, debe ser ≤ este valor.`,
    ok: () => `Verificado: el hash calculado de forma independiente está por debajo del objetivo. Prueba de trabajo válida.`,
    bad: () => `No válido: el hash calculado supera el objetivo. No cumple la prueba de trabajo.`,
  },
  fr: {
    version: (v) => `Version du bloc ${v} : indique les règles de consensus / bits de soft-fork supportés.`,
    prev: () => `Hash du bloc précédent. Relie cet en-tête à la chaîne.`,
    merkle: () => `Racine de Merkle : empreinte SHA-256d engageant toutes les transactions du bloc.`,
    time: (v) => `Horodatage : ${v} (UTC), déclaré par le mineur.`,
    bits: (v) => `Cible compacte (nBits) ${v} : exposant + mantisse codant la difficulté.`,
    nonce: (v) => `Nonce ${v} : compteur 32 bits que le mineur fait varier.`,
    hash: () => `Hash du bloc = SHA-256(SHA-256(en-tête)), affiché en octets inversés.`,
    target: () => `Cible décodée. Le hash, lu comme nombre 256 bits, doit être ≤ cette valeur.`,
    ok: () => `Vérifié : le hash calculé indépendamment est sous la cible. Preuve de travail valide.`,
    bad: () => `Invalide : le hash calculé dépasse la cible. Preuve de travail non satisfaite.`,
  },
};

export function interpret(r: VerificationResult, lang: Lang): Explanation[] {
  const t = T[lang];
  const ref = `verification:${r.id} · header:${r.sourceHeaderHex.slice(0, 16)}…`;
  const f = r.fields;
  const bitsHex = "0x" + f.bits.toString(16).padStart(8, "0");
  const e = (field: string, value: string, text: string): Explanation => ({ field, value, text, sourceRef: ref, verified: r.meetsTarget });
  return [
    e("version", String(f.version), t.version(String(f.version))),
    e("prevBlockHash", f.prevBlockHash, t.prev("")),
    e("merkleRoot", f.merkleRoot, t.merkle("")),
    e("timestamp", String(f.timestamp), t.time(new Date(f.timestamp * 1000).toISOString())),
    e("bits", bitsHex, t.bits(bitsHex)),
    e("nonce", String(f.nonce), t.nonce(String(f.nonce))),
    e("hash", r.hashDisplay, t.hash("")),
    e("target", r.target, t.target("")),
    e("verdict", r.meetsTarget ? "valid" : "invalid", r.meetsTarget ? t.ok("") : t.bad("")),
  ];
}

/** Explains why input is malformed, without "fixing" it. */
export function diagnose(input: string): string[] {
  const s = input.trim();
  const issues: string[] = [];
  if (/[^0-9a-fA-F]/.test(s)) issues.push("Contains non-hexadecimal characters.");
  if (s.length % 2) issues.push("Odd number of hex digits — not whole bytes.");
  if (s.length !== 160) issues.push(`Header must be 160 hex chars (80 bytes); got ${s.length}.`);
  return issues;
}
