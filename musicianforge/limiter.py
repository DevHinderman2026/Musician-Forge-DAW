"""The safety limiter (0.9.15; Russell, 16 Nov 2026: "if you add maybe 3 instruments ... the distortion is already
clipping"; he chose a safety limiter on playback and exports in every project, plus quieter starting levels for new
tracks in new projects).

Until 0.9.15 the mix went straight to full scale, where everything louder was cut off flat (np.clip in
Engine.process): three instruments playing held chords at a strong velocity passed full scale (measured with
GeneralUser GS: piano, strings and organ, five-note chords at velocity 127, track volume 100: 2.3 dB over), and that
flat cut is what distortion sounds like. The limiter turns the whole mix down just enough, at once, when a moment
would pass the ceiling (one decibel under full scale), holds that for a moment and lets the level come back slowly,
so nothing is cut flat and nothing pumps. Below the ceiling it does nothing at all: a mix that never reaches it is
exactly as it was, sample for sample.

It works without looking ahead, so it adds no delay: what Musician Forge plays and records stays on time, and every
recording delay measured before stays right. Being instant, the very first wave of a sudden loud moment is turned
down on its own peak; the hold keeps the level down for the waves that follow, so a held chord or a bass note is not
bent out of shape wave after wave.

The limiter also keeps count of how hard it worked: the most it turned the mix down (most_db), for the words after
Stop and in the export result (Russell: said only when it was more than about 3 dB, WORKED_DB).

numpy only, and fully vectorized: a block that stays below the ceiling costs one maximum.
"""

import math

import numpy as np

CEILING_DB = -1.0                       # the loudest the limiter lets through: one decibel under full scale
CEILING = 10.0 ** (CEILING_DB / 20.0)
HOLD_SECONDS = 0.021                    # how long it keeps the level down after a loud moment (1024 samples at 48 kHz)
RELEASE_SECONDS = 0.15                  # then how quickly the level comes back (time constant)
WORKED_DB = 3.0                         # turned down by more than this: Musician Forge says so (Russell, 16 Nov 2026)
WORKED_LEVEL = CEILING * 10.0 ** (WORKED_DB / 20.0)   # a level before the limiter that it turns down by WORKED_DB
QUIET = 1e-7                            # less turning down than this is none (the level is back)


def reduction_db(level):
    """How many decibels the limiter turns a moment of this level (before it) down by: 0 at or below the ceiling."""
    level = float(level)
    if level <= CEILING:
        return 0.0
    return 20.0 * math.log10(level / CEILING)


def _hold_length(sample_rate):
    """The hold in samples, a power of two (the sliding maximum below doubles its window each step)."""
    wanted = max(1, int(round(HOLD_SECONDS * sample_rate)))
    length = 1
    while length < wanted:
        length *= 2
    return length


def sliding_max(values, window):
    """out[i] = the largest of values[i - window + 1 .. i] (window a power of two; values longer than window - 1).
    Returns the len(values) - window + 1 results that have a whole window."""
    m = np.array(values, dtype=np.float64, copy=True)
    w = 1
    while w < window:
        m[w:] = np.maximum(m[w:], m[:-w])
        w *= 2
    return m[window - 1:]


class SafetyLimiter:
    """Keeps a stereo mix under CEILING. process() changes the block it is given (frames, channels) in place."""

    def __init__(self, sample_rate=48000):
        self.sample_rate = int(sample_rate)
        self.hold = _hold_length(self.sample_rate)
        self.release = math.exp(-1.0 / (RELEASE_SECONDS * self.sample_rate))   # per sample
        self.reset()
        self.reset_meter()

    def reset(self):
        """Forget any turning down in progress (a fresh start: an export, or after silence)."""
        self.reduction = 0.0                                  # how much the level is turned down now (1 - gain)
        self._needed = np.zeros(self.hold - 1)                # the last hold - 1 samples' needs, for the hold

    def reset_meter(self):
        """Start counting again: since Play, say."""
        self.most_db = 0.0             # the most it turned the mix down, in decibels
        self.worked_blocks = 0         # blocks in which it turned the mix down by more than WORKED_DB

    @property
    def active(self):
        return self.reduction > QUIET or bool(self._needed.any())

    def process(self, block):
        """Turn the block down where it would pass the ceiling. Returns the block (changed in place)."""
        frames = len(block)
        if not frames:
            return block
        level = np.abs(block).max(axis=1) if block.ndim > 1 else np.abs(block)
        loudest = float(level.max())
        if loudest <= CEILING and not self.active:
            return block                              # nothing to do: exactly as it was
        level = level.astype(np.float64)
        with np.errstate(divide="ignore", invalid="ignore"):
            need = np.where(level > CEILING, 1.0 - CEILING / np.maximum(level, 1e-30), 0.0)
        held = sliding_max(np.concatenate((self._needed, need)), self.hold)
        self._needed = np.concatenate((self._needed, need))[-(self.hold - 1):] if self.hold > 1 else self._needed
        # reduction[n] = max(held[n], reduction[n - 1] * release): the hold, then the slow way back up. Written out:
        # the largest of held[k] * release ** (n - k) for k <= n, and of what was turned down before this block.
        n = np.arange(frames, dtype=np.float64)
        decay = self.release ** n
        rising = held / decay
        reduction = np.maximum(np.maximum.accumulate(rising) * decay, self.reduction * self.release * decay)
        reduction = np.minimum(reduction, 1.0)
        self.reduction = float(reduction[-1])
        if self.reduction <= QUIET and not self._needed.any():
            self.reduction = 0.0
        gain = 1.0 - reduction
        if block.ndim > 1:
            block *= gain[:, None].astype(block.dtype)
        else:
            block *= gain.astype(block.dtype)
        least = float(gain.min())
        if least < 1.0:
            turned = -20.0 * math.log10(max(least, 1e-9))
            self.most_db = max(self.most_db, turned)
            if turned > WORKED_DB:
                self.worked_blocks += 1
        return block
