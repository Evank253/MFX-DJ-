"""Exact audio-sample <-> musical-tick conversion (MFX-DJ-SCHEMA-002 timing rules).

Model
- Audio position: integer sample index within (audio_clock_id, sample_rate).
- Musical position: integer MFX_TICKS at a declared PPQ (ticks per quarter note).
- Tempo map: versioned, piecewise-constant list of (start_tick, microseconds_per_quarter).
  The first entry must start at tick 0; start ticks must strictly increase.

Precision
- All arithmetic uses fractions.Fraction. No floating point is used.
- Conversion from a continuous quantity to an integer applies an explicit rounding
  policy (HALF_UP, HALF_EVEN, FLOOR or CEILING). The result carries the exact
  residual so callers can detect lossy conversions.
- Precision limit: one sample at rate R corresponds to 1/R seconds; one tick at
  tempo T (microseconds per quarter) and PPQ P corresponds to T/P microseconds.
  A sample->tick->sample round trip is exact only when the intermediate value is an
  integer; otherwise it is reported as lossy.

Clock-domain rule
- Positions from different audio_clock_id or sample_rate values must never be
  combined arithmetically; `require_same_clock` enforces this.
"""
from fractions import Fraction
from math import floor, ceil

ROUNDING_POLICIES = ("HALF_UP", "HALF_EVEN", "FLOOR", "CEILING")


class TimingError(ValueError):
    pass


def validate_tempo_map(tempo_map):
    """Raise TimingError if the tempo map is not strictly increasing from tick 0 with positive tempos."""
    if not tempo_map:
        raise TimingError("tempo map must contain at least one entry")
    if tempo_map[0]["start_tick"] != 0:
        raise TimingError("tempo map must start at tick 0")
    prev = -1
    for e in tempo_map:
        if e["microseconds_per_quarter"] < 1:
            raise TimingError("microseconds_per_quarter must be >= 1")
        if e["start_tick"] <= prev:
            raise TimingError("tempo map start_tick values must be strictly increasing")
        prev = e["start_tick"]


def _round(x: Fraction, policy: str) -> int:
    if policy == "FLOOR":
        return floor(x)
    if policy == "CEILING":
        return ceil(x)
    if policy == "HALF_UP":
        return floor(x + Fraction(1, 2))
    if policy == "HALF_EVEN":
        f = floor(x)
        diff = x - f
        if diff > Fraction(1, 2):
            return f + 1
        if diff < Fraction(1, 2):
            return f
        return f if f % 2 == 0 else f + 1
    raise TimingError(f"unknown rounding policy: {policy}")


def _seconds_at_tick(tick: int, tempo_map, ppq: int) -> Fraction:
    """Exact seconds from tick 0 to `tick` under the piecewise tempo map."""
    total = Fraction(0)
    for i, seg in enumerate(tempo_map):
        start = seg["start_tick"]
        end = tempo_map[i + 1]["start_tick"] if i + 1 < len(tempo_map) else None
        if tick <= start:
            break
        seg_end = tick if end is None else min(tick, end)
        ticks_in_seg = seg_end - start
        total += Fraction(ticks_in_seg * seg["microseconds_per_quarter"], ppq * 1_000_000)
    return total


def ticks_to_samples(ticks: int, sample_rate: int, ppq: int, tempo_map, rounding: str = "HALF_UP"):
    """Convert integer MFX_TICKS to integer samples.

    Returns dict: {samples, exact_samples (Fraction as "n/d"), residual, exact (bool)}.
    """
    validate_tempo_map(tempo_map)
    if ticks < 0 or ppq < 1 or sample_rate < 1:
        raise TimingError("ticks >= 0, ppq >= 1, sample_rate >= 1 required")
    seconds = _seconds_at_tick(ticks, tempo_map, ppq)
    exact = seconds * sample_rate
    rounded = _round(exact, rounding)
    return {"samples": rounded, "exact": exact.denominator == 1,
            "exact_value": f"{exact.numerator}/{exact.denominator}",
            "residual": f"{(exact - rounded).numerator}/{(exact - rounded).denominator}"}


def samples_to_ticks(sample_position: int, sample_rate: int, ppq: int, tempo_map, rounding: str = "HALF_UP"):
    """Convert integer samples (within one clock domain) to integer MFX_TICKS.

    The inverse search is exact: the tick whose start time is nearest to the sample
    time is found by walking tempo segments with Fractions.
    """
    validate_tempo_map(tempo_map)
    if sample_position < 0 or ppq < 1 or sample_rate < 1:
        raise TimingError("sample_position >= 0, ppq >= 1, sample_rate >= 1 required")
    target_seconds = Fraction(sample_position, sample_rate)
    elapsed = Fraction(0)
    tick_exact = None
    for i, seg in enumerate(tempo_map):
        start = seg["start_tick"]
        end = tempo_map[i + 1]["start_tick"] if i + 1 < len(tempo_map) else None
        mpq = seg["microseconds_per_quarter"]
        if end is None:
            remaining = target_seconds - elapsed
            tick_exact = start + remaining * ppq * 1_000_000 / mpq
            break
        seg_seconds = Fraction((end - start) * mpq, ppq * 1_000_000)
        if elapsed + seg_seconds > target_seconds:
            remaining = target_seconds - elapsed
            tick_exact = start + remaining * ppq * 1_000_000 / mpq
            break
        elapsed += seg_seconds
    rounded = _round(tick_exact, rounding)
    return {"ticks": rounded, "exact": tick_exact.denominator == 1,
            "exact_value": f"{tick_exact.numerator}/{tick_exact.denominator}",
            "residual": f"{(tick_exact - rounded).numerator}/{(tick_exact - rounded).denominator}"}


def require_same_clock(a, b):
    """Refuse arithmetic across clock domains. a and b are audio position dicts."""
    if a["audio_clock_id"] != b["audio_clock_id"] or a["sample_rate"] != b["sample_rate"]:
        raise TimingError("cross-clock-domain arithmetic is prohibited")
    return True
