"""Rhythm players: Anvil (drums), Bellows (bass), Ember (keys), Spark (synth) and Hammer (guitar).

A rhythm player region holds no notes of its own. Its notes are worked out from its settings by
one function, perform(), whose inputs are the style, its variation, intensity, complexity, fills,
swing, the pieces' own settings, the chords it plays (from the chord track), the hits of the track
it follows, the region's length and a performance number. The same inputs always give exactly the
same notes: every random choice comes from a generator seeded with those settings (and the bar
number), never from the clock. So undo and redo are exact, and a reopened project plays the same
performance.

Each style is a set of rules: where the kick, snare and hi-hat go in a dubstep bar, how a
walking bass approaches the next chord, how a metal guitarist gallops. Since 0.9.2 (Russell,
8 Oct 2026: "super important") a style has real variations (player_variations.py): each is a
recognisably different groove or part, chosen by number. Reforge never changes the variation: it
moves to another performance number, which changes the fills and the small details (ghost notes,
which extra hits come, the voicings), so a reforged dubstep bar keeps its groove. Variation 1 is
each style exactly as it was in 0.8, and an older project's old "variation" number becomes its
performance number, so older projects sound exactly the same.

Pieces (0.9.2, player_pieces.py): Anvil's kit pieces and the other players' parts each have their
own settings (on or off, pattern, extras, hand-made steps); with every piece at its default the
notes are exactly what the style plays.

Follow: a player can lock its rhythm to another track's hits (note starts, or the hits found
in a recording). Pitches always come from the chord track.
"""

import bisect
import copy
import hashlib
import json
import math
import random
from dataclasses import dataclass, field

from . import chords as chordtrack
from . import player_pieces as pp
from . import player_variations as pv
from . import theory
from .song import MAX_BARS, Note
from .timeline import MAX_BPM, MAX_NUMERATOR, MIN_BPM, PPQ

STEP = PPQ // 4                  # a sixteenth note
GROUP_ELECTRONIC, GROUP_ACOUSTIC, GROUP_PERCUSSION = "Electronic", "Acoustic", "Percussion"

# ----------------------------------------------------------------------
# players and styles
# ----------------------------------------------------------------------


@dataclass(frozen=True)
class Style:
    key: str
    name: str
    description: str
    patch: tuple                 # default (bank, program, name)
    group: str = ""              # drums only: Electronic, Acoustic or Percussion
    swing: int = 0               # the style's own swing (0 to 100)
    follow: str = "chords"       # the default Follow setting


@dataclass(frozen=True)
class Player:
    key: str
    name: str
    role: str                    # "drums", "bass", "keys", "synth" or "guitar"
    styles: tuple

    def style(self, key):
        for style in self.styles:
            if style.key == key:
                return style
        return self.styles[0]

    @property
    def title(self):
        return "{}, {}".format(self.name, self.role)


FORGE_DUBSTEP_KIT = (128, 100, "Forge Dubstep Kit")
FORGE_HOUSE_KIT = (128, 101, "Forge House Kit")
FORGE_TRAP_KIT = (128, 102, "Forge Trap Kit")
FORGE_808 = (100, 38, "Forge 808 Sub")
GUITAR_PACK_1 = (40, 0, "FSBS Electric Guitar Distorted 1")
GUITAR_PACK_2 = (41, 0, "FSBS Electric Guitar Distorted 2")
STAND_IN_GUITAR = (0, 30, "Distortion Guitar")

ANVIL = Player("anvil", "Anvil", "drums", (
    Style("dubstep", "Dubstep", "Half time at full weight: the kick on one, a huge snare on three, busy hats.",
          FORGE_DUBSTEP_KIT, GROUP_ELECTRONIC, 0, "none"),
    Style("house", "House", "Four on the floor, claps on two and four, open hats on the offbeats, a shaker.",
          FORGE_HOUSE_KIT, GROUP_ELECTRONIC, 30, "none"),
    Style("trap", "Trap", "Half time with syncopated kicks, crisp claps and hi-hat rolls in 32nds and triplets.",
          FORGE_TRAP_KIT, GROUP_ELECTRONIC, 0, "none"),
    Style("rock", "Rock", "A straight rock beat: kick on one and three, snare on two and four, eighth hats.",
          (128, 8, "Room"), GROUP_ACOUSTIC, 0, "none"),
    Style("hard_rock", "Hard rock", "Big and driving: pushed kicks, open hats and crashes on the downbeats.",
          (128, 16, "Power"), GROUP_ACOUSTIC, 0, "none"),
    Style("metal", "Metal", "Double kick in eighths and sixteenths, a solid backbeat, china and crash accents.",
          (128, 16, "Power"), GROUP_ACOUSTIC, 0, "none"),
    Style("jazz", "Jazz", "Swinging ride cymbal, hi-hat on two and four, feathered kick and comping snare.",
          (128, 32, "Jazz"), GROUP_ACOUSTIC, 60, "none"),
    Style("funk", "Funk", "Syncopated sixteenth-note kicks, ghost notes on the snare, tight sixteenth hats.",
          (128, 2, "Standard 3"), GROUP_ACOUSTIC, 15, "none"),
    Style("pop", "Pop", "A clean, steady pop beat with eighth hats and a tambourine when it builds.",
          (128, 0, "Standard 1"), GROUP_ACOUSTIC, 0, "none"),
    Style("hand_percussion", "Hand percussion", "Congas, bongos and claves in a Latin-flavoured groove.",
          (128, 0, "Standard 1"), GROUP_PERCUSSION, 10, "none"),
    Style("shakers", "Shakers and tambourine", "A shaker in sixteenths and a tambourine on the backbeat.",
          (128, 0, "Standard 1"), GROUP_PERCUSSION, 10, "none"),
))

BELLOWS = Player("bellows", "Bellows", "bass", (
    Style("eighths", "Driving eighths", "Steady eighth notes on the chord's root, with octave jumps as it gets "
          "more complex.", (0, 34, "Pick Bass")),
    Style("roots", "Root notes", "Long notes on the chord's root: simple and solid.", (0, 33, "Finger Bass")),
    Style("funk", "Funk", "Syncopated sixteenths, octave pops and ghost notes.", (0, 36, "Slap Bass 1"), swing=15),
    Style("walking", "Walking", "A jazz walking line in quarter notes that leads into each new chord.",
          (0, 32, "Acoustic Bass"), swing=60),
    Style("dubstep", "Dubstep sub", "Deep sub-bass in half time, with drops to the low octave.", FORGE_808),
    Style("house", "House offbeat", "Short offbeat notes that bounce against a four-on-the-floor kick.",
          (0, 38, "Synth Bass 1"), swing=30),
    Style("trap", "Trap 808", "Long 808 notes on syncopated hits, following the chords.", FORGE_808),
    Style("metal", "Metal gallop", "Low root notes in gallops and sixteenth chugs, locked with the guitar.",
          (0, 34, "Pick Bass")),
))

EMBER = Player("ember", "Ember", "keys", (
    Style("block", "Block chords", "Full chords on the downbeats, with the root in the left hand.",
          (0, 0, "Grand Piano")),
    Style("pulse", "Pop pulse", "Chords pulsing in eighth notes.", (0, 0, "Grand Piano")),
    Style("arpeggio", "Ballad arpeggio", "Broken chords flowing up, up and down, or in waves.", (0, 0, "Grand Piano")),
    Style("comping", "Jazz comping", "Short, syncopated chords with sevenths and ninths.", (0, 4, "Electric Piano 1"),
          swing=60),
    Style("stabs", "Funk and house stabs", "Short offbeat chord stabs.", (0, 4, "Electric Piano 1"), swing=20),
))

SPARK = Player("spark", "Spark", "synth", (
    Style("pad", "Pad", "Sustained chords that change smoothly.", (0, 89, "Warm Pad")),
    Style("arp_up", "Arpeggio up", "Chord notes climbing in eighths, or sixteenths from Complexity 40.",
          (0, 81, "Saw Lead")),
    Style("arp_updown", "Arpeggio up and down", "Chord notes climbing and falling.", (0, 80, "Square Lead")),
    Style("pluck", "Pluck sequence", "A rhythmic pluck pattern on the chord notes.", (0, 81, "Saw Lead")),
    Style("gate", "Trance gate", "The chord chopped into a sixteenth-note rhythm.", (0, 90, "Polysynth")),
    Style("stabs", "Dubstep stabs", "Hard, syncopated chord stabs.", (0, 81, "Saw Lead")),
))

HAMMER = Player("hammer", "Hammer", "guitar", (
    Style("chugs", "Power chord chugs", "Tight, muted power chords in sixteenths, accented on the beat.",
          GUITAR_PACK_1),
    Style("gallop", "Metal gallop", "An eighth and two sixteenths on every beat.", GUITAR_PACK_1),
    Style("hard_rock", "Hard rock riff", "Power chords in eighths, ringing on the big beats, with pickups.",
          GUITAR_PACK_2),
    Style("palm_eighths", "Muted eighths", "Steady muted eighth notes on the root power chord.", GUITAR_PACK_2),
    Style("strum", "Rock strum", "Full chords strummed down and up.", GUITAR_PACK_2),
    Style("arpeggio", "Picked chords", "Chord notes picked one at a time.", GUITAR_PACK_2),
))

PLAYERS = {p.key: p for p in (ANVIL, BELLOWS, EMBER, SPARK, HAMMER)}
PLAYER_ORDER = ["anvil", "bellows", "ember", "spark", "hammer"]

DEFAULTS = {"intensity": 60, "complexity": 40, "fills": 40, "fill_complexity": 50, "follow_amount": 70, "sensitivity": 50,
            "variation": 1, "performance": 1, "play_after_reforge": True}
SETTING_RANGES = {"intensity": (0, 100), "complexity": (0, 100), "fills": (0, 100), "fill_complexity": (0, 100),
                  "swing": (0, 100),
                  "follow_amount": (0, 100), "sensitivity": (0, 100)}
# Reforge picks a performance at random from this many (Russell, 21 Oct 2026: "9999 possibilities ... there should be
# way more than that ... picked at random and it should be pretty much infinite"). 2**53 - 1 is the largest whole
# number every JSON reader keeps exactly; a project saved before keeps its own number (1 to 9999 are in here too).
MAX_PERFORMANCE = 2 ** 53 - 1
# Rules a region plays by (Russell, 10 Oct 2026: "make this project the exception of all these changes unless I
# manually change something"). 1: as before 10 Oct 2026, 3 PM (louder drums, fills only at phrase ends, no piece
# Complexity of its own, fewer fill shapes, no hi-hat builds or per-performance habits); 2: from 10 Oct 2026; 3: from
# 0.9.7 (the review, 23 Oct 2026: a region that starts partway through a bar keeps that bar's long notes, its crash and
# its hand-made steps' first bar; an empty chord track is one chord change per change of key, not one per bar; the
# Forge Dubstep and Trap kits crash after a fill instead of playing their reverse-cymbal swell). A region saved before
# has no "rules", so it keeps 1 until it is changed in the editor (session_music.py); a region with 2 keeps 2 the same
# way; 4: from 0.9.8 (24 Oct 2026: the Hi-hat pedal plays by itself in funk and pop; the melodic players' fixes of
# 0.9.8, see rules_4); 5: from 0.9.9 (25 Oct 2026: every drummer crashes where the region starts and after every
# fill, jazz and the hand percussion styles too, and after fills whatever the Crash's When is, unless it is Never;
# see rules_5); 6: from 0.9.10 (25 Oct 2026, Russell: "when a fill comes in and there's a crash there needs to be
# the bass pedal too": the kick lands with every crash where the region starts and after a fill, whatever the Kick
# piece's state, see rules_6; the melodic players' fixes of the third review, _struck_again_at_changes and
# _hits_together). 7: from 0.9.11 (25 Oct 2026, Russell's answers: the hi-hat pedal waits where the hand
# plays an open hi-hat, a percussion sound you turn on is not held to the drummer's two hands, a follower plays its own
# part in a bar where the followed track is silent, the lead-in note an eighth before the change in meters counted in
# threes, a long arpeggio note cut by a chord change gives way to the new chord at once, a step "as the style plays
# it" at Loudness 0 plays the style's notes; see rules_7). 8: from 0.9.12 (10 Nov 2026, Russell: "the fills sound a
# little bit rough in certain spots": the drummer's fills are played as a drummer plays them, a rhythm that keeps
# every beat, flams on the beats and the eighth notes only, thirty-second notes only as a ruff into the next bar; see
# rules_8 and _drum_fill_8). 9: from 0.9.13 (10 Nov 2026, Russell: metal's breakdown at Complexity 100 "is supposed to
# have a lot more kick drum and a lot more snare", and the fills need flams, stop breaks, the snare and the toms
# together and the china kept going "depending on where the drummer's hands are": the grooves that played the same at
# every Complexity get busier, player_variations.BUSIER, and the drummer's fills are orchestrated as drummers play
# them, _drum_fill_9; see rules_9). New regions get 9.
RULES = 9


NEWER_RULES = 999               # the highest rules number taken for a newer version's (a larger one is damage: 1)


def rules_4(settings):
    """The fixes of 0.9.8 (RULES): only for regions made or changed since."""
    return settings.get("rules", 1) >= 4


def rules_5(settings):
    """The changes of 0.9.9 (RULES): only for regions made or changed since."""
    return settings.get("rules", 1) >= 5


def rules_6(settings):
    """The changes of 0.9.10 (RULES): only for regions made or changed since."""
    return settings.get("rules", 1) >= 6


def rules_7(settings):
    """The changes of 0.9.11 (RULES): only for regions made or changed since."""
    return settings.get("rules", 1) >= 7


def rules_8(settings):
    """The changes of 0.9.12 (RULES): only for regions made or changed since."""
    return settings.get("rules", 1) >= 8


def rules_9(settings):
    """The changes of 0.9.13 (RULES): only for regions made or changed since."""
    return settings.get("rules", 1) >= 9


def to_todays_rules(settings):
    """A region changed by hand plays by today's rules (RULES). What only the old rules read goes with it: the
    Hi-hat's "old_off" (pp.old_pieces_to_new; which of a region's two old hi-hat pieces was off) becomes the
    pattern itself, keeping only the part that played."""
    settings["rules"] = RULES
    hat = (settings.get("pieces") or {}).get("hat")
    if isinstance(hat, dict):
        hat.pop("open_busy", None)              # (the Open hi-hat's own Complexity: the one Hi-hat has one)
        hat.pop("old_steps", None)              # (whose steps they were: the one Hi-hat's now)
        hat.pop("old_bars", None)               # (how long each old piece's steps were)
    if isinstance(hat, dict) and hat.get("old_off"):
        gone = hat.pop("old_off")
        pattern = hat.get("pattern", "style")
        tokens = ["c:style", "o:style"] if pattern == "style" else ([] if pattern == "none" else pattern.split("+"))
        opened = [t for t in tokens if t.startswith("o:") or t.startswith("g:open_")]
        kept = [t for t in tokens if (t in opened) == gone.startswith("closed")]
        if kept:
            hat["pattern"] = "+".join(kept)
        else:
            hat.pop("pattern", None)
            hat["on"] = False
    return settings


def new_rules(settings):
    return settings.get("rules", 1) >= 2


def rules_3(settings):
    """The fixes of 0.9.7 (RULES): only for regions made or changed since."""
    return settings.get("rules", 1) >= 3


_CHANCE = random.SystemRandom()          # Reforge's own random numbers: never the same sequence twice


def random_performance(current=None):
    """A performance number picked at random, never the one playing now: which fills come where, their shapes, the
    ghost notes, accents and voicings all follow from it, so each Reforge is a new draw from about nine quadrillion."""
    while True:
        number = _CHANCE.randint(1, MAX_PERFORMANCE)
        if number != current:
            return number


def style_label(player, style):
    return "{}: {}".format(style.group, style.name) if style.group else style.name


# Metal and hard rock drummers start at full Intensity (0.9.15; Russell, 16 Nov 2026: "the metal drummers and hard
# rock drummers, every region that's created, intensity should always start out at 100% intensity"). A region made
# with one of these styles, or changed to one, gets Intensity 100 and "intensity_auto" (the 100 was Musician Forge's,
# not the user's); changed to another style with that 100 untouched, it goes back to 60 (DEFAULTS). Moving Intensity
# by hand takes "intensity_auto" away. Regions saved before keep the Intensity they have.
LOUD_DRUM_STYLES = ("metal", "hard_rock")
LOUD_INTENSITY = 100


def starts_loud(player_key, style_key):
    """Whether a region of this player and style starts at LOUD_INTENSITY."""
    return player_key == "anvil" and style_key in LOUD_DRUM_STYLES


def new_settings(player_key, style_key=None):
    """A rhythm player region's settings, starting from a style's defaults."""
    player = PLAYERS[player_key]
    style = player.style(style_key) if style_key else player.styles[0]
    settings = {"player": player.key, "style": style.key, "swing": style.swing,
                "swing_note": natural_swing_note(player.key, style.key), "follow": style.follow,
                "follow_track": None}
    settings.update(DEFAULTS)
    if starts_loud(player.key, style.key):
        settings["intensity"] = LOUD_INTENSITY
        settings["intensity_auto"] = True
    settings["rules"] = RULES
    settings["pieces"] = {}
    return settings


def intensity_after_style_change(settings, old_style):
    """A drummer region's style has just changed from old_style (settings has the new one): Intensity 100 for metal
    and hard rock, and back to 60 when leaving them with that 100 untouched. Changes settings; returns what to say
    (" Intensity 100." or " Intensity back to 60.") or ""."""
    if settings["player"] != "anvil" or settings["style"] == old_style:
        return ""
    if starts_loud("anvil", settings["style"]):
        if settings["intensity"] == LOUD_INTENSITY:
            return ""                    # already 100: the user's own 100 stays theirs, an automatic one stays automatic
        settings["intensity"] = LOUD_INTENSITY
        settings["intensity_auto"] = True
        return " Intensity {}.".format(LOUD_INTENSITY)
    if starts_loud("anvil", old_style) and settings.get("intensity_auto") and settings["intensity"] == LOUD_INTENSITY:
        settings.pop("intensity_auto", None)
        settings["intensity"] = DEFAULTS["intensity"]
        return " Intensity back to {}.".format(DEFAULTS["intensity"])
    settings.pop("intensity_auto", None)
    return ""


def _whole(value, low, high, default):
    try:
        return int(max(low, min(high, int(value))))
    except (TypeError, ValueError, OverflowError):
        return default


def clean_settings(raw):
    """Valid settings from a project file (anything damaged gets its default).

    Settings saved before 0.9.2 have no "performance": their "variation" was the seed of the performance, so it
    becomes the performance, and the variation is 1 (the style as it was), which plays exactly the same notes."""
    if not isinstance(raw, dict) or not isinstance(raw.get("player"), str) or raw["player"] not in PLAYERS:
        return None
    player = PLAYERS[raw["player"]]
    settings = new_settings(player.key, raw.get("style") if raw.get("style") in [s.key for s in player.styles]
                            else None)
    for key, (low, high) in SETTING_RANGES.items():
        if key in raw:
            settings[key] = _whole(raw[key], low, high, settings[key])
    # (0.9.15) kept only while it is true and Intensity is still the 100 it gave: a region saved before has none
    settings.pop("intensity_auto", None)
    if raw.get("intensity_auto") is True and settings["intensity"] == LOUD_INTENSITY:
        settings["intensity_auto"] = True
    if "performance" in raw:
        settings["performance"] = _whole(raw["performance"], 1, MAX_PERFORMANCE, 1)
        settings["variation"] = _whole(raw.get("variation", 1), 1, variation_count(settings), 1)
    else:
        settings["performance"] = _whole(raw.get("variation", 1), 1, MAX_PERFORMANCE, 1)
        settings["variation"] = 1
    if raw.get("swing_note") in SWING_NOTES:      # older projects have none: the style's own, as they played
        settings["swing_note"] = raw["swing_note"]
    if raw.get("follow") in ("chords", "track", "none"):
        settings["follow"] = raw["follow"]
    if isinstance(raw.get("follow_track"), int):
        settings["follow_track"] = raw["follow_track"]
    settings["play_after_reforge"] = bool(raw.get("play_after_reforge", True))
    rules = raw.get("rules")
    settings["rules"] = rules if type(rules) is int and 1 <= rules <= RULES else 1      # (2 stays 2)
    if type(rules) is int and RULES < rules <= NEWER_RULES:
        # a region made by a newer version, under rules this one does not have yet: the newest it has are the
        # nearest to what was made (0.9.13; until then it fell back to the oldest, rules 1, so a project from a
        # tester with a newer copy played its new regions as a version of early October did)
        settings["rules"] = RULES
    settings["pieces"] = pp.clean_pieces(player.key, raw.get("pieces"))
    feel = raw.get("feel_from")         # (where a moved or copied region's feel comes from, keep_feel; damaged: none)
    if isinstance(feel, (list, tuple)) and len(feel) in (2, 3) and all(type(x) is int for x in feel[:2]) \
            and 0 <= feel[0] < FEEL_LIMIT and abs(feel[1]) < FEEL_LIMIT:
        tempos = _clean_feel_tempos(feel[2]) if len(feel) == 3 else None
        if len(feel) == 2 or tempos:
            settings["feel_from"] = [feel[0], feel[1]] + ([tempos] if tempos else [])
    return settings


def variation_count(settings):
    return pv.count(settings["player"], settings["style"])


def describe_variation(settings, number=None):
    """'Variation 2 of 6: kick on one and the and of two, hi-hats in eighths'."""
    number = settings["variation"] if number is None else number
    return "Variation {} of {}: {}".format(number, variation_count(settings),
                                         pv.description(settings["player"], settings["style"], number))


def describe_settings(settings):
    player = PLAYERS[settings["player"]]
    style = player.style(settings["style"])
    return "{}, {}".format(player.title, style.name)


# ----------------------------------------------------------------------
# the inputs
# ----------------------------------------------------------------------
@dataclass
class Hit:
    """One hit of the followed part: when, how strong (0 to 1) and how low (0 high to 1 deep)."""

    tick: int
    weight: float
    low: float = 0.0


@dataclass
class Performance:
    notes: list
    fill_bars: list = field(default_factory=list)       # song bar numbers that have fills
    accents: int = 0                                      # accents in the followed part
    matched: int = 0                                      # accents the player locked to
    hits: int = 0                                         # hits found in the followed part


def hits_from_notes(notes, start, end, timeline):
    """The hits of a part played with notes: each note start, weighted by loudness, lowness and
    whether it falls on a beat. Notes starting together count as one hit."""
    by_tick = {}
    for note in notes:
        if start <= note.tick < end:
            by_tick.setdefault(note.tick, []).append(note)
    hits = []
    for tick in sorted(by_tick):
        group = by_tick[tick]
        loud = max(n.velocity for n in group) / 127.0
        low = max(0.0, min(1.0, (72 - min(n.pitch for n in group)) / 36.0))
        bar = timeline.tick_to_bar(tick)
        beat_ticks = timeline.ticks_per_beat(bar)
        on_beat = 1.0 if (tick - timeline.bar_to_tick(bar)) % beat_ticks == 0 else 0.0
        weight = min(1.0, 0.55 * loud + 0.25 * low + 0.2 * on_beat + 0.05 * (len(group) - 1))
        hits.append(Hit(tick, weight, low))
    return hits


def _hits_together(hits):
    """Rules 6, every player (the third review, 25 Oct 2026): the notes of a strum, or of a chord played by
    hand, struck within CHORD_TICKS of the first are one hit of the followed part, where its strongest note is (the
    first string of a strum, the main stroke of a drum fill's flam, not its grace note), as strong as that note. Each
    string of a strummed guitar was a hit of its own, so a player following it locked to one of the strings at
    random: late, off the grid, and judged by that string's loudness."""
    groups = []
    for hit in sorted(hits, key=lambda h: h.tick):
        if groups and hit.tick - groups[-1][0].tick <= CHORD_TICKS:
            groups[-1].append(hit)
        else:
            groups.append([hit])
    out = []
    for group in groups:
        strongest = max(group, key=lambda h: (h.weight, -h.tick))
        out.append(Hit(strongest.tick, strongest.weight, max(h.low for h in group)))
    return out


def accents(hits):
    """The hits that stand out: the stronger half (and every hit above 0.75)."""
    if not hits:
        return []
    weights = sorted(h.weight for h in hits)
    middle = weights[len(weights) // 2]
    return [h for h in hits if h.weight >= min(middle, 0.75)]


def _followed(hits, bars, settings):
    """The hits of the followed part a player locks to. Rules 8 (0.9.12; Russell, 10 Nov 2026, "Lock to every hit"),
    bar by bar: in a bar where the followed part has fewer hits than eighth notes, every one of them, the syncopated
    ones too; in a busier bar its stronger half: the stronger hits first, and of hits as strong as each other those on
    the beats, then those on the eighth notes, so a part in sixteenth notes is followed on its eighth notes and a
    part in eighth notes on its beats. Until then (accents) the hits as strong as the middle one of the whole region:
    of a riff played at one loudness, as notes from the computer keyboard are, only the hits on the beats (a riff on
    one, the a of one, the and of two, three and four got its kicks on one, three and four), and of a part in
    sixteenth notes at one loudness every single one."""
    if not rules_8(settings) or not hits or not bars:
        return accents(hits)
    starts = [bar.start for bar in bars]
    in_bars = {}
    for hit in hits:
        in_bars.setdefault(max(0, bisect.bisect_right(starts, hit.tick) - 1), []).append(hit)
    kept = set()
    for k, found in in_bars.items():
        bar = bars[k]
        if len(found) * 2 < bar.steps:
            kept.update(id(hit) for hit in found)
            continue

        def place(hit, bar=bar):
            """2 on a beat, 1 on an eighth note, 0 between."""
            step = (hit.tick - bar.start) / float(STEP)
            whole = int(round(step))
            if abs(step - whole) * STEP > 30 or not 0 <= whole < bar.steps:
                return 0
            return {0: 2, 2: 1}.get(bar.map[whole] % 4, 0)

        ranked = sorted(found, key=lambda hit: (-round(hit.weight, 3), -place(hit), hit.tick))
        kept.update(id(hit) for hit in ranked[:(len(found) + 1) // 2])
    return [hit for hit in hits if id(hit) in kept]


# ----------------------------------------------------------------------
# seeded choices
# ----------------------------------------------------------------------
def _seed(settings, salt):
    """The performance's random choices for one bar (salt). Variation 1 is seeded exactly as every performance was
    before 0.9.2 (the performance number in the place of the old variation number), so older projects play the
    same notes; another variation adds its number."""
    # Intensity is left out (0.9.4): it changes only how hard the notes are played, so moving it never changes which
    # notes there are
    keys = ("player", "style", "complexity", "fills", "swing")
    values = [settings.get(k) for k in keys] + [settings.get("performance", 1)]
    if settings.get("variation", 1) > 1:
        values += ["variation", settings["variation"]]
    text = json.dumps(values + [salt], sort_keys=True)
    return int.from_bytes(hashlib.sha256(text.encode("utf-8")).digest()[:8], "big")


def _piece_seed(settings, piece_key, salt):
    """Random choices that belong to one piece's own settings, kept apart from the performance's, so changing a
    piece never changes what the other pieces play."""
    return _seed(settings, ["piece", piece_key, salt])


def _steady_seed(settings, salt):
    """Rules 9: random choices that stay the same when Complexity changes (every other choice is made anew at each
    Complexity, _seed), so the notes a groove adds as it gets busier (_busier_hits) come in one by one and stay:
    more Complexity never takes one of them away."""
    values = [settings.get(key) for key in ("player", "style", "swing")] + [
        settings.get("performance", 1), settings.get("variation", 1), salt]
    return int.from_bytes(hashlib.sha256(json.dumps(values, sort_keys=True).encode("utf-8")).digest()[:8], "big")


# ----------------------------------------------------------------------
# the meter: every time signature, not only 4/4 (Russell, 10 Oct 2026: "If I switch the time signature the drummer
# should play in 3/4 time. Same with all the other session players")
# ----------------------------------------------------------------------
def pulse_lengths(numerator, denominator, steps):
    """The beats a player feels in one bar, as lengths in sixteenths: quarter notes in 3/4, 5/4 or 7/4 (and in 2/2,
    counted in quarters); dotted quarters in 6/8, 9/8 and 12/8; eighths grouped in twos with a three at the end in
    5/8 and 7/8 (7/8 is 2+2+3); sixteenths grouped in fours in x/16."""
    lengths = []
    if denominator <= 4:
        lengths = [4] * (steps // 4)
    elif denominator == 8:
        if numerator % 3 == 0:
            lengths = [6] * (numerator // 3)
        elif numerator == 1:
            lengths = [2]
        else:
            lengths = [4] * ((numerator - 3) // 2) + [6] if numerator % 2 else [4] * (numerator // 2)
    elif denominator == 16:
        lengths = [4] * (numerator // 4)
        rest = numerator % 4
        if rest == 1 and lengths:
            lengths[-1] += 1
        elif rest:
            lengths.append(rest)
    if not lengths or sum(lengths) != steps:
        lengths = [steps]
    return lengths


def pulse_roles(count):
    """Which beat of a 4/4 groove each beat of the bar plays: the first is one (the downbeat), the last is four (it
    leads into the next bar), and those between take two (the backbeat) and three in turn. 4/4 is 1 2 3 4; 3/4 and
    9/8 are 1 2 4; 6/8 is 1 2 (the snare on its second big beat); 5/4 is 1 2 3 2 4."""
    if count == 1:
        return [1]
    if count == 2:
        return [1, 2]
    if count == 3:
        return [1, 2, 4]
    return [1] + [2 if i % 2 == 0 else 3 for i in range(count - 2)] + [4]


def _inside(t, length):
    """Where sixteenth `t` of a beat `length` sixteenths long falls in a 4/4 beat (0 on the beat, 1 the e, 2 the and,
    3 the a): a dotted-quarter beat's three eighths are on the beat, and, and; its sixteenths between are e and a."""
    if length == 4:
        return t
    if length == 2:
        return (0, 2)[t]
    if length % 2 == 0:
        return 0 if t == 0 else (2 if t % 2 == 0 else (1 if t < length / 2.0 else 3))
    return min(3, int(round(t * 4.0 / length)))


class _Bar:
    """What a generator needs to know about one bar."""

    def __init__(self, number, start, end, steps, beat_steps, index, phrase_position, last_in_region, meter=(4, 4)):
        self.number = number            # the song's bar number
        self.start, self.end = start, end
        self.steps = steps              # sixteenths in the bar
        self.index = index              # 0 for the region's first bar
        self.phrase_position = phrase_position
        self.last_in_region = last_in_region
        self.tempo = None               # the fastest tempo in the bar (_bars sets it)
        self.key_notes = None           # the pitch classes of the bar's key (_bars sets them)
        # rules 3 (perform sets them) for a region that starts partway through its first bar: the step of the
        # region-start crash (the first step in the region) and which bar of hand-made steps a bar plays (the first
        # whole bar plays the first one, as the Step pattern view shows it)
        self.crash_step = 0 if index == 0 else None
        self.pattern_index = index
        self.meter = (meter[0], meter[1])     # (top number, bottom number): rules 7, the melodic players' lead-in notes
        lengths = pulse_lengths(meter[0], meter[1], steps)
        starts = [sum(lengths[:i]) for i in range(len(lengths))]
        self.pulses = list(zip(starts, lengths))             # (first sixteenth, length) of each beat
        self.beats = frozenset(starts)
        roles = pulse_roles(len(lengths))
        # each sixteenth's place in the style's 4/4 groove (0 to 15): 4/4 is itself, so it plays exactly as it did
        self.map = [0] * steps
        for (first, length), role in zip(self.pulses, roles):
            for t in range(length):
                if first + t < steps:
                    self.map[first + t] = (role - 1) * 4 + _inside(t, length)
        self.beat_steps = lengths[0] if len(set(lengths)) == 1 else beat_steps   # sixteenths in a beat
        if len(starts) > 1:            # the beat nearest the middle of the bar (the later one when two are as near)
            self.half = min(starts[1:], key=lambda st: (abs(st - steps / 2.0), -st))
        else:
            self.half = max(1, steps // 2)

    def pulse_at(self, step):
        """(first sixteenth, length) of the beat `step` falls in."""
        found = self.pulses[0]
        for pulse in self.pulses:
            if pulse[0] <= step:
                found = pulse
        return found

    def next_beat(self, step):
        """The first sixteenth of the beat after `step` (or the end of the bar)."""
        for first, _length in self.pulses:
            if first > step:
                return first
        return self.steps


def fastest_tempo(timeline, start, end):
    """The fastest tempo (quarter notes a minute) anywhere in [start, end)."""
    fastest = timeline.tempo_at_tick(start)
    for change in timeline.tempos:
        tick = timeline.position_to_tick(change.bar, change.beat)
        if start < tick < end:
            fastest = max(fastest, change.bpm)
    return fastest


def _bars(timeline, start, end):
    bars = []
    first = timeline.tick_to_bar(start)
    number = first
    index = 0
    while True:
        bar_start = max(start, timeline.bar_to_tick(number))
        bar_end = min(end, timeline.bar_to_tick(number + 1))
        if bar_start >= end:
            break
        full = timeline.ticks_per_bar(number)
        steps = max(1, full // STEP)
        beat_steps = max(1, timeline.ticks_per_beat(number) // STEP)
        signature = timeline.time_signature_at_bar(number)
        bars.append(_Bar(number, timeline.bar_to_tick(number), bar_end, steps, beat_steps, index, 0, False,
                         (signature.numerator, signature.denominator)))
        bars[-1].tempo = fastest_tempo(timeline, bar_start, bar_end)
        key = timeline.key_at_bar(number)
        bars[-1].key_notes = frozenset(theory.scale_pitch_classes(key.tonic, key.scale))
        number += 1
        index += 1
    if bars:
        bars[-1].last_in_region = True
    for bar in bars:
        bar.phrase_position = bar.index % 4
    return bars


# Styles built on eighth notes swing their eighths; the others swing their sixteenths.
EIGHTH_SWING = {("anvil", "rock"), ("anvil", "hard_rock"), ("anvil", "jazz"), ("anvil", "pop"),
                ("bellows", "eighths"), ("bellows", "roots"), ("bellows", "walking"),
                ("ember", "block"), ("ember", "pulse"), ("ember", "arpeggio"), ("ember", "comping"),
                ("spark", "pad"), ("hammer", "hard_rock"), ("hammer", "palm_eighths"), ("hammer", "arpeggio")}


# Swing feel (Russell, 9 Oct 2026: a toggle between eighth-note and sixteenth-note swing). Each style starts on its
# own feel (EIGHTH_SWING), so a region made before the setting existed plays exactly as it did.
SWING_NOTES = ("eighth", "sixteenth")
SWING_NOTE_NAMES = {"eighth": "Eighth notes", "sixteenth": "Sixteenth notes"}


def natural_swing_note(player_key, style_key):
    return "eighth" if (player_key, style_key) in EIGHTH_SWING else "sixteenth"


def swing_grid(settings):
    """2 (sixteenths are swung, in pairs of steps) or 4 (eighths are swung): the region's Swing feel, or else its
    style's own."""
    note = settings.get("swing_note")
    if note not in SWING_NOTES:
        note = natural_swing_note(settings["player"], settings["style"])
    return 4 if note == "eighth" else 2


TRIPLET_LOCK_FROM = 30       # eighth swing from here: sixteenths are played as triplets (Russell, 10 Oct 2026)


def _swing_tick(bar, step, swing, grid):
    """Where an event on sixteenth `step` is heard. Eighth swing is left out of a dotted beat (6/8, 9/8, 12/8 and the
    long beat of 7/8 are already in threes); sixteenth swing pairs sixteenths in every beat."""
    tick = bar.start + int(round(step * STEP))
    if step != int(step) or swing <= 0:
        return tick                         # rolls in 32nds and triplets are not swung
    if grid == 4 and bar.pulse_at(int(step))[1] != 4:
        return tick
    return _swung(tick, bar.start, swing, grid)


def _triplet_lock(items, bar, swing, grid, voice, stays=None):
    """Eighth swing at TRIPLET_LOCK_FROM and more: in each beat of four sixteenths a note on the "a" joins the swung
    "and" (or is left out when the same sound already plays there), so a beat holds three notes in a triplet feel
    (one, the e at a third, the and at the swing) instead of a lopsided gallop (Russell, 10 Oct 2026: with eighth
    swing "the fills are a little rough"). items: (step, ...) tuples; voice(item): what counts as the same sound.
    stays(item): True for an item that keeps its place: the silent pedal note that closes a half-open hi-hat, whose
    own swung place on the "a" is already just after the swung "and" (moved onto the "and", it closed the next
    hi-hat the moment it was struck, so that one rang wide open: the final review, 10 Oct 2026)."""
    if grid != 4 or swing < TRIPLET_LOCK_FROM:
        return items
    taken = {(int(it[0]), voice(it)) for it in items if it[0] == int(it[0])}
    kept = []
    for item in items:
        step = item[0]
        if step == int(step) and 0 <= int(step) < bar.steps and not (stays is not None and stays(item)):
            first, length = bar.pulse_at(int(step))
            if length == 4 and int(step) - first == 3:
                target = first + 2
                if (target, voice(item)) in taken:
                    continue
                taken.add((target, voice(item)))
                item = (target,) + tuple(item[1:])
        kept.append(item)
    return kept


def _swung(tick, bar_start, swing, grid=2):
    """Swing: in each pair (two sixteenths when grid is 2 steps, two eighths when it is 4) the second
    one comes later. Swing 0 is straight; about 65 is a triplet feel; 100 puts it three quarters of the
    way through the pair. Notes in between (a sixteenth inside swung eighths) move in proportion, so a
    fill never lands on top of the swung note."""
    if swing <= 0:
        return tick
    span = grid * STEP
    position = tick - bar_start
    start = position - position % span
    inside = position - start
    half = span / 2.0
    late = half + span * 0.25 * swing / 100.0           # where the second note of the pair goes
    if inside < half:
        moved = inside * late / half
    else:
        moved = late + (inside - half) * (span - late) / half
    return bar_start + start + int(round(moved))


def _velocity(base, intensity, rng, spread=8):
    """How hard a note is played: Intensity's whole job (half as hard at 0, a quarter harder at 100)."""
    scale = 0.5 + 0.75 * intensity / 100.0
    return max(1, min(127, int(round(base * scale + rng.uniform(-spread, spread)))))


# ----------------------------------------------------------------------
# drums
# ----------------------------------------------------------------------
KICK, KICK2, SNARE, SNARE2, CLAP, RIM = 36, 35, 38, 40, 39, 37
HAT, PEDAL, OPEN_HAT = 42, 44, 46
TOM_HIGH, TOM_MID, TOM_LOW, TOM_FLOOR = 50, 48, 45, 41
CRASH, CRASH2, RIDE, RIDE_BELL, CHINA, SPLASH = 49, 57, 51, 53, 52, 55
TAMBOURINE, COWBELL, SHAKER, MARACAS = 54, 56, 82, 70
CONGA_MUTE, CONGA_OPEN, CONGA_LOW, BONGO_HIGH, BONGO_LOW, CLAVES = 62, 63, 64, 60, 61, 75
FORGE_SHAKER, FORGE_IMPACT, FORGE_RISER = 54, 52, 55

# For each style: voice -> (16 probabilities for one 4/4 bar at medium intensity, velocity).
# A probability of 1 is always played (the style's backbone); "i" scales a voice's other hits with
# complexity (an "i", from before 0.9.4, now does the same: intensity only changes how hard), "c" with complexity;
# a "g" marks a row of ghost notes (a variation's own), which the snare's
# Ghost notes setting turns off with the rest.
_DRUM_STYLES = {
    "dubstep": {
        KICK: ([1, 0, 0, 0, 0, 0, 0, 0, 0, 0, .25, 0, 0, 0, .15, 0], 118, "c"),
        SNARE: ([0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0], 120, ""),
        CLAP: ([0, 0, 0, 0, 0, 0, 0, 0, .6, 0, 0, 0, 0, 0, 0, 0], 100, "i"),
        HAT: ([1, .5, 1, .5, 1, .5, 1, .5, 1, .5, 1, .5, 1, .5, 1, .5], 80, "i"),
        OPEN_HAT: ([0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, .35, 0], 85, "i"),
        FORGE_SHAKER: ([.4, .4, .4, .4, .4, .4, .4, .4, .4, .4, .4, .4, .4, .4, .4, .4], 60, "c"),
    },
    "house": {
        KICK: ([1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, .2], 115, ""),
        CLAP: ([0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0], 105, ""),
        OPEN_HAT: ([0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0], 90, ""),
        HAT: ([.7, .5, 0, .5, .7, .5, 0, .5, .7, .5, 0, .5, .7, .5, 0, .5], 65, "i"),
        FORGE_SHAKER: ([.6, .6, .6, .6, .6, .6, .6, .6, .6, .6, .6, .6, .6, .6, .6, .6], 55, "c"),
        RIM: ([0, 0, 0, .3, 0, 0, 0, 0, 0, .3, 0, 0, 0, 0, 0, .2], 70, "c"),
    },
    "trap": {
        KICK: ([1, 0, 0, .25, 0, 0, .3, .45, 0, 0, .4, 0, 0, .2, 0, 0], 118, "c"),
        CLAP: ([0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0], 112, ""),
        SNARE: ([0, 0, 0, 0, 0, 0, 0, 0, .7, 0, 0, 0, 0, 0, 0, .15], 100, "c"),
        HAT: ([1, .55, 1, .55, 1, .55, 1, .55, 1, .55, 1, .55, 1, .55, 1, .55], 82, "i"),
        OPEN_HAT: ([0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, .25, 0], 80, "i"),
    },
    "rock": {
        KICK: ([1, 0, 0, 0, 0, 0, .2, 0, 1, 0, .3, 0, 0, 0, 0, 0], 112, "c"),
        SNARE: ([0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0], 112, ""),
        HAT: ([1, .2, 1, .2, 1, .2, 1, .2, 1, .2, 1, .2, 1, .2, 1, .2], 85, "i"),
        OPEN_HAT: ([0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, .2, 0], 90, "i"),
    },
    "hard_rock": {
        KICK: ([1, 0, 0, 0, 0, 0, .5, 0, 1, 0, .6, 0, 0, 0, .2, 0], 118, "c"),
        SNARE: ([0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0], 120, ""),
        OPEN_HAT: ([.9, 0, .9, 0, .9, 0, .9, 0, .9, 0, .9, 0, .9, 0, .9, 0], 92, ""),
        HAT: ([0, .3, 0, .3, 0, .3, 0, .3, 0, .3, 0, .3, 0, .3, 0, .3], 70, "i"),
    },
    "metal": {
        KICK: ([1, .5, 1, .5, 1, .5, 1, .5, 1, .5, 1, .5, 1, .5, 1, .5], 115, "i"),
        SNARE: ([0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0], 122, ""),
        HAT: ([1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0], 88, ""),
        CHINA: ([0, 0, 0, 0, .2, 0, 0, 0, 0, 0, 0, 0, .2, 0, 0, 0], 100, "c"),
    },
    "jazz": {
        RIDE: ([1, 0, 0, 0, 1, 0, .9, 0, 1, 0, 0, 0, 1, 0, .9, 0], 82, ""),
        PEDAL: ([0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0], 70, ""),
        KICK: ([.45, 0, 0, 0, .45, 0, 0, 0, .45, 0, 0, 0, .45, 0, 0, .15], 45, "c"),
        SNARE: ([0, 0, .1, 0, 0, 0, .2, 0, 0, 0, .15, 0, 0, 0, .2, 0], 52, "c"),
    },
    "funk": {
        KICK: ([1, 0, 0, .35, 0, 0, .4, .3, 0, 0, .75, 0, 0, .25, 0, 0], 112, "c"),
        SNARE: ([0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0], 115, ""),
        HAT: ([1, .8, 1, .8, 1, .8, 1, .8, 1, .8, 1, .8, 1, .8, 1, .8], 78, "i"),
        OPEN_HAT: ([0, 0, 0, 0, 0, 0, 0, .3, 0, 0, 0, 0, 0, 0, 0, .3], 85, "c"),
    },
    "pop": {
        KICK: ([1, 0, 0, 0, 0, 0, .3, 0, 1, 0, .25, 0, 0, 0, 0, 0], 108, "c"),
        SNARE: ([0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0], 108, ""),
        HAT: ([1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0], 80, ""),
        TAMBOURINE: ([0, .4, 0, .4, .8, .4, 0, .4, 0, .4, 0, .4, .8, .4, 0, .4], 70, "i"),
    },
    "hand_percussion": {
        CONGA_MUTE: ([.8, 0, 0, 0, .8, 0, 0, 0, .8, 0, 0, 0, .8, 0, 0, 0], 80, ""),
        CONGA_OPEN: ([0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 1, 1], 95, ""),
        CONGA_LOW: ([0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, .5, 0, 0, 0, 0], 95, "c"),
        BONGO_HIGH: ([.9, .5, .9, .5, .9, .5, .9, .5, .9, .5, .9, .5, .9, .5, .9, .5], 70, "i"),
        BONGO_LOW: ([0, 0, 0, .4, 0, 0, 0, .4, 0, 0, 0, .4, 0, 0, 0, .4], 75, "c"),
        CLAVES: ([1, 0, 0, 1, 0, 0, 1, 0, 0, 0, 1, 0, 1, 0, 0, 0], 85, ""),
    },
    "shakers": {
        SHAKER: ([.9, .7, 1, .7, .9, .7, 1, .7, .9, .7, 1, .7, .9, .7, 1, .7], 70, ""),
        TAMBOURINE: ([0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0], 95, ""),
        MARACAS: ([0, .5, 0, .5, 0, .5, 0, .5, 0, .5, 0, .5, 0, .5, 0, .5], 60, "i"),
        COWBELL: ([.3, 0, 0, 0, 0, 0, 0, 0, .3, 0, 0, 0, 0, 0, 0, 0], 70, "c"),
    },
}
_FORGE_STYLES = {"dubstep", "house", "trap"}
_ACCENT_STEPS = {0: 1.0, 8: 0.9, 4: 0.85, 12: 0.85}


# where a hit came from, so the pieces' settings know what to change (ROW_GHOST: a ghost-note row of a
# variation's own table, which the table plays like the rest of its rows)
GROOVE, GHOST, ROW_GHOST, ROLL, BLAST, FILL, ACCENT, CHORD_KICK, FOLLOWED, HAND = (
    "groove", "ghost", "row ghost", "roll", "blast", "fill", "accent", "chord", "follow", "hand")


def _table_hits(bar, table, settings, rng, complexity=None):
    """The hits a drum table plays in one bar: [(step, note, velocity, GROOVE or ROW_GHOST)]."""
    complexity = settings["complexity"] / 100.0 if complexity is None else complexity
    hits = []
    for note, (pattern, velocity, scaled) in table.items():
        origin = ROW_GHOST if "g" in scaled else GROOVE
        scaled = scaled.replace("g", "")
        for step in range(bar.steps):
            place = bar.map[step]            # its place in the style's 4/4 groove (in 4/4, the step itself)
            p = pattern[place]
            if p <= 0:
                continue
            if p >= 1.0:
                pass                    # the backbone of the style: always played
            elif scaled == "i":         # once grew with intensity; now with complexity, as gently as it did
                p = p * (0.35 + 1.1 * complexity)
            elif scaled == "c":
                p = p * (0.25 + 1.3 * complexity)
            if p < 1.0 and rng.random() >= p:
                continue
            accent = _ACCENT_STEPS.get(place, 0.82 if place % 2 == 0 else 0.7)
            hits.append((step, note, _velocity(velocity * accent, settings["intensity"], rng), origin))
    return hits


def _piece_density(bar, hits, rows, busy, rng, intensity, kick=False, soft=False):
    """One piece's own Complexity, 0 to 100 (Russell, 10 Oct 2026), on the hits its rows play in a bar. 50 leaves
    them; lower leaves out the sixteenths first, then the in-between eighths, down to the beats; higher adds notes
    where the piece rests, the in-between eighths first, then some sixteenths, never all of them (a kick adds fewer),
    so even at 100 a drummer could play it.
    soft: rules 9, the snare (0.9.13; Russell, 10 Nov 2026, of the breakdown: "it still keeps the halftime feel, it
    just needs to be more complex"): the notes it adds are between the beats only and a good deal softer than the
    backbeat, as a drummer fills in around it. Until then the Snare's own Complexity at 100 put a snare as loud as
    the backbeat on nearly every eighth note, the other beats too, so no backbeat was left to hear."""
    amount = (busy - 50) / 50.0
    if amount == 0 or not rows:
        return hits

    def place_of(step):
        return bar.map[step] if 0 <= step < len(bar.map) else step

    if amount < 0:
        kept = []
        for hit in hits:
            step = hit[0]
            if step != int(step):
                continue                                   # a flam or roll note between steps goes first
            place = place_of(int(step))
            if place % 4 == 0:
                drop = 0.0                                 # the beats stay
            elif place % 2 == 1:
                drop = min(1.0, -amount * 1.6)             # sixteenths
            else:
                drop = max(0.0, -amount * 1.6 - 0.6)       # the in-between eighths, only near 0
            if drop <= 0 or rng.random() >= drop:
                kept.append(hit)
        return kept
    note, (pattern, velocity, _scaled) = max(rows.items(), key=lambda item: sum(item[1][0]))
    if max(pattern) <= 0:
        return hits
    taken = {int(h[0]) for h in hits}
    added = []
    for step in range(bar.steps):
        if step in taken:
            continue
        place = place_of(step)
        if soft and place % 4 == 0:
            continue                                       # (the beats are the backbeat's: none added there)
        if place % 2 == 0:
            chance = amount * (0.6 if kick else 0.9)
        else:
            chance = max(0.0, amount - (0.5 if kick else 0.35)) * (0.4 if kick else 0.7)
        if chance > 0 and rng.random() < chance:
            accent = (0.82 if place % 2 == 0 else 0.7) * (SOFTER_THAN_THE_BACKBEAT if soft else 1.0)
            added.append((step, note, _velocity(velocity * accent, intensity, rng, 4 if soft else 8), GROOVE))
    return hits + added


BUSIER_RAMP = 0.2            # rules 9: a note a groove adds comes in over this much of the Complexity slider
SOFTER_THAN_THE_BACKBEAT = 0.55     # rules 9: how loud the notes the Snare's own Complexity adds are, against it


def _busier_hits(bar, extras, settings, complexity=None):
    """Rules 9 (0.9.13; Russell, 10 Nov 2026): the notes a groove adds as Complexity rises (player_variations.BUSIER;
    extras: its entries for the voices wanted). Until then the grooves whose kick and snare are all fixed steps
    (metal's thrash, breakdown and blast beat, hard rock's pushed and gallop, rock's driving sixteenths, funk's
    linear groove, Latin jazz) played the same at every Complexity. Each note has a Complexity where it starts to
    come in; from BUSIER_RAMP above that it always plays, and in between it plays in some bars. The choice for each
    step is made once for the performance (_steady_seed), so raising Complexity only ever adds notes.
    Returns [(step, note, velocity, GROOVE or ROW_GHOST)]."""
    complexity = settings["complexity"] / 100.0 if complexity is None else complexity
    hits = []
    for voice, velocity, places, marks in extras:
        rng = random.Random(_steady_seed(settings, ["busier", voice, bar.index]))
        for step in range(bar.steps):
            draw, wobble = rng.random(), rng.uniform(-8, 8)        # (drawn for every step: see above)
            place = bar.map[step]
            entry = places.get(place)
            if entry is None:
                continue
            # (its own loudness against the row's, held closer to it than the rows' notes are, so a note meant to be
            # softer than the backbeat always is; else the step's accent, as the rows are played, _table_hits)
            if isinstance(entry, tuple):
                start, loud, wobble = entry[0], entry[1], wobble / 2.0
            else:
                start, loud = entry, _ACCENT_STEPS.get(place, 0.82 if place % 2 == 0 else 0.7)
            if complexity <= start or draw >= (complexity - start) / BUSIER_RAMP:
                continue
            scale = 0.5 + 0.75 * settings["intensity"] / 100.0         # (as _velocity plays it)
            hits.append((step, voice, max(1, min(127, int(round(velocity * loud * scale + wobble)))),
                         ROW_GHOST if "g" in marks else GROOVE))
    return hits


def _linear_gives_way(hits, added):
    """Rules 9, a linear groove (LINEAR): a note the groove adds takes the hi-hat's place on its step, so still no
    two of the kit play at the same moment."""
    steps = {h[0] for h in added}
    return [h for h in hits if not (h[1] in (HAT, OPEN_HAT) and h[3] == GROOVE and h[0] in steps)]


# Rules 3: variations where no two of the kit play at the same moment (a linear groove): ghost notes and the
# performance's extra kicks go only where nothing else plays (the review, 23 Oct 2026)
LINEAR = {("funk", 2)}


def _linear(settings):
    return rules_3(settings) and (settings["style"], settings.get("variation", 1)) in LINEAR


def _drum_bar(bar, style_key, table, settings, rng):
    """One bar of the style's groove (table: the chosen variation's), with the style's own touches."""
    complexity = settings["complexity"] / 100.0
    hits = _table_hits(bar, table, settings, rng)
    rules3 = rules_3(settings)
    if rules_9(settings):                   # what this groove adds as Complexity rises (pv.BUSIER)
        added = _busier_hits(bar, pv.busier(style_key, settings.get("variation", 1)), settings)
        if added and _linear(settings):
            hits = _linear_gives_way(hits, added)
        hits += added
    # rules 3: no ghost note where the snare (or the rim) already plays, so the soft rim click is never struck with a
    # snare at once, and in a linear groove none where anything plays
    taken = {int(h[0]) for h in hits if h[1] in (SNARE, SNARE2, RIM) or _linear(settings)} if rules3 else set()
    # ghost notes on the snare grow with complexity (not in electronic styles)
    if style_key in ("funk", "rock", "pop", "hard_rock", "jazz"):
        for step in range(bar.steps):
            if bar.map[step] % 4 in (1, 3) and rng.random() < 0.18 * complexity:
                velocity = _velocity(34, settings["intensity"] if new_rules(settings) else 50, rng, 6)
                if step not in taken:
                    hits.append((step, SNARE, velocity, GHOST))
    # hi-hat rolls in trap: 32nd notes or triplets just before the clap and at the bar's end
    if style_key == "trap" and rng.random() < 0.25 + 0.6 * complexity:
        where = rng.choice([6, 14]) if bar.steps >= 16 else max(0, bar.steps - 2)
        kind = rng.choice(["32nds", "triplets"])
        hits = [h for h in hits if not (h[1] == HAT and where <= h[0] < where + 2)]
        count = 4 if kind == "32nds" else 3
        for k in range(count):
            hits.append((where + k * 2.0 / count, HAT, _velocity(70 + 6 * k, settings["intensity"], rng), ROLL))
    # metal: a blast of eighth-note snares at the very top of the complexity range (it was intensity before 0.9.4);
    # rules 3: not in a variation with a snare part of its own (the thrash and breakdown grooves became blast beats)
    if style_key == "metal" and complexity > 0.85 and not (rules3 and SNARE in pv.drum_overrides(
            style_key, settings.get("variation", 1))):
        hits = [h for h in hits if h[1] != SNARE] + [(s, SNARE, _velocity(100, settings["intensity"], rng), BLAST)
                                                     for s in range(0, bar.steps, 2)]
    return hits


HAT_BUILD_STYLES = ("rock", "hard_rock", "metal", "funk", "pop", "house", "trap", "dubstep")
# Russell (10 Oct 2026): the hi-hat builds only into a louder region (Intensity 50 going to 100, say), opening
# gradually over the last two bars; never in ordinary fills, and never at Intensity 100 (nothing to build to)
BUILD_RISE = 20             # the next region at least this much louder (Intensity) makes the hi-hat build into it
BUILD_BARS = 2              # how many bars that build takes
BUILD_HALF_FROM = 0.4       # how far through a build the hi-hat starts to open (half open: the foot closes it again)
BUILD_OPEN_FROM = 0.8       # and is played wide open, into the crash


def _build_hits(places, intensity, rng):
    """A hi-hat build: places is [(step, how far through the build from 0 to 1, steps to the next hit)]. Harder and
    harder; closed, then half open (played open a little softer, the foot closing it again halfway to the next hit),
    then wide open on the last hits."""
    out = []
    for step, through, gap in places:
        velocity = _velocity(45 + 80 * through, intensity, rng, 4)
        if through < BUILD_HALF_FROM:
            out.append((step, HAT, velocity, FILL))
        elif through < BUILD_OPEN_FROM:
            out.append((step, OPEN_HAT, max(1, int(velocity * 0.85)), FILL))
            closes = step + gap / 2.0
            out.append((int(closes) if closes == int(closes) else closes, PEDAL, 1, CHOKE))
        else:
            out.append((step, OPEN_HAT, velocity, FILL))
    return out
# how this performance accents its hi-hat: a loudness for each place in the beat (beat, sixteenth, eighth, sixteenth)
HAT_ACCENTS = ((1.0, 1.0, 1.0, 1.0), (1.0, 0.8, 0.9, 0.8), (0.85, 0.8, 1.0, 0.8), (1.0, 0.75, 0.75, 0.75),
               (0.9, 0.85, 0.95, 0.85))


def drum_intensity(intensity):
    """The Intensity the drums' notes are played at (Russell, 10 Oct 2026: "intensity 40 is what I feel like is at
    100%"): 100 now plays as hard as 40 did, and lower is softer (at 0 a little softer than before). What Intensity
    decides besides loudness (the rim click below 20, the hi-hat opening from 70) still uses the number set."""
    return (0.4 * intensity - 10.0) / 0.75


# Fill amount places fills on a count of bars from where the region starts, the same for every player (Russell,
# 21 Oct 2026: "if fill amount is 50% and the section is eight bars long there would be a fill on the 4th bar and then
# a fill on the 8th bar"; he chose these steps). Fill complexity decides only how big each fill is, and Reforge only
# their shapes, never where they are. Until then Fill amount was a chance, so a fill at 50 might or might not come.
FILL_STEPS = ((100, 1), (70, 2), (40, 4), (1, 8))      # (from this Fill amount, a fill every this many bars)


def fill_every(amount):
    """Every how many bars a fill comes at a Fill amount (0 to 100), or None for no fills."""
    for lowest, every in FILL_STEPS:
        if amount >= lowest:
            return every
    return None


def fill_chance(bar, amount):
    """1 when this bar has a fill at a Fill amount (0 to 1), else 0: every 8th bar from 1, every 4th from 40, every
    2nd from 70, every bar at 100 (counted from the region's first bar)."""
    every = fill_every(int(round(amount * 100)))
    return 1.0 if every and (bar.index + 1) % every == 0 else 0.0


def _fill_start(bar, size, rng, rules3=False):
    """Where a fill starts, by Fill complexity (0 to 1): a beat's pickup when small, half the bar in the middle (as
    fills always were), up to the whole bar when big. Rules 3 (the review, 23 Oct 2026): always on a beat (in 7/8 the
    middle of the bar is a sixteenth off one), and in the part of the bar the region plays (a region ending partway
    through a bar lost its last fill)."""
    first, second = rng.random(), rng.random()
    if rules3:
        top = _played_steps(bar)
        last = max(start for start, _length in bar.pulses if start < top)
        if size < 0.25:
            start = last
        elif size <= 0.6:
            start = _beat_nearest(bar, top / 2.0, top)
            if second < 0.4:
                start = max(start, _beat_nearest(bar, top * 3 / 4.0, top))
        else:
            start = 0 if first < (size - 0.6) / 0.4 else _beat_nearest(bar, top / 2.0, top)
        return max(0, min(top - 1, start))
    if size < 0.25:
        start = bar.steps - (bar.pulses[-1][1] if bar.pulses else 4)
    elif size <= 0.6:
        start = bar.steps // 2 + (bar.steps // 4 if second < 0.4 else 0)
    else:
        start = 0 if first < (size - 0.6) / 0.4 else bar.steps // 2
    return max(0, min(bar.steps - 2, start))


NO_FILL_STYLES = {("spark", "pad")}     # a simple held pad has no runs into the next bar


def has_fills(settings):
    """True if this player and style play fills (every one but a simple pad)."""
    return (settings.get("player"), settings.get("style")) not in NO_FILL_STYLES


def _melodic_fill_chance(bar, amount):
    """Fill amount for bass, keys, synth and guitar: the same count of bars as the drummer's (fill_chance)."""
    return fill_chance(bar, amount)


def _performance_touches(bar, hits, accents, pickups, rng, intensity, linear=False):
    """A performance's own small habits (each Reforge picks new ones): how it accents the hi-hat, and an extra kick
    just before a beat now and then (linear: a linear groove, rules 3: only where nothing else plays)."""
    out = []
    taken = {(int(h[0]), h[1]) for h in hits}
    busy = {int(h[0]) for h in hits} if linear else set()
    for h in hits:
        if h[1] == HAT and h[3] == GROOVE and h[0] == int(h[0]):
            place = bar.map[int(h[0])] if int(h[0]) < len(bar.map) else int(h[0])
            loud = accents[place % 4]
            out.append((h[0], h[1], max(1, int(round(h[2] * loud))), h[3]))
        else:
            out.append(h)
    if pickups:
        for step in range(1, bar.steps):
            place = bar.map[step] if step < len(bar.map) else step
            if place % 4 == 3 and (step, KICK) not in taken and rng.random() < pickups and step not in busy:
                out.append((step, KICK, _velocity(78, intensity, rng), GROOVE))
    return out


def _drum_fill(bar, style_key, settings, rng, start_step):
    """A fill from `start_step` to the end of the bar. Fill complexity (0 to 1) makes it fuller; each performance
    picks one of many shapes (more since 10 Oct 2026, Russell: "near infinite for regenerations")."""
    steps = list(range(start_step, bar.steps))
    intensity = settings["intensity"]
    size = settings.get("fill_complexity", 50) / 100.0
    hits = []
    if style_key in ("dubstep", "trap", "house"):
        kind = rng.choice(["snare roll", "snare roll", "triplet roll", "stutter", "clap roll"])
    elif style_key in ("hand_percussion", "shakers"):
        kind = "congas"
    elif style_key == "jazz":
        kind = rng.choice(["snare comp", "toms", "snare comp"])
    else:
        kind = rng.choice(["toms", "snare and toms", "snare roll", "toms up", "flams", "kick and snare", "alternating"])
    toms = [TOM_HIGH, TOM_MID, TOM_LOW, TOM_FLOOR]
    if kind in ("snare roll", "clap roll"):
        sound = CLAP if (style_key == "house" or kind == "clap roll") else SNARE
        doubles = 4 if size <= 0.6 else 8
        for i, step in enumerate(steps):
            hits.append((step, sound, _velocity(60 + 50 * i / max(1, len(steps)), intensity, rng)))
            if len(steps) - i <= doubles and rng.random() < size:
                hits.append((step + 0.5, sound, _velocity(70 + 40 * i / max(1, len(steps)), intensity, rng)))
    elif kind == "triplet roll":
        count = len(steps) * 3 // 4 or 1
        for i in range(count * 2):
            hits.append((start_step + i * len(steps) / float(count * 2), SNARE, _velocity(65 + 40 * i / (2 * count),
                                                                                         intensity, rng)))
    elif kind == "stutter":                  # eighths, then sixteenths, then thirty-seconds, rising
        third = max(1, len(steps) // 3)
        for i, step in enumerate(steps):
            rise = i / float(max(1, len(steps)))
            if i < third and i % 2:
                continue
            hits.append((step, SNARE, _velocity(60 + 55 * rise, intensity, rng)))
            if i >= 2 * third and rng.random() < 0.5 + size / 2:
                hits.append((step + 0.5, SNARE, _velocity(65 + 55 * rise, intensity, rng)))
    elif kind == "congas":
        drums = [CONGA_OPEN, CONGA_MUTE, CONGA_LOW, BONGO_HIGH, BONGO_LOW]
        for step in steps:
            if rng.random() < 0.6 + 0.4 * size or step == steps[-1]:
                hits.append((step, rng.choice(drums), _velocity(90, intensity, rng)))
    elif kind == "snare comp":
        for step in steps:
            if rng.random() < size:
                hits.append((step, SNARE, _velocity(70, intensity, rng)))
    elif kind == "flams":                    # a soft grace note just before each hit
        for i, step in enumerate(steps):
            if i % 2 and rng.random() > size:
                continue
            note = SNARE if i < len(steps) // 2 else toms[min(3, int(i * 4 / max(1, len(steps))))]
            hits.append((step - 0.25 if step > 0 else step, note, _velocity(50, intensity, rng)))
            hits.append((step, note, _velocity(100, intensity, rng)))
    elif kind == "kick and snare":           # unison hits that climb
        for i, step in enumerate(steps):
            if i % 2 and rng.random() > size:
                continue
            loud = 75 + 45 * i / max(1, len(steps))
            hits.append((step, SNARE, _velocity(loud, intensity, rng)))
            hits.append((step, KICK, _velocity(loud, intensity, rng)))
    elif kind == "alternating":              # snare and a tom in turn, the tom moving down
        for i, step in enumerate(steps):
            if rng.random() > 0.55 + 0.6 * size and step != steps[-1]:
                continue
            note = SNARE if i % 2 == 0 else toms[min(3, int(i * 4 / max(1, len(steps))))]
            hits.append((step, note, _velocity(90, intensity, rng)))
    else:
        order = list(reversed(toms)) if kind == "toms up" else toms
        for i, step in enumerate(steps):
            if kind == "snare and toms" and i < len(steps) // 2:
                note = SNARE
            else:
                note = order[min(len(order) - 1, int(i * len(order) / max(1, len(steps))))]
            if rng.random() < 0.55 + 0.6 * size or step == steps[-1]:
                hits.append((step, note, _velocity(95, intensity, rng)))
    if kind not in ("congas", "snare comp", "kick and snare") and style_key in ("rock", "hard_rock", "metal") \
            and steps:
        hits.append((steps[-1], KICK, _velocity(110, intensity, rng)))
    return hits


# Rules 8 (0.9.12; Russell, 10 Nov 2026: "the fills sound a little bit rough in certain spots"; his answers: the
# drummer's fills stumble or miss hits, their fast notes are messy, "fix what you find"). Until then a fill left each
# sixteenth out by chance (at Fill complexity 50, about one in seven), the beat it started on too, so a fill could
# come in late on the "e" of a beat with the backbeat gone, or skip a beat in its middle; its flams could come on
# every sixteenth, which no drummer can play, each with a grace note a fixed part of a sixteenth before (wide at slow
# tempos, and nowhere near its stroke once the stroke was swung); and its thirty-second notes were doubled hits
# scattered one by one. Now a fill is a rhythm first, made beat by beat (_fill_rhythm): every beat of it is struck,
# and Fill complexity decides how full each beat is (the beat alone, eighth notes, three notes, sixteenths), fuller
# towards the end. The same kinds of fill as before are played on that rhythm.
FLAM_MS = 28.0                   # a flam's grace note is struck this long before its stroke, at every tempo
FLAMS_ON_EIGHTHS_UP_TO = 150     # beats a minute: faster than this a drummer flams the beats only
RUFF_UP_TO = 140                 # beats a minute: faster than this a drummer's fill has no thirty-second notes
FILL_SIXTEENTHS_UP_TO = 200      # beats a minute: faster than this it has no beat of four sixteenths either
FILL_LEAN = {"metal": 0.15, "hard_rock": 0.05, "pop": -0.05}     # how much fuller (or sparser) a style's fills are


def _cell(length, level, pick, triplets=False):
    """Rules 8: the sixteenths of a beat `length` sixteenths long that a fill strikes. level 0: the beat alone;
    1: its eighth notes; 2: three notes in a beat of four (an eighth and two sixteenths, or two sixteenths and an
    eighth, by `pick`, 0 to 1), in a longer beat its eighth notes and the sixteenth before the next beat; 3: every
    sixteenth. triplets: the triplet feel of eighth swing (_triplet_lock), where a beat of four holds three notes:
    levels 2 and 3 are that triplet."""
    if level <= 0 or length <= 1:
        return [0]
    eighths = list(range(0, length, 2))
    if level == 1:
        return eighths
    if triplets and length == 4:
        return [0, 1, 2]
    if level == 2 and length > 2:
        if length == 4:
            return [0, 2, 3] if pick < 0.6 else [0, 1, 2]
        return sorted(set(eighths + [max(o for o in range(1, length, 2))]))
    return list(range(length))


def _fill_rhythm(bar, start, size, rng, lean=0.0, most=3, triplets=False):
    """Rules 8: the rhythm of a fill from sixteenth `start` to the end of the bar, beat by beat: [(step, how far
    through the fill it is from 0 to 1, where in its beat: 0 on the beat, 2 on an eighth note, 1 on a sixteenth
    between)]. The first sixteenth of every beat is struck, so a fill starts where it starts and never loses a
    beat. How full a beat is (_cell) grows with Fill complexity (size, 0 to 1), with how far through the fill the
    beat is, and with the style (lean); the last beat has its eighth notes at least, so the fill leads into the next
    bar. most: the fullest a beat may be (flams, fast tempos)."""
    top = bar.steps
    beats = []
    for first, length in bar.pulses:
        low, high = max(first, start), min(first + length, top)
        if low < high:
            beats.append((low, high - low))
    if not beats:
        beats = [(start, max(1, top - start))]
    # each fill a little fuller or sparser than the last; not at Fill complexity 0 or 100, the sparsest and the fullest
    sway = rng.uniform(-0.1, 0.1) * (1.0 - abs(2.0 * size - 1.0))
    span = float(max(1, top - start))
    rhythm = []
    for k, (first, length) in enumerate(beats):
        drive = 0.75 * size + 0.35 * (k + 1) / float(len(beats)) + lean + sway
        level = 0 if drive < 0.3 else (1 if drive < 0.55 else (2 if drive < 0.8 else 3))
        if k == len(beats) - 1:
            level = max(level, 1)
        pick = rng.random()                     # (drawn for every beat, so the beats after it stay as they are)
        for offset in _cell(length, min(level, most), pick, triplets):
            rhythm.append((first + offset, (first + offset - start) / span,
                           0 if offset == 0 else (2 if offset % 2 == 0 else 1)))
    return rhythm


def _drum_fill_8(bar, style_key, settings, rng, start_step):
    """Rules 8: a fill from `start_step` to the end of the bar (see above). Fill complexity (0 to 1) makes it fuller;
    each performance picks one of the kinds, chosen as before (_drum_fill), so a region keeps each fill's kind when it
    moves to these rules. A drummer's fill (not a drum machine's) keeps to what two hands can play at the bar's
    tempo: flams on the beats and, up to FLAMS_ON_EIGHTHS_UP_TO, the eighth notes, never a sixteenth apart, each
    grace note FLAM_MS before its stroke; thirty-second notes only in a snare roll, as a ruff into the next bar (its
    last two sixteenths from Fill complexity 60, its last beat from 85), up to RUFF_UP_TO. The hits are louder on the
    beats and grow a little through the fill, with less left to chance than before, so a run sounds even."""
    steps = list(range(start_step, bar.steps))
    if not steps:
        return []
    intensity = settings["intensity"]
    size = settings.get("fill_complexity", 50) / 100.0
    tempo = bar.tempo or 120.0
    live = style_key in LIVE_DRUMMER_STYLES
    triplets = swing_grid(settings) == 4 and settings["swing"] >= TRIPLET_LOCK_FROM
    span = float(len(steps))
    hits = []
    if style_key in ("dubstep", "trap", "house"):
        kind = rng.choice(["snare roll", "snare roll", "triplet roll", "stutter", "clap roll"])
    elif style_key in ("hand_percussion", "shakers"):
        kind = "congas"
    elif style_key == "jazz":
        kind = rng.choice(["snare comp", "toms", "snare comp"])
    else:
        kind = rng.choice(["toms", "snare and toms", "snare roll", "toms up", "flams", "kick and snare", "alternating"])
    toms = [TOM_HIGH, TOM_MID, TOM_LOW, TOM_FLOOR]

    def hit(step, note, loud, spread=3):
        hits.append((step, note, _velocity(loud, intensity, rng, spread)))

    # the drum machines' rolls: every sixteenth, as before; the doubled hits are the roll's last steps, in a row
    if kind in ("snare roll", "clap roll") and not live:
        sound = CLAP if (style_key == "house" or kind == "clap roll") else SNARE
        doubled = int(round(size * (4 if size <= 0.6 else 8)))
        for i, step in enumerate(steps):
            rise = i / span
            hit(step, sound, 60 + 50 * rise, 4)
            if len(steps) - i <= doubled:
                hit(step + 0.5, sound, 70 + 40 * rise, 4)
        return hits
    if kind == "triplet roll":
        count = len(steps) * 3 // 4 or 1
        for i in range(count * 2):
            hit(start_step + i * len(steps) / float(count * 2), SNARE, 65 + 40 * i / (2.0 * count), 4)
        return hits
    if kind == "stutter":                    # eighths, then sixteenths, then thirty-seconds, rising
        third = max(1, len(steps) // 3)
        doubled = int(round((0.5 + size / 2.0) * third))
        for i, step in enumerate(steps):
            rise = i / span
            if i < third and i % 2:
                continue
            hit(step, SNARE, 60 + 55 * rise, 4)
            if len(steps) - i <= doubled:
                hit(step + 0.5, SNARE, 65 + 55 * rise, 4)
        return hits
    if kind == "snare comp":                 # jazz comping: syncopated by nature, as before
        for step in steps:
            if rng.random() < size:
                hit(step, SNARE, 70, 8)
        return hits
    most = 2 if live and tempo > FILL_SIXTEENTHS_UP_TO else 3
    if kind == "flams":
        most = 1                             # a flam takes both hands: on the eighth notes at most
    rhythm = _fill_rhythm(bar, start_step, size, rng, FILL_LEAN.get(style_key, 0.0), most, triplets)
    if kind == "congas":
        drums = [CONGA_OPEN, CONGA_MUTE, CONGA_LOW, BONGO_HIGH, BONGO_LOW]
        for step, _through, place in rhythm:
            hit(step, rng.choice(drums), 92 if place == 0 else 86, 5)
        return hits
    for k, (step, through, place) in enumerate(rhythm):
        accent = 1.0 if place == 0 else (0.92 if place == 2 else 0.85)
        swell = 0.9 + 0.18 * through             # a little louder as it goes
        if kind == "snare roll":
            hit(step, SNARE, (62 + 48 * through) * (1.0 if place == 0 else 0.94))
        elif kind == "kick and snare":           # unison hits that climb
            loud = 78 + 42 * through
            hit(step, SNARE, loud)
            hit(step, KICK, loud)
        elif kind == "flams":                    # a soft grace note just before the stroke
            note = SNARE if through < 0.5 else toms[min(3, int(through * 4))]
            loud = 100 * (0.92 + 0.12 * through)
            if step > 0 and (place == 0 or tempo <= FLAMS_ON_EIGHTHS_UP_TO):
                gap = max(0.1, min(0.4, FLAM_MS / 1000.0 * tempo / 60.0 * PPQ / STEP))      # in sixteenths
                hit(step - gap, note, loud * 0.45)
            hit(step, note, loud)
        elif kind == "alternating":              # snare and a tom in turn, the tom moving down
            hit(step, SNARE if k % 2 == 0 else toms[min(3, int(through * 4))], 94 * accent * swell)
        else:
            order = list(reversed(toms)) if kind == "toms up" else toms
            note = SNARE if kind == "snare and toms" and through < 0.5 else order[min(3, int(through * 4))]
            hit(step, note, 96 * accent * swell)
    if kind == "snare roll" and live and not triplets and tempo <= RUFF_UP_TO and size >= 0.6:
        # a ruff into the next bar: the roll's last sixteenths in thirty-second notes, every one of them struck
        struck = {step for step, _through, _place in rhythm}
        for step in range(max(start_step, bar.steps - (4 if size >= 0.85 else 2)), bar.steps):
            loud = 62 + 48 * (step - start_step) / span
            if step not in struck:
                hit(step, SNARE, loud * 0.94)
            hit(step + 0.5, SNARE, loud * 0.9)
    if style_key in ("rock", "hard_rock", "metal") and kind != "kick and snare" and hits:
        # the kick lands with the fill's last stroke (it was always on the bar's last sixteenth, struck or not)
        last = max(int(h[0]) for h in hits if h[0] == int(h[0]))
        hits.append((last, KICK, _velocity(110, intensity, rng)))
    return hits


# Rules 9 (0.9.13; Russell, 10 Nov 2026: "in metal, hard rock, whatever, especially in the metal and hard rock, the
# drummers, you need to have some flams for the fills ... at the end of certain bars for certain performances the
# drummer hits the snare with both hands, and then right after that, they hit the bass drum and then the crash ...
# stop breaks, where at the end of certain bars, especially on the very last bar of the section, the drummer could
# hit the snare and tom at the same time, and then crash cymbal after that on the next bar"; "if I set the fill
# complexity to 100% on the drums, it needs to have more snare, it needs to have more tom. Even though the fills are
# bigger, a lot of them are just tom runs ... You have to look at an actual drummer and see how they play"; "some
# fills have the China cymbal still crashing on the offbeats depending on where the drummer's hands are").
# Until then one fill in seven of a rock, hard rock or metal drummer had flams, two in seven were the toms alone
# from top to bottom (at Fill complexity 100, 15 of 40 metal fills), none had a cymbal in it, and under every fill
# the groove's own kick went on. Now the rock, hard rock, metal, funk and pop drummers' fills are orchestrated the
# ways drummers build them (the rhythm is still _fill_rhythm's, every beat struck):
# - the snare and the toms together: the snare first and then down the toms ("around"), two strokes on the snare and
#   two on a tom ("pairs"), a snare accent leading three strokes on a tom ("anchor"), three on the snare and one on a
#   tom ("tail"), the two in turn ("turns"), or a shape chosen beat by beat ("mixed"). The toms alone only as a short
#   fill (up to two beats, below Fill complexity 75);
# - both hands together on the snare and a tom, with the kick between ("both hands");
# - the hands and the feet in turn, two strokes of each (one kick where the drummer has one pedal; "hand and foot");
# - flams on the snare with the kick after each ("flams"), and a flam on the first stroke of other fills now and then;
# - a stop break ("stop"): the groove stops, its kick too, for big hits with silence between them, both hands on the
#   snare and the floor tom, the last beat a flam and the kick (or both hands twice), and the crash lands on the next
#   bar; three times as likely in the last bar of a section or of the region;
# - the cymbal kept going ("cymbals"): one hand plays the snare on the beats and the other the china or crash on the
#   offbeats with the kick, and in a groove that keeps time on a crash or china the free hand does the same in the
#   flam and both-hands fills half the time.
# Jazz, the drum machines and the hand percussion play their fills as before (_drum_fill_8).
FILL_KINDS_9 = {
    "metal": {"around": 3, "pairs": 3, "anchor": 3, "tail": 2, "turns": 2, "mixed": 3, "both hands": 3,
              "hand and foot": 4, "flams": 4, "stop": 3, "snare roll": 2, "cymbals": 3, "toms": 2,
              "kick and snare": 1},
    "hard_rock": {"around": 3, "pairs": 3, "anchor": 3, "tail": 2, "turns": 2, "mixed": 3, "both hands": 3,
                  "hand and foot": 2, "flams": 4, "stop": 3, "snare roll": 2, "cymbals": 2, "toms": 2,
                  "kick and snare": 1},
    "rock": {"around": 3, "pairs": 2, "anchor": 3, "tail": 2, "turns": 2, "mixed": 2, "both hands": 1,
             "hand and foot": 1, "flams": 2, "stop": 2, "snare roll": 2, "cymbals": 1, "toms": 2,
             "kick and snare": 1},
    "funk": {"around": 2, "pairs": 2, "anchor": 3, "tail": 2, "turns": 2, "mixed": 2, "hand and foot": 2,
             "flams": 1, "stop": 1, "snare roll": 2, "toms": 1, "kick and snare": 1},
    "pop": {"around": 3, "pairs": 2, "anchor": 2, "tail": 2, "turns": 1, "mixed": 1, "flams": 1, "stop": 1,
            "snare roll": 2, "toms": 2, "kick and snare": 1},
}
FILL_SHAPES = {"pairs": "SSTT", "anchor": "STTT", "tail": "SSST", "turns": "STST"}     # one beat: snare or a tom
FILL_OWN_FEET = ("both hands", "hand and foot", "flams", "stop", "cymbals", "kick and snare")   # they play the kick
FIRST_FLAM = {"metal": 0.45, "hard_rock": 0.45, "rock": 0.25, "funk": 0.1, "pop": 0.1}   # a flam opens other fills
STOP_AT_SECTION_END = 3.0        # how much likelier a stop break is in the last bar of a section or of the region
TOM_RUN_BELOW = 0.75             # Fill complexity (0 to 1) from which no fill is the toms alone
KICK_DOUBLES_UP_TO = {"metal": None, "hard_rock": 150, "rock": 120, "funk": 110, "pop": 110}


def _kick_doubles(style_key, tempo):
    """Whether this style's drummer plays two kicks a sixteenth apart in a fill at this tempo: the metal drummer has
    two pedals; the others one, which doubles only up to KICK_DOUBLES_UP_TO beats a minute."""
    limit = KICK_DOUBLES_UP_TO.get(style_key, 110)
    return limit is None or tempo <= limit


def fill_cymbal(rows):
    """Rules 9: (the cymbal a fill plays with the free hand, whether the groove keeps time on it), from the rows the
    Crash cymbals play in the groove ({voice: (16 chances, ...)}): the china where the groove has one, else the
    crash; it keeps time where one of them has a hit on every beat (metal's thrash and breakdown, or a Pattern of
    your own)."""
    keeper = next((voice for voice in (CHINA, CRASH, CRASH2, SPLASH)
                   if voice in rows and all(rows[voice][0][place] >= 1.0 for place in range(0, 16, 4))), None)
    if keeper is not None:
        return keeper, True
    return (CHINA if CHINA in rows else CRASH), False


def _drum_fill_9(bar, style_key, settings, rng, start_step, ends_section=False, cymbal=CRASH, keeps_time=False):
    """Rules 9: a fill from `start_step` to the end of the bar (see above). Returns (the hits [(step, note,
    velocity)], whether the fill plays the kick itself, so the groove's own kick stops where it starts).
    ends_section: the bar is the last of a section or of the region. cymbal, keeps_time: fill_cymbal."""
    weights = FILL_KINDS_9.get(style_key)
    if weights is None:
        return _drum_fill_8(bar, style_key, settings, rng, start_step), False
    if start_step >= bar.steps:
        return [], False
    intensity = settings["intensity"]
    size = settings.get("fill_complexity", 50) / 100.0
    tempo = bar.tempo or 120.0
    triplets = swing_grid(settings) == 4 and settings["swing"] >= TRIPLET_LOCK_FROM
    doubles = _kick_doubles(style_key, tempo) and not triplets
    lean = FILL_LEAN.get(style_key, 0.0)
    span = float(bar.steps - start_step)
    beats = [(max(first, start_step), min(first + length, bar.steps) - max(first, start_step))
             for first, length in bar.pulses if max(first, start_step) < min(first + length, bar.steps)]
    if not beats:
        beats = [(start_step, bar.steps - start_step)]
    weights = dict(weights)
    if len(beats) > 2 or size >= TOM_RUN_BELOW:
        weights.pop("toms", None)
    if ends_section:
        weights["stop"] = weights.get("stop", 0) * STOP_AT_SECTION_END
        if "both hands" in weights:
            weights["both hands"] *= 2
    if size >= 0.75 and "stop" in weights:
        weights["stop"] *= 0.5              # a big fill is more often a full one
    if keeps_time and "cymbals" in weights:
        weights["cymbals"] *= 2
    names = sorted(weights)
    kind = rng.choices(names, [weights[name] for name in names])[0]
    toms = [TOM_HIGH, TOM_MID, TOM_LOW, TOM_FLOOR]
    hits = []

    def hit(step, note, loud, spread=3):
        hits.append((step, note, _velocity(loud, intensity, rng, spread)))

    def flam(step, note, loud):
        """A stroke with a soft grace note FLAM_MS before it (both hands)."""
        if step > 0:
            gap = max(0.1, min(0.4, FLAM_MS / 1000.0 * tempo / 60.0 * PPQ / STEP))      # in sixteenths
            hit(step - gap, note, loud * 0.45)
        hit(step, note, loud)

    def both(step, tom, loud):
        """Both hands together: the snare and a tom."""
        hit(step, SNARE, loud)
        hit(step, tom, loud * 0.96)

    def tom_at(through, up=False):
        order = list(reversed(toms)) if up else toms
        return order[min(3, int(through * 4))]

    def swell(through, place):
        return (1.0 if place == 0 else (0.92 if place == 2 else 0.85)) * (0.9 + 0.18 * through)

    def offset_in_beat(step):
        first, length = bar.pulse_at(int(step))
        return min(3, (int(step) - first) * 4 // max(1, length)), first, length

    most = 2 if tempo > FILL_SIXTEENTHS_UP_TO else 3
    free_hand = keeps_time and rng.random() < 0.5       # (drawn for every fill, so the kinds after it stay put)
    first_flam = rng.random() < FIRST_FLAM.get(style_key, 0.1)

    if kind == "stop":
        # a stop break: big hits with silence between them. Each beat before the last: both hands and the kick
        # together (from Fill complexity 50 the kick again on the "and"); the last beat: a flam on the snare and the
        # kick after it, or both hands and the kick after them, or both hands twice. The crash is the next bar's.
        ending = rng.choice(["flam", "flam", "both and kick", "both twice"])
        for k, (first, length) in enumerate(beats):
            through = (first - start_step) / span
            half = first + 2 if length >= 3 else None           # the beat's second eighth note
            if k < len(beats) - 1:
                both(first, TOM_FLOOR, 104 + 8 * through)
                hit(first, KICK, 108)
                if size >= 0.5 and half is not None:
                    hit(half, KICK, 100)
            elif ending == "flam":
                flam(first, SNARE, 112)
                if half is not None:
                    hit(half, KICK, 110)
            elif ending == "both and kick":
                both(first, TOM_FLOOR, 112)
                if half is not None:
                    hit(half, KICK, 110)
            else:
                both(first, TOM_FLOOR, 108)
                if half is not None:
                    both(half, TOM_FLOOR, 114)
        return hits, True

    if kind == "snare roll":
        rhythm = _fill_rhythm(bar, start_step, size, rng, lean, most, triplets)
        for step, through, place in rhythm:
            hit(step, SNARE, (62 + 48 * through) * (1.0 if place == 0 else 0.94))
        if not triplets and tempo <= RUFF_UP_TO and size >= 0.6:
            struck = {step for step, _through, _place in rhythm}
            for step in range(max(start_step, bar.steps - (4 if size >= 0.85 else 2)), bar.steps):
                loud = 62 + 48 * (step - start_step) / span
                if step not in struck:
                    hit(step, SNARE, loud * 0.94)
                hit(step + 0.5, SNARE, loud * 0.9)
    elif kind == "kick and snare":           # unison hits that climb
        for step, through, _place in _fill_rhythm(bar, start_step, size, rng, lean, most, triplets):
            hit(step, SNARE, 78 + 42 * through)
            hit(step, KICK, 78 + 42 * through)
    elif kind == "flams":
        # flams on the snare, the kick after each one; from Fill complexity 75, up to FLAMS_ON_EIGHTHS_UP_TO, flams
        # on the eighth notes with the kick between them. The last beats' flams can move to the floor tom.
        on_eighths = size >= 0.75 and tempo <= FLAMS_ON_EIGHTHS_UP_TO
        to_the_tom = rng.random() < 0.35
        for step, through, place in _fill_rhythm(bar, start_step, size, rng, lean, 3 if on_eighths else 1,
                                                 triplets):
            if place == 0 or (place == 2 and on_eighths):
                note = TOM_FLOOR if to_the_tom and through >= 0.6 else SNARE
                flam(step, note, 104 * (0.92 + 0.12 * through))
            else:
                hit(step, KICK, 104)
                if free_hand and place == 2:
                    hit(step, cymbal, 100)
    elif kind == "both hands":
        # both hands together on the snare and a tom, the kick between: on the beats, and from Fill complexity 80 on
        # the eighth notes too where the drummer's feet can play the sixteenths between
        pair = rng.choice([None, None, TOM_FLOOR, TOM_LOW])     # (None: a tom further down as the fill goes on)
        on_eighths = size >= 0.8 and doubles
        for step, through, place in _fill_rhythm(bar, start_step, size, rng, lean, 3 if on_eighths else 1,
                                                 triplets):
            if place == 0 or (place == 2 and on_eighths):
                both(step, pair or tom_at(through), 102 * (0.92 + 0.12 * through))
            else:
                hit(step, KICK, 104)
                if free_hand and place == 2:
                    hit(step, cymbal, 100)
    elif kind == "cymbals":
        # one hand on the snare, on the beats; the other keeps the cymbal going on the offbeats, with the kick; a
        # drummer with two pedals plays the sixteenths between on the kick
        for step, through, place in _fill_rhythm(bar, start_step, size, rng, lean, 3 if doubles and style_key
                                                 == "metal" else 1, triplets):
            if place == 0:
                hit(step, SNARE, 104 * (0.92 + 0.12 * through))
            elif place == 2:
                hit(step, cymbal, 102)
                hit(step, KICK, 106)
            else:
                hit(step, KICK, 98)
    elif kind == "hand and foot":
        # the hands and the feet in turn: two strokes of the hands and two of the kick in a beat of sixteenths (one
        # kick with one pedal: three strokes and a kick); in a thinner beat the hands first, the kick last
        rhythm = _fill_rhythm(bar, start_step, size, rng, lean, most, triplets)
        by_beat = {}
        for step, through, place in rhythm:
            by_beat.setdefault(bar.pulse_at(step)[0], []).append((step, through, place))
        for strokes in by_beat.values():
            feet = 0 if len(strokes) < 2 else (2 if doubles and len(strokes) >= 3 else 1)
            hands = len(strokes) - feet
            for k, (step, through, place) in enumerate(strokes):
                if k >= hands:
                    hit(step, KICK, 104)
                elif k == 0:
                    hit(step, SNARE if through < 0.67 else tom_at(through), 100 * swell(through, 0))
                else:
                    hit(step, tom_at(through) if through >= 0.34 else SNARE, 96 * swell(through, place))
    else:
        # the snare and the toms together (see above); the toms alone as a short fill
        rhythm = _fill_rhythm(bar, start_step, size, rng, lean, most, triplets)
        up = kind == "toms" and rng.random() < 0.35
        plan = {1: ["ST"], 2: ["S", "t"], 3: ["S", "h", "f"]}.get(len(beats), ["S"] * max(1, len(beats) - 3) +
                                                                  ["h", "m", "f"])
        shapes = [rng.choice(["SSTT", "STTT", "SSST", "STST", "SSSS"]) for _beat in beats]
        shapes[-1] = rng.choice(["STTT", "TTTT", "SSTT"] if len(shapes) > 1 else ["STTT", "SSTT", "STST"])
        #                                     (the last beat leans on the toms; a one-beat fill has both in it)
        one_tom = rng.choice([TOM_HIGH, TOM_LOW, TOM_FLOOR, TOM_FLOOR])
        starts = [first for first, _length in beats]
        in_beat = {}                # how many strokes each beat of the fill has
        for step, _through, _place in rhythm:
            beat = max(0, len([s for s in starts if s <= step]) - 1)
            in_beat[beat] = in_beat.get(beat, 0) + 1
        seen = {}
        for k, (step, through, place) in enumerate(rhythm):
            offset, first, _length = offset_in_beat(step)
            beat = max(0, len([s for s in starts if s <= step]) - 1)
            # where in a shape of four this stroke falls: the beat's first stroke takes the shape's first sound and
            # its last stroke the last, however many strokes the beat has
            number = seen.get(beat, 0)
            seen[beat] = number + 1
            spot = int(round(number * 3.0 / (in_beat[beat] - 1))) if in_beat[beat] > 1 else 0
            if kind == "toms":
                note = tom_at(through, up)
            elif kind == "around":
                zone = plan[min(beat, len(plan) - 1)]
                note = {"S": SNARE, "h": TOM_HIGH, "m": TOM_LOW, "f": TOM_FLOOR}.get(zone)
                if zone == "ST":
                    note = SNARE if offset < 2 else TOM_FLOOR
                elif zone == "t":
                    note = TOM_HIGH if offset < 2 else TOM_FLOOR
            else:
                shape = shapes[beat] if kind == "mixed" else FILL_SHAPES[kind]
                # (the tom of a beat is one tom, from the high tom down to the floor tom beat by beat; a one-beat
                # fill has one tom, chosen for the fill)
                tom = one_tom if len(beats) == 1 else toms[int(round(beat * 3.0 / (len(beats) - 1)))]
                note = SNARE if shape[spot] == "S" else tom
            loud = (100 if note == SNARE and place == 0 else 96) * swell(through, place)
            flammed = (k == 0 and first_flam and place == 0 and step == int(step)
                       and (len(rhythm) < 2 or rhythm[1][0] - step >= 2 or tempo <= FLAMS_ON_EIGHTHS_UP_TO))
            if flammed:
                flam(step, note, max(loud, 100))
            else:
                hit(step, note, loud)
    if kind not in FILL_OWN_FEET and style_key in ("rock", "hard_rock", "metal") and hits:
        # the kick lands with the fill's last stroke
        last = max(int(h[0]) for h in hits if h[0] == int(h[0]))
        hits.append((last, KICK, _velocity(110, intensity, rng)))
    return hits, kind in FILL_OWN_FEET


def _graces(hits):
    """Rules 8: {(place, sound): the place of its stroke} for a fill's flam grace notes: a fill's hit between two
    sixteenths, less than half a sixteenth before a fill's hit of the same sound on the next sixteenth."""
    strokes = {(h[0], h[1]) for h in hits if h[3] == FILL and h[0] == int(h[0])}
    found = {}
    for h in hits:
        if h[3] == FILL and h[0] != int(h[0]):
            stroke = int(math.ceil(h[0]))
            if stroke - h[0] < 0.5 and (stroke, h[1]) in strokes:
                found[(h[0], h[1])] = stroke
    return found


# Rules 3: styles whose crash after a fill is always the crash. Their Forge kits (Dubstep, Trap) have a reverse-cymbal
# swell on the second crash's note (57), so 3 fills in 10 ended on a swell that rises into the bar instead of a crash
# on it (the review, 23 Oct 2026).
MACHINE_CRASH_ONLY = ("dubstep", "trap")


def _drum_fill_rules_1(bar, style_key, settings, rng, start_step):
    """A fill from `start_step` to the end of the bar, as regions with rules 1 play it (before 10 Oct 2026)."""
    steps = list(range(start_step, bar.steps))
    intensity = settings["intensity"]
    hits = []
    if style_key in ("dubstep", "trap", "house"):
        kind = rng.choice(["snare roll", "snare roll", "triplet roll"])
    elif style_key in ("hand_percussion", "shakers"):
        kind = "congas"
    elif style_key == "jazz":
        kind = rng.choice(["snare comp", "toms"])
    else:
        kind = rng.choice(["toms", "snare and toms", "snare roll"])
    if kind == "snare roll":
        for i, step in enumerate(steps):
            hits.append((step, SNARE if style_key != "house" else CLAP,
                         _velocity(60 + 50 * i / max(1, len(steps)), intensity, rng)))
            if len(steps) - i <= 4 and rng.random() < 0.5:
                hits.append((step + 0.5, SNARE, _velocity(70 + 40 * i / max(1, len(steps)), intensity, rng)))
    elif kind == "triplet roll":
        count = len(steps) * 3 // 4 or 1
        for i in range(count * 2):
            hits.append((start_step + i * len(steps) / float(count * 2), SNARE, _velocity(65 + 40 * i / (2 * count),
                                                                                         intensity, rng)))
    elif kind == "congas":
        drums = [CONGA_OPEN, CONGA_MUTE, CONGA_LOW, BONGO_HIGH, BONGO_LOW]
        for step in steps:
            hits.append((step, rng.choice(drums), _velocity(90, intensity, rng)))
    elif kind == "snare comp":
        for step in steps:
            if rng.random() < 0.5:
                hits.append((step, SNARE, _velocity(70, intensity, rng)))
    else:
        toms = [TOM_HIGH, TOM_MID, TOM_LOW, TOM_FLOOR]
        for i, step in enumerate(steps):
            if kind == "snare and toms" and i < len(steps) // 2:
                note = SNARE
            else:
                note = toms[min(len(toms) - 1, int(i * len(toms) / max(1, len(steps))))]
            if rng.random() < 0.85 or step == steps[-1]:
                hits.append((step, note, _velocity(95, intensity, rng)))
        if style_key in ("rock", "hard_rock", "metal") and steps:
            hits.append((steps[-1], KICK, _velocity(110, intensity, rng)))
    return hits


class _KitPieces:
    """Anvil's kit pieces with settings of their own (player_pieces.py), applied around the style's performance:
    groove() right after the bar's groove is made (another pattern, ghost notes, half or double time) and finish()
    once the fills, crashes and Follow are in (hi-hat openness, the ride's bell, toms in fills, when and which crash,
    on or off, hand-made steps, loudness, the rim click). Their own random choices come from generators of their
    own, so the performance's fills and details stay as they were; with every piece at its default nothing changes."""

    def __init__(self, settings, style_key, table, hits_in, follow, section_starts, for_steps=False, kit_levels=None):
        self.settings = settings
        self.for_steps = for_steps   # for the Step pattern view: each piece keeps its own sounds
        # the track's kit-piece loudness (Track settings, every project; pp.clean_kit_levels). The Step pattern
        # view leaves it out: it shows each piece's own steps, whose loudness is the piece's, not the track's mix.
        self.mix = {} if for_steps else pp.clean_kit_levels(kit_levels)
        self.full = {p.key: pp.piece_settings(settings, p.key) for p in pp.DRUM_PIECES}
        intensity = settings["intensity"]
        self.openness = self._openness(self.full["hat"]["openness"], intensity)
        rim = self.full["snare"]["rim"]
        self.rim = rim == "always" or (rim == "intensity" and (intensity <= pp.RIM_AT if new_rules(settings)
                                                               else intensity < RIM_BELOW_RULES_1))
        # rules 2 (Russell, 21 Oct 2026): a piece is off when the groove has nothing for it (pp.piece_on), and off
        # takes it out of the groove only: fills use the whole kit, and the crashes where a section starts and after
        # fills follow the crash's When setting. Rules 1 (older regions): off takes out everything it plays, and only
        # a piece turned off by hand is off, so they play as they did.
        self.groove_only = new_rules(settings) and not for_steps
        # what a piece that is off still plays (OUTSIDE_THE_GROOVE, rules 2), in the Step pattern view too (0.9.11): the
        # crash after a fill and where the region starts is heard with the Crash piece off, and the kick under it is
        # played as loud as the crash's (kick_under_the_crash), so the view shows that kick as it is heard (it showed
        # the groove's own kick there). The view leaves out the crash itself, as it always has (OVERLAYS).
        self.off_keeps = new_rules(settings)
        # rules 7 (the sixth review, 26 Oct 2026): the Step pattern view too, so a piece with nothing of its own to play
        # is off there as it is heard: the Snare of a jazz variation with no snare (Latin jazz) shows none of the
        # comping ghost notes it plays only when turned on, and steps set as shown add none. A piece turned off by hand
        # still shows what it plays when on (session_music.piece_steps takes its "on" away for the view).
        if self.groove_only or (for_steps and rules_7(settings)):
            for p in pp.DRUM_PIECES:
                self.full[p.key]["on"] = pp.piece_on(settings, p.key, bool(pp.piece_rows(table, p)))
        # with every piece at its default, soft playing still goes to the rim and hard playing still opens the hi-hat
        # (and a Hi-hat pedal playing by itself, pp.pedal_rows, is custom rows of its own: see below)
        self.active = (any(self.full[key] != pp.DRUM_DEFAULTS for key in self.full) or self.rim
                       or self.openness != "closed" or bool(self.mix))
        self.voices = {p.key: set(p.voices) for p in pp.DRUM_PIECES}
        self.custom = {}             # piece -> (rows it plays instead, whether it is another pattern)
        for piece in pp.DRUM_PIECES:
            full = self.full[piece.key]
            rows = pp.drum_pattern_rows(style_key, settings["variation"], piece.key, full["pattern"], _DRUM_STYLES)
            if rows is not None:
                self.custom[piece.key] = (rows, True)
            elif full["busy"] != pp.BUSY_DEFAULT:
                self.custom[piece.key] = (pp.piece_rows(table, piece), False)
        # the Hi-hat pedal by itself (0.9.8, pp.pedal_rows): the groove's foot, or the foot on two and four on the
        # drummers that keep one under the ride (pp.PEDAL_STYLES, from rules 4); nothing where there is none
        if "pedal" not in self.custom and self.full["pedal"]["pattern"] == "style" and self.full["pedal"]["on"]:
            rows = pp.pedal_rows(settings, _DRUM_STYLES)
            if rows and not pp.piece_rows(table, pp.PIECE_BY_KEY["pedal"]):
                self.custom["pedal"] = (rows, True)
        self.active = self.active or bool(self.custom)
        # a piece's own rhythm is worked out with random choices of its own (_rng(piece key)); which sounds share
        # one piece's choices is the piece list's (custom_voices and custom_busy say otherwise for the two old
        # hi-hat pieces of a region from before 0.9.8, _old_hat_pieces)
        self.custom_voices = {}
        self.custom_busy = {}
        self.old_hat_own = None      # (rules 1 to 3: whether the old Closed hi-hat plays the style's own pattern)
        if not rules_4(settings):
            self._old_hat_pieces(table, settings)
        self.section_starts = list(section_starts or ())
        self.follow = follow
        self.accent_ticks = [h.tick for h in accents(hits_in) if h.weight >= 0.75] if follow else []
        self.crash_turn = 0
        self.style_key = style_key
        # what keeps playing through a fill, hand-made steps too (rules 7: the percussion, a second player's)
        self.fill_keeps = (FILL_KEEPS + tuple(sorted(_SECOND_PLAYER)) if rules_7(settings)
                           and style_key in LIVE_DRUMMER_STYLES else FILL_KEEPS)
        # rules 7 (Russell, 25 Oct 2026, "Foot on two and four", for hard rock, then "as in hard rock" wherever it can
        # happen): where the hand opens the hi-hat on every stroke (a wash: the pattern the hand plays is open on every
        # beat, _hat_wash, as hard rock's variations 1, 4 and 5 and the pattern "open on every beat" are; or How open
        # the hi-hat is fully open, chosen or by Intensity), the Hi-hat pedal closes the hi-hat at the foot's own steps
        # instead of waiting for it (_the_foot_waits, _open_hats). Only partly open (half open), the foot waits.
        hat_rows = self.custom["hat"][0] if "hat" in self.custom else table
        self.wash = rules_7(settings) and (self.openness == "open" or _hat_wash(hat_rows))
        self.half_open = set()      # rules 7: the bar's half-open hi-hats, closed when it is done (closing_notes)
        self.pedal_row = {PEDAL: table[PEDAL]} if PEDAL in table else {}     # (the groove's own foot, if any)
        # rules 9: what a piece adds as Complexity rises (pv.BUSIER, _busier_hits) when it is worked out on its own
        # (self.custom): its variation's notes at the piece's own Complexity, and with another variation's pattern
        # chosen for it, that variation's
        # rules 9: the cymbal the fills' free hand plays (fill_cymbal), from what the Crash cymbals play in the groove
        # (a Pattern of your own, else the variation's); with the Crash off, the variation's still say which cymbal
        crash_rows = pp.piece_rows(table, pp.PIECE_BY_KEY["crash"])
        if "crash" in self.custom and self.full["crash"]["on"]:
            crash_rows = self.custom["crash"][0]
        found, keeps = fill_cymbal(crash_rows)
        self.fill_cymbal = (found, keeps and bool(self.full["crash"]["on"]) and not self.full["crash"]["steps"])
        self.stopped = None         # rules 9: where the bar's fill takes the kick over (see _perform_drums)
        self.busier = {}
        if rules_9(settings):
            for piece in pp.DRUM_PIECES:
                pattern = self.full[piece.key]["pattern"]
                number = settings["variation"] if pattern == "style" else (
                    pp._number(pattern[1:]) if pattern.startswith("v") else None)
                found = tuple(entry for entry in pv.busier(style_key, number or 0) if entry[0] in piece.voices)
                if found and piece.key in self.custom:
                    self.busier[piece.key] = found

    def _rng(self, name, bar):
        return random.Random(_piece_seed(self.settings, name, bar.index))

    def _old_hat_pieces(self, table, settings):
        """A region from before 0.9.8 (rules 1 to 3) plays its hi-hats exactly as it did: its Closed hi-hat (the
        closed hi-hat and the foot pedal, seeded "hat") and its Open hi-hat (seeded "open_hat") were two pieces,
        each working out its own rhythm, where today's Hi-hat (closed and open) and Hi-hat pedal are
        (pp.old_pieces_to_new keeps each old piece's rhythm as part of the new ones). This puts the custom rows
        back into those two groups, so the same random choices fall on the same notes."""
        hat, pedal = self.full["hat"], self.full["pedal"]
        pattern = hat["pattern"]
        # ("none": both old pieces at None, each worked out as a pattern of its own with nothing in it)
        tokens = ["c:style", "o:style"] if pattern == "style" else (["o:none"] if pattern == "none"
                                                                     else pattern.split("+"))
        opened = [t for t in tokens if t.startswith("o:") or t.startswith("g:open_")]
        closed = [t for t in tokens if t not in opened]
        style_key, variation = settings["style"], settings["variation"]

        def rows_of(parts, piece_key):
            rows = pp.drum_pattern_rows(style_key, variation, piece_key, "+".join(parts), _DRUM_STYLES)
            return {} if rows is None else rows

        self.custom.pop("hat", None)
        self.custom.pop("pedal", None)
        # whether the old Closed hi-hat played the style's own pattern with no steps of its own (the performance's
        # hi-hat accents go on it then, _performance_touches; the old Open hi-hat's pattern and steps did not count)
        self.old_hat_own = (closed == ["c:style"] and pedal["pattern"] == "style"
                            and hat.get("old_steps") not in ("hat", "both"))
        if pattern.startswith(pp.HAT_RHYTHM):
            return
        # (0.9.7's "foot only", now Hi-hat off for the ride: its Closed hi-hat played the foot alone, as another
        # pattern, so the closed hi-hat's own rows are left out and the group counts as a pattern of its own)
        foot_only = hat.get("off_for") == "ride" and not hat["on"]
        other = closed != ["c:style"] or pedal["pattern"] != "style" or foot_only   # (no hand: its foot alone)
        # the old Closed hi-hat's Complexity: the Hi-hat's where the hand's part is in it, else it went to the pedal
        # (pp.old_pieces_to_new gave the Hi-hat the Open hi-hat's then)
        busy = hat["busy"] if closed else pedal["busy"]
        if other or busy != pp.BUSY_DEFAULT:
            rows = {}
            if closed and not foot_only:      # (a hat off by hand still worked its pattern out before leaving it out)
                rows.update(rows_of(closed, "hat") if closed != ["c:style"] else
                            {k: v for k, v in table.items() if k == HAT})
            if pedal["on"]:
                rows.update(rows_of([pedal["pattern"]], "pedal") if pedal["pattern"] != "style" else
                            {k: v for k, v in table.items() if k == PEDAL})
            self.custom["hat"] = (rows, other)
            self.custom_voices["hat"] = {HAT, PEDAL}
            self.custom_busy["hat"] = busy
        # the old Open hi-hat: another pattern, or its own Complexity (pp "open_busy") on the groove's open hi-hat
        open_busy = hat.get("open_busy", -1)
        if opened and (opened != ["o:style"] or open_busy not in (-1, pp.BUSY_DEFAULT)):
            other_open = opened != ["o:style"]
            self.custom["open_hat"] = (rows_of(opened, "hat") if other_open else
                                       {k: v for k, v in table.items() if k == OPEN_HAT}, other_open)
            self.custom_voices["open_hat"] = {OPEN_HAT}
            self.custom_busy["open_hat"] = open_busy if open_busy != -1 else pp.BUSY_DEFAULT

    def ghost_loudness(self, hits):
        """The snare's ghost notes at their own loudness (Russell, 10 Oct 2026: "an intensity slider for those ghost
        notes to make them sound bigger"): 50 as the style plays them, 100 more than half again as hard, 0 a
        whisper."""
        snare = self.full["snare"]
        level = snare.get("ghost_level", pp.LEVEL_DEFAULT)
        if level == pp.LEVEL_DEFAULT or snare["ghosts"] == "none":
            return hits
        factor = 0.4 + 1.2 * level / 100.0
        return [(h[0], h[1], max(1, min(127, int(round(h[2] * factor)))), h[3])
                if h[1] in (SNARE, SNARE2) and h[3] in (GHOST, ROW_GHOST) else h for h in hits]

    def rng_named(self, name, bar):
        """Random choices of their own for one bar, apart from the performance's (so adding them changes nothing
        else), still new with each Reforge."""
        return self._rng(name, bar)

    def three_eight_foot(self, bar, hits):
        """Rules 7 (Russell, 26 Oct 2026, "The second and third eighths"): a bar of 3/8 is a single beat, where the
        Hi-hat pedal's pattern, made for a bar of beats (two and four), had no place, so the foot rested. Now it
        plays there as in a bar of 3/4, on the bar's eighth notes: two and four's foot on the second and third
        eighths, with the pedal's own random choices and Complexity, so nothing else changes. Steps set by hand are
        played as set; older regions rest there as they did."""
        if not rules_7(self.settings) or tuple(bar.meter) != (3, 8) or self.full["pedal"]["steps"]:
            return hits
        rows = self.custom["pedal"][0] if "pedal" in self.custom else self.pedal_row
        if PEDAL not in rows:
            return hits
        rows = {PEDAL: rows[PEDAL]}
        as_three_four = _Bar(bar.number, bar.start, bar.end, 2 * bar.steps, 4, bar.index, bar.phrase_position,
                             bar.last_in_region, (3, 4))
        busy = self.full["pedal"]["busy"]
        rng = self._rng("pedal", bar)
        mine = _table_hits(as_three_four, rows, self.settings, rng,
                           pp.busy_complexity(self.settings["complexity"], busy) / 100.0)
        if busy != pp.BUSY_DEFAULT:
            mine = _piece_density(as_three_four, mine, rows, busy, rng, self.settings["intensity"])
        kept = [h for h in hits if not (h[1] == PEDAL and h[3] in (GROOVE, ROW_GHOST))]
        return kept + [(int(h[0]) // 2, PEDAL, h[2], h[3]) for h in mine if h[0] == int(h[0]) and int(h[0]) % 2 == 0]

    def groove(self, bar, hits):
        if not self.active:
            return hits
        for piece_key, (rows, other_pattern) in self.custom.items():
            voices = self.custom_voices.get(piece_key, self.voices.get(piece_key, ()))
            dropped = (GROOVE, ROW_GHOST, ROLL, BLAST) if other_pattern else (GROOVE, ROW_GHOST)
            hits = [h for h in hits if not (h[1] in voices and h[3] in dropped)]
            busy = self.custom_busy.get(piece_key, self.full[piece_key]["busy"] if piece_key in self.full
                                        else pp.BUSY_DEFAULT)
            complexity = pp.busy_complexity(self.settings["complexity"], busy) / 100.0
            rng = self._rng(piece_key, bar)
            mine = _table_hits(bar, rows, self.settings, rng, complexity)
            if piece_key in self.busier:        # rules 9: what its groove adds as Complexity rises
                added = _busier_hits(bar, self.busier[piece_key], self.settings, complexity)
                if added and _linear(self.settings):
                    hits = _linear_gives_way(hits, added)
                mine += added
            if busy != pp.BUSY_DEFAULT and new_rules(self.settings):
                mine = _piece_density(bar, mine, rows, busy, rng, self.settings["intensity"],
                                      kick=piece_key == "kick",
                                      soft=piece_key == "snare" and rules_9(self.settings))
            hits += mine
        snare = self.full["snare"]
        if snare["ghosts"] == "none":
            hits = [h for h in hits if h[3] not in (GHOST, ROW_GHOST)]
        elif snare["ghosts"] == "more":
            rng = self._rng("ghosts", bar)
            taken = {h[0] for h in hits if h[1] in (SNARE, SNARE2) or _linear(self.settings)}
            chance = 0.3 + 0.4 * self.settings["complexity"] / 100.0
            for step in range(bar.steps):
                if bar.map[step] % 4 in (1, 3) and step not in taken and rng.random() < chance:
                    hits.append((step, SNARE, _velocity(36, self.settings["intensity"] if new_rules(self.settings)
                                                        else 50, rng, 6), GHOST))
        for piece_key in ("kick", "snare"):
            if self.full[piece_key]["time"] != "normal":
                hits = self._retime(bar, hits, self.voices[piece_key], self.full[piece_key]["time"],
                                    rules_3(self.settings))
        return hits

    @staticmethod
    def _retime(bar, hits, voices, mode, rules3=False):
        """Half time: each half of the bar's pattern stretched over a whole bar (two bars make one pattern).
        Double time: the pattern twice in one bar. Ghost notes and rolls stay where they are. Rules 3 (the review,
        23 Oct 2026): in a bar with dotted or uneven beats (6/8, 12/8, 7/8) double time stays on the eighth notes of
        each beat (it put hits a sixteenth off them)."""
        steps = bar.steps
        moving = [h for h in hits if h[1] in voices and h[3] in (GROOVE, BLAST) and h[0] == int(h[0])]
        kept = [h for h in hits if h not in moving]
        moved = []
        half = max(1, steps // 2)
        if mode == "half":
            first = 0 if bar.index % 2 == 0 else half
            moved = [((h[0] - first) * 2, h[1], h[2], h[3]) for h in moving if first <= h[0] < first + half]
        else:
            for h in moving:
                if int(h[0]) % 2 == 0:
                    moved.append((int(h[0]) // 2, h[1], h[2], h[3]))
                    if int(h[0]) // 2 + half < steps:
                        moved.append((int(h[0]) // 2 + half, h[1], h[2], h[3]))
            if rules3 and any(length != 4 for _first, length in bar.pulses):
                placed = {}
                for h in moved:
                    if h[0] < steps:
                        first = bar.pulse_at(h[0])[0]
                        h = (h[0] - (h[0] - first) % 2,) + tuple(h[1:])        # the eighth note it falls in
                        if (h[0], h[1]) not in placed or h[2] > placed[(h[0], h[1])][2]:
                            placed[(h[0], h[1])] = h
                moved = list(placed.values())
        return kept + [h for h in moved if h[0] < steps]

    def finish(self, bar, hits, fill_start, fill_bars, thinned=()):
        """thinned: the (step, note) places of the hi-hats and shakers the bar's fill or hi-hat build left out
        (hand-made steps there are left out too, as the style's own were)."""
        if not self.active:
            hits = self.kick_under_the_crash(bar, hits)
            return [h for h in hits if h[3] not in OVERLAYS] if self.for_steps else hits
        full = self.full
        if not full["toms"]["in_fills"]:
            hits = [(h[0], SNARE, h[2], h[3]) if h[1] in self.voices["toms"] and h[3] == FILL else h for h in hits]
        crash = full["crash"]
        if crash["when"] != "start_and_fills":
            hits = self._crash_when(bar, hits, crash["when"], fill_bars)
        old_steps = full["hat"].get("old_steps") if not rules_4(self.settings) and not self.for_steps else ""
        if old_steps:
            # a region from before 0.9.8 with hand-made steps on its Closed hi-hat (the closed hi-hat and the foot)
            # or its Open hi-hat (pp old_steps): each old piece's steps replace that piece's sounds, as they did (a
            # set with nothing in it is a hand-made silence). The Step pattern view shows today's pieces instead.
            hat_steps, pedal_steps = full["hat"]["steps"], full["pedal"]["steps"]
            # (old steps of different lengths: each old piece's own bars, repeating on their own; pp old_bars)
            closed_bars, open_bars = full["hat"].get("old_bars") or (None, None)
            if old_steps in ("hat", "both"):
                group = pp._merge_steps(pp.first_bars(pp._steps_of(hat_steps, (HAT,)), closed_bars), pedal_steps)
                hits = self._hand_made(bar, hits, {HAT, PEDAL},
                                       group or pp._silent_steps(hat_steps, pedal_steps or {"bars": [[]]}),
                                       fill_start, thinned)
            if old_steps in ("open", "both"):
                group = pp.first_bars(pp._steps_of(hat_steps, (OPEN_HAT,)), open_bars)
                hits = self._hand_made(bar, hits, {OPEN_HAT}, group or pp._silent_steps(hat_steps or {"bars": [[]]}),
                                       fill_start, thinned)
        old_off = full["hat"].get("old_off") if not rules_4(self.settings) else ""
        if old_off and full["hat"]["on"]:
            # a region from before 0.9.8 with one of its two hi-hat pieces off (pp old_off): those notes go
            voices = {HAT} if old_off.startswith("closed") else {OPEN_HAT}
            hits = [h for h in hits if h[1] not in voices or (self.groove_only and h[3] in OUTSIDE_THE_GROOVE)]
        for piece in pp.DRUM_PIECES:
            settings, voices = full[piece.key], self.voices[piece.key]
            if not settings["on"]:
                # (the silent pedal note that closes a half-open hi-hat is the hi-hat's, not the pedal's: it stays
                # while the hi-hat plays, whatever the pedal does)
                hits = [h for h in hits if h[1] not in voices or (self.off_keeps and h[3] in OUTSIDE_THE_GROOVE)
                        or (piece.key == "pedal" and h[3] == CHOKE and full["hat"]["on"])]
                continue
            steps = settings["steps"] if not (old_steps and piece.key in ("hat", "pedal")) else None
            if steps:
                roll_sounds = ({h[1] for h in hits if h[1] in voices and h[3] == ROLL} if rules_4(self.settings)
                               else None)
                keeps = self.fill_keeps
                if self.stopped is not None:    # rules 9: the fill plays the kick itself, so kick steps set by hand
                    keeps = tuple(k for k in keeps if k not in (KICK, KICK2))   # give way to it, as the groove's do
                hits = self._hand_made(bar, hits, voices, steps, fill_start, thinned, roll_sounds, keeps)
            # a region saved before 0.9.8 whose Open hi-hat had a loudness of its own keeps it for the hi-hat's open
            # notes (pp open_level; -1: the hi-hat's own level)
            open_level = settings.get("open_level", -1) if piece.key == "hat" else -1
            # (an old piece that was off had no loudness: what it still plays, a fill's or a build's notes, stays as
            # it is, as it did)
            was_off = (HAT if old_off.startswith("closed") else OPEN_HAT) if old_off and piece.key == "hat" else None
            if settings["level"] != pp.LEVEL_DEFAULT or open_level not in (-1, pp.LEVEL_DEFAULT):
                scaled = []
                for h in hits:
                    # (rules 7: the silent note closing the hi-hat build's half-open hi-hat stays silent at every
                    # Loudness of the pedal; until then 1 became 2, which is heard, and Loudness 0 took it away)
                    if h[1] in voices and h[3] != HAND and h[1] != was_off and not (h[3] == CHOKE
                                                                                    and rules_7(self.settings)):
                        level = open_level if h[1] == OPEN_HAT and open_level != -1 else settings["level"]
                        velocity = pp.level_velocity(h[2], level)
                        if velocity is None:
                            continue                     # loudness 0: silent
                        h = (h[0], h[1], velocity, h[3])
                    scaled.append(h)
                hits = scaled
        # last, so these keep belonging to their own piece and apply to hand-made steps too: the ride's bell, the
        # hi-hat's openness and the snare's rim click. The Step pattern view leaves them out (it shows each piece's
        # own sounds) and leaves out what comes on top of a piece's steps by itself (crashes where the region starts
        # and after fills, kicks on chord changes and on the followed track's hits).
        hits = self.kick_under_the_crash(bar, hits)
        if self.for_steps:
            return [h for h in hits if h[3] not in OVERLAYS]
        rim_done = False
        if self.mix:           # the track's kit-piece loudness (0.9.7), the rim click with it
            hits = self._kit_mix(hits)
            rim_done = True
        if crash["which"] != "crash1":
            hits = self._crash_which(hits, crash["which"])
        hat = full["hat"]
        sound = full["ride"]["ride_sound"]
        if sound != "ride":          # Which ride: every ride note on that cymbal
            target = dict((k, n) for k, _w, n in pp.RIDE_SOUNDS)[sound]
            hits = [(h[0], target, h[2], h[3]) if h[1] == RIDE else h for h in hits]
        if full["ride"]["bell"]:
            hits = [(h[0], RIDE_BELL, h[2], h[3]) if h[1] in (RIDE, pp.RIDE2) and h[0] == int(h[0])
                    and int(h[0]) in bar.beats else h for h in hits]
        # disco sixteenths open their offbeats (in an older region's pattern of two parts too, "g:disco+o:style")
        offbeats = hat["open_offbeats"] or "g:disco" in hat["pattern"].split("+")
        if hat["on"] and (self.openness != "closed" or offbeats):
            # half open by intensity keeps the full loudness: playing harder never makes a hit softer
            hits = self._open_hats(bar, hits, dict(hat, openness=self.openness, open_offbeats=offbeats,
                                                   soften=hat["openness"] != "intensity"), *self._hats_7(bar, hits))
        if self.rim and not rim_done:   # the backbeat goes to the rim; ghost notes and soft snares stay on the snare
            hits = [(h[0], RIM, h[2], h[3]) if self._rim_click(h) else h for h in hits]
        return hits

    def kick_under_the_crash(self, bar, hits):
        """Rules 6 (Russell, 25 Oct 2026, from a heavy metal drummer: "when a fill comes in and there's a crash there
        needs to be the bass pedal too"): a drummer's crash lands with the kick, so under every crash that comes by
        itself (where the region starts and after fills, or where the Crash's When puts them) there is a kick, as
        loud as the drummer's own accent: one is added where there is none, whatever the groove plays there and
        even with the Kick piece off (like the crash itself), and a softer kick already there (jazz's feathered kick,
        a fill's) is played that hard; a kick step set by hand keeps its own loudness. It comes after the Crash's
        When, Follow, the Kick's own steps and its Loudness, so it lands under the crashes that are heard, and not
        where a crash was taken away (the hand percussion styles have no kick). The Step pattern view shows the
        groove's kick under the region's first crash as it is heard, so steps set the same as the style's play the
        same; the added kick comes on top by itself, like the crash, and is not shown."""
        if not rules_6(self.settings) or self.style_key in ("hand_percussion", "shakers"):
            return hits
        crashed = sorted({h[0] for h in hits if h[3] == ACCENT and h[1] in (CRASH, CRASH2)})
        if not crashed:
            return hits
        rng = self._rng("crash kick", bar)
        kick = self.full["kick"]
        for step in crashed:
            loud = _velocity(110, self.settings["intensity"], rng)
            if kick["on"] and kick["level"] != pp.LEVEL_DEFAULT:
                loud = pp.level_velocity(loud, kick["level"])
                if loud is None:
                    continue                      # the Kick's Loudness at 0: silent, as its other kicks are
            there = [h for h in hits if h[0] == step and h[1] in (KICK, KICK2)]
            if not there:
                hits.append((step, KICK, loud, ACCENT))
            elif all(h[3] != HAND for h in there) and max(h[2] for h in there) < loud:
                loudest = max(there, key=lambda h: h[2])
                hits = [(h[0], h[1], loud, h[3]) if h is loudest else h for h in hits]
        return hits

    def _rim_click(self, h):
        """Whether this hit goes to the rim when the rim click is on: a main snare hit, not a ghost note."""
        level = self.full["snare"]["level"]          # (judged by the style's own loudness, before the piece's level)
        # a main hit, not a ghost note: measured against how hard the drums play at this Intensity, since the
        # drums play softer since 10 Oct 2026 (a hand-made step's loudness is its own, so Loudness leaves it)
        scale = max(0.05, 0.5 + 0.75 * self.settings["intensity"] / 100.0) if new_rules(self.settings) else 1.0
        return (h[1] == SNARE and h[3] in (GROOVE, BLAST, HAND)
                and (h[2] / scale if h[3] == HAND else h[2] / scale * pp.LEVEL_DEFAULT / float(max(1, level)))
                >= GHOST_LOUDNESS)

    def _kit_mix(self, hits):
        """The track's kit-piece loudness (pp.clean_kit_levels): every hit of a piece, whatever made it (the groove,
        a fill, a crash, a hand-made step), at that piece's percent; 0 leaves the piece out. It comes before the
        sounds a piece's own settings change (the hi-hat's openness, the ride's bell, which crash), so those stay
        the piece's; the rim click is chosen first, by the loudness before the mix, so the mix never moves the
        backbeat between the snare and the rim. The silent pedal note that closes a half-open hi-hat stays silent."""
        out = []
        for h in hits:
            rim = self.rim and self._rim_click(h)
            level = self.mix.get(pp.VOICE_PIECE.get(h[1]))
            if h[1] == OPEN_HAT and pp.OLD_OPEN_HAT in self.mix:
                level = self.mix[pp.OLD_OPEN_HAT]        # an older project's Open hi-hat loudness (pp.old_kit_levels_to_new)
            if level is not None and h[3] != CHOKE:
                velocity = pp.level_velocity(h[2], level)
                if velocity is None:
                    continue                             # 0: silent
                h = (h[0], h[1], velocity, h[3])
            out.append((h[0], RIM, h[2], h[3]) if rim else h)
        return out

    @staticmethod
    def _openness(chosen, intensity):
        """How open the hi-hat is: as chosen, or by intensity (closed, then half open, then open)."""
        if chosen != "intensity":
            return chosen
        return "open" if intensity >= pp.OPEN_FROM else ("half" if intensity >= pp.HALF_OPEN_FROM else "closed")

    def _hats_7(self, bar, hits):
        """Rules 7, for _open_hats: (the places where the foot closes the hi-hat in a wash, the triplet feel's lock or
        None, where the bar's half-open hi-hats are noted: self.half_open, see closing_notes); nothing before rules
        7."""
        if not rules_7(self.settings):
            return (), None, None
        self.half_open = set()
        feet = _foot_places(self.two_feet(hits)) if self.wash else ()
        swing, grid = self.settings["swing"], swing_grid(self.settings)
        if grid != 4 or swing < TRIPLET_LOCK_FROM:
            return feet, None, self.half_open
        lock = lambda items: _triplet_lock(items, bar, swing, grid, lambda h: h[1],  # noqa: E731
                                           stays=lambda h: h[3] == CHOKE)
        return feet, lock, self.half_open

    def two_feet(self, hits):
        """Rules 7: the feet a drummer has (_two_feet), in the styles a real drummer plays."""
        return _two_feet(hits) if rules_7(self.settings) and self.style_key in LIVE_DRUMMER_STYLES else hits

    def closing_notes(self, bar, hits):
        """Rules 7 (the sixth review, 26 Oct 2026): the silent pedal notes closing the bar's half-open hi-hats
        (_open_hats), placed once everything else in the bar is done: a sixteenth after each half-open hi-hat that is
        heard (half a step after a roll's), where no hi-hat or foot is then. They were placed as the hi-hat was opened,
        against the hi-hats then, so one the drummer's two hands, a fill or the triplet feel left out later kept the
        hi-hat before it from being closed, or kept its own silent note, and steps set as shown, which have no hi-hat
        there, gained or lost it (a metal "disco" hi-hat's, where the china takes the hand on two and four)."""
        places, self.half_open = self.half_open, set()
        if not places:
            return hits
        opens = {round(float(h[0]), 6) for h in hits if h[1] == OPEN_HAT}
        taken = {round(float(h[0]), 6) for h in hits if h[1] in (HAT, PEDAL, OPEN_HAT)}
        closed = []
        for place in sorted(places & opens):
            after = place + (1 if place == int(place) else 0.5)
            if round(after, 6) not in taken and after < bar.steps and round(after, 6) not in closed:
                closed.append(round(after, 6))
        return hits + [(int(c) if c == int(c) else c, PEDAL, 1, CHOKE) for c in closed]

    @staticmethod
    def _open_hats(bar, hits, hat, under_the_foot=(), lock=None, half_open=None):
        """Open: every closed hi-hat is played open. Half open: played open a little softer, with the foot closing
        it again a sixteenth later (a silent pedal note, which cuts the open hi-hat off). Open on the offbeats: the
        hi-hats on the and of each beat are played open.
        under_the_foot: rules 7, in a wash (_hat_wash): the foot's places, where the hi-hat stays closed (the foot has
        closed it, _the_foot_waits). lock: rules 7 with the triplet feel (eighth swing from TRIPLET_LOCK_FROM): the
        silent notes go a sixteenth after where the half-open hi-hats are once the triplet feel has moved them, and
        none for one it leaves out (_heard_places); until then one was placed against a hi-hat the triplet feel then
        left out, and none where a hi-hat it left out had been, so steps set as shown gained or lost them. A hi-hat on
        the "a" that the triplet feel moves onto an empty "and" is heard there, so open on the offbeats opens it too
        (it was played as on the "a", where steps set as shown, on the "and", were played open).
        half_open: rules 7, a set: the places where the half-open hi-hats are heard go in it, and their silent notes
        are placed when the bar is done (_KitPieces.closing_notes), not here."""
        taken = {h[0] for h in hits if h[1] in (HAT, PEDAL, OPEN_HAT)}
        already_open = {h[0] for h in hits if h[1] == OPEN_HAT}     # opening a hi-hat there would hit it twice
        changed = []
        halves = []
        hat_places = {h[0] for h in hits if h[1] in (HAT, OPEN_HAT)} if lock is not None else ()
        for h in hits:
            if h[1] != HAT or h[3] not in (GROOVE, ROLL, HAND) or (under_the_foot
                                                                   and round(float(h[0]), 6) in under_the_foot):
                changed.append(h)
                continue
            offbeat = h[0] == int(h[0]) and int(h[0]) < bar.steps and bar.map[int(h[0])] % 4 == 2
            if lock is not None and not offbeat and h[0] == int(h[0]) and 0 <= int(h[0]) < bar.steps:
                first, length = bar.pulse_at(int(h[0]))
                offbeat = length == 4 and int(h[0]) - first == 3 and first + 2 not in hat_places   # (onto the "and")
            if hat["openness"] in ("open", "half") or (hat["open_offbeats"] and offbeat):
                if h[0] in already_open:
                    continue
            if hat["openness"] == "open" or (hat["open_offbeats"] and offbeat):
                changed.append((h[0], OPEN_HAT, h[2], h[3]))
            elif hat["openness"] == "half":
                changed.append((h[0], OPEN_HAT, max(1, int(h[2] * (0.8 if hat.get("soften", True) else 1.0))),
                                h[3]))
                if half_open is not None:
                    halves.append(len(changed) - 1)
                    continue
                after = h[0] + (1 if h[0] == int(h[0]) else 0.5)
                if after not in taken and after < bar.steps:
                    changed.append((after, PEDAL, 1, CHOKE))
            else:
                changed.append(h)
        if halves:
            half_open |= _heard_places(changed, halves, lock)
        return changed

    def opened_in_view(self, bar, hits):
        """Rules 7, for the Step pattern view, which shows the hi-hat's own sound (closed where How open the hi-hat is
        plays it open, see finish): the places of the closed hi-hats that are heard open (_open_hats), where the foot
        waits as it does in what is heard (_the_foot_waits)."""
        hat = self.full["hat"]
        offbeats = hat["open_offbeats"] or "g:disco" in hat["pattern"].split("+")
        if not (hat["on"] and (self.openness != "closed" or offbeats)):
            return set()
        found = {round(float(h[0]), 6) for h in hits if h[1] == HAT and h[3] in (GROOVE, ROLL, HAND)
                 and (self.openness in ("open", "half") or (offbeats and h[0] == int(h[0]) and int(h[0]) < bar.steps
                                                            and bar.map[int(h[0])] % 4 == 2))}
        if self.wash:           # (rules 7: where the foot plays, the hi-hat stays closed, see _open_hats)
            found -= _foot_places(self.two_feet(hits))
        return found

    def sound_as_heard(self, bar, hits):
        """Rules 7, for the Step pattern view's triplet feel (_triplet_lock): the sound each hi-hat counts as, as it
        is heard, where How open the hi-hat is opens it before the triplet feel (_open_hats): a closed hi-hat played
        open (opened_in_view) counts as the open one, and one on the "a" joining an "and" whose hi-hat is heard open
        is left out (heard, it either is the same sound there or gives way to the open one, _one_hat_a_step). So the
        view shows the hi-hat that is heard on the "and": it showed funk's open hi-hat from the "a" there, and steps
        set as shown played that one, at its own loudness and with no silent note closing it, where the closed one
        played half open was heard."""
        opened = self.opened_in_view(bar, hits)
        if not opened:
            return lambda h: h[1]
        heard_open = opened | {round(float(h[0]), 6) for h in hits if h[1] == OPEN_HAT}

        def sound(h):
            if h[1] not in (HAT, OPEN_HAT):
                return h[1]
            if h[0] == int(h[0]) and 0 <= int(h[0]) < bar.steps:
                first, length = bar.pulse_at(int(h[0]))
                if length == 4 and int(h[0]) - first == 3 and round(float(first + 2), 6) in heard_open:
                    return OPEN_HAT
            return OPEN_HAT if h[1] == OPEN_HAT or round(float(h[0]), 6) in opened else HAT
        return sound

    def _crash_when(self, bar, hits, when, fill_bars):
        cymbals = (CRASH, CRASH2)
        others = [h for h in hits if not (h[3] == ACCENT and h[1] in cymbals)]
        if when == "never":
            return [h for h in others if not (h[3] == ACCENT and h[1] in (FORGE_IMPACT, FORGE_RISER))]
        if when == "accents" and not self.follow:
            return hits                  # nothing is followed: as the style plays them
        steps = []
        after_fill = bar.index > 0 and (bar.number - 1) in fill_bars
        if after_fill and (when in ("fills", "sections") or rules_5(self.settings)):
            steps.append(0)             # (rules 5: after every fill, whatever When is, but Never; Russell, 25 Oct 2026)
        if when == "sections":
            steps += [(t - bar.start) // STEP for t in self.section_starts
                      if bar.start <= t < bar.end and (t - bar.start) % STEP == 0]
        elif when.startswith("every_"):
            if bar.index % int(when.split("_")[1]) == 0:
                steps.append(bar.crash_step if bar.index == 0 and bar.crash_step is not None else 0)
        elif when == "accents":
            steps += [int(round((t - bar.start) / float(STEP))) for t in self.accent_ticks if bar.start <= t < bar.end]
        rng = self._rng("crash", bar)
        for step in sorted(set(st for st in steps if 0 <= st < bar.steps)):
            others.append((step, CRASH, _velocity(106, self.settings["intensity"], rng), ACCENT))
        return others

    def _crash_which(self, hits, which):
        notes = dict(pp.WHICH).get(which, (CRASH,))
        out = []
        for h in hits:
            # (FILL: rules 9, the crash a fill's free hand plays; no older fill had one)
            if h[1] in (CRASH, CRASH2) and h[3] in (GROOVE, ACCENT, HAND, FILL):
                out.append((h[0], notes[self.crash_turn % len(notes)], h[2], h[3]))
                self.crash_turn += 1
            else:
                out.append(h)
        return out

    @staticmethod
    def _hand_made(bar, hits, voices, steps, fill_start, thinned=(), roll_sounds=None, fill_keeps=None):
        """The piece's own steps instead of what the style plays. What comes on top by itself stays: fills, rolls,
        crashes where the region starts and after fills, kicks on chord changes and on the followed track's hits. In a
        bar with a fill, the fill takes over from where it starts, except the sounds the style keeps playing through
        a fill (the kick, the hi-hats, the ride and the shaker); a trap hi-hat roll takes over the two steps it
        fills, from the steps of its own sound (roll_sounds; rules 4: an open hi-hat set by hand there stays, as it
        did when the open hi-hat was a piece of its own) or of every sound of the piece (None: before rules 4).
        fill_keeps: the sounds that keep playing through a fill (None: FILL_KEEPS; rules 7 adds the percussion, a
        second player's, _SECOND_PLAYER)."""
        kept = [h for h in hits if h[1] not in voices or h[3] in (FILL, ROLL, CHOKE) + OVERLAYS]
        rolls = [h[0] for h in hits if h[1] in voices and h[3] == ROLL]
        rolled = (min(rolls), min(rolls) + 2) if rolls else (0, 0)
        if roll_sounds is None:
            roll_sounds = voices
        keeps = FILL_KEEPS if fill_keeps is None else fill_keeps
        pattern = steps["bars"][bar.pattern_index % len(steps["bars"])]
        kept += [(step, sound, velocity, HAND) for step, velocity, sound in pattern
                 if (fill_start is None or step < fill_start or sound in keeps) and (step, sound) not in thinned
                 and not (rolled[0] <= step < rolled[1] and sound in roll_sounds)]
        return kept


CHOKE = "choke"                  # the silent pedal note that closes a half-open hi-hat
RIM_BELOW_RULES_1 = 35           # rules 1: Intensity below this went to the rim
GHOST_LOUDNESS = 50              # a snare softer than this stays on the snare when the rim click is on (a ghost note)
OVERLAYS = (ACCENT, CHORD_KICK, FOLLOWED)    # what comes on top of a piece's steps by itself
OUTSIDE_THE_GROOVE = (FILL, ACCENT, CHOKE)    # what a piece that is off still plays (rules 2): fills, crashes and the
                                              # pedal closing a half-open hi-hat of a build
FILL_KEEPS = (KICK, HAT, OPEN_HAT, RIDE, PEDAL, SHAKER, FORGE_SHAKER)   # what keeps playing through a fill


# A drummer has two hands (Russell, 10 Oct 2026: "a drummer doesn't play a hi-hat and a crash cymbal at the same time
# when hitting the snare drum"). In the styles a real drummer plays (not the drum machines of dubstep, house and trap,
# nor the hand percussion styles), at most two hand sounds start together, and a crash takes the place of the hi-hat
# or ride the same hand was keeping time on. The feet (kick, hi-hat pedal) are free. Hand-made steps are kept as set.
LIVE_DRUMMER_STYLES = pp.LIVE_DRUMMER_STYLES
_CRASHES = (CRASH, CRASH2, SPLASH, CHINA)
_TIMEKEEPING = (HAT, OPEN_HAT, RIDE, RIDE_BELL, pp.RIDE2)
_HAND_ORDER = [(_CRASHES, 0), ((SNARE, SNARE2, RIM), 1), ((TOM_HIGH, TOM_MID, TOM_LOW, TOM_FLOOR), 2),
               ((RIDE, RIDE_BELL, pp.RIDE2), 3), ((HAT, OPEN_HAT), 4), ((COWBELL, TAMBOURINE, CLAVES), 5)]
_HAND_RANK = {note: rank for notes, rank in _HAND_ORDER for note in notes}
# Rules 7 (Russell, 25 Oct 2026: "a percussion sound you turn on always plays, as if a second player had it"): the
# Percussion piece's sounds (shaker, tambourine, cowbell, maracas, claves) and the Congas and bongos are not the
# drummer's hands. They are never left out for the two hands (_two_hands), never take a hand from the hi-hat or the
# ride, and play on through the drummer's fills. Until then the cowbell, the tambourine and the claves were a hand, the
# last one kept (in rock a tambourine on two and four, with the snare and the hi-hat there, was never heard), a step
# of them set by hand took the hi-hat's hand, and of these sounds only the shaker and the tambourine played on
# through a fill, half of their notes.
_SECOND_PLAYER = frozenset(pp.PIECE_BY_KEY["percussion"].voices + pp.PIECE_BY_KEY["hand_drums"].voices)


def _one_hat_a_step(hits):
    """Rules 3 (the review, 23 Oct 2026): where the open hi-hat plays, the closed one does not on the same step (a
    groove played both, and from Intensity 70 the closed one turned open and was left out, so the notes changed with
    how hard it played). A step you set by hand stays: the other one gives way to it."""
    opens = {h[0]: h[3] == HAND for h in hits if h[1] == OPEN_HAT}
    closed_by_hand = {h[0] for h in hits if h[1] == HAT and h[3] == HAND}
    kept = []
    for h in hits:
        if h[1] == HAT and h[0] in opens and h[3] != HAND:
            continue
        if h[1] == OPEN_HAT and h[3] != HAND and h[0] in closed_by_hand:
            continue
        kept.append(h)
    return kept


def _hat_wash(table):
    """Rules 7: whether the pattern the hand plays opens the hi-hat on every stroke (a wash): its open hi-hat plays on
    every beat, as hard rock's does on every eighth note (variations 1 and 5) or on every beat with no closed hi-hat
    (variation 4, and the Hi-hat's pattern "open on every beat"), so the foot on two and four always lands with it.
    Funk and pop open it on some strokes only: there the foot waits for it (_the_foot_waits), unless How open the
    hi-hat is opens every stroke (_KitPieces.wash). table: the rows the hand plays ({voice: (chances, ...)})."""
    row = table.get(OPEN_HAT)
    return bool(row) and all(row[0][place] > 0 for place in range(0, 16, 4))


def _foot_places(hits):
    """The places where the Hi-hat pedal's foot plays (not the silent note that closes a half-open hi-hat)."""
    return {round(float(h[0]), 6) for h in hits if h[1] == PEDAL and h[3] != CHOKE}


def _heard_places(hits, halves, lock):
    """Rules 7 (_KitPieces._open_hats): the places where the half-open hi-hats hits[k], k in halves, are heard: once
    the triplet feel (lock, _triplet_lock; None: no triplet feel) has moved the hi-hats, none for one it leaves out.
    The hi-hats themselves are moved later, with everything else; their silent closing notes are placed when the bar
    is done (_KitPieces.closing_notes)."""
    if lock is None:
        return {round(float(hits[k][0]), 6) for k in halves}
    halves = set(halves)
    tagged = [h + (k,) for k, h in enumerate(hits) if h[1] in (HAT, PEDAL, OPEN_HAT)]
    return {round(float(it[0]), 6) for it in lock(tagged) if it[4] in halves}


def pedal_heard(settings, meter=None):
    """For the Hi-hat pedal's Kit pieces line (player_pieces.describe_piece): what its foot is heard playing, worked
    out from eight bars of the region's groove with no fills in the region's meter (meter: its first bar's
    (numerator, denominator); None: four four; the sixth review, 26 Oct 2026). {"beats": the beats of the bar its foot
    plays when it has nothing to wait for, counted as the line counts them (_beat_counts; Russell, 26 Oct 2026, "Name
    the real beats"; [] where it rests), "waits": rules 7, whether it waits for an open hi-hat (_the_foot_waits) on
    every one of them ("every"), on some ("some") or on none (None), against the same with the hi-hat off, where the
    foot never waits (its own random choices are the same), "hat": "half-open" where How open the hi-hat is half
    open, else "open"}."""
    from .timeline import Timeline
    settings = clean_settings(settings)
    timeline = Timeline()
    if meter and tuple(meter) != (4, 4):
        timeline.set_time_signature(1, int(meter[0]), int(meter[1]))
    length = 8 * timeline.ticks_per_bar(1)
    groove = dict(settings, fills=0, follow="none")

    def feet(chosen):
        notes = perform(chosen, 0, length, timeline, [], None, ()).notes
        return [n.tick for n in notes if n.pitch == PEDAL and n.velocity > 1]

    heard = planned = feet(groove)
    waits = None
    if rules_7(settings):
        pieces = copy.deepcopy(groove.get("pieces") or {})
        pieces["hat"] = dict(pieces.get("hat") or {}, on=False)
        planned = feet(dict(groove, pieces=pieces))
        if planned and len(heard) < len(planned):
            waits = "some" if heard else "every"
    first = _bars(timeline, 0, length)[0]
    steps = sorted({(t - first.start) // STEP for t in planned if first.start <= t < first.end})
    hat = pp.piece_settings(settings, "hat")
    word = "half-open" if _KitPieces._openness(hat["openness"], settings["intensity"]) == "half" else "open"
    return {"beats": _beat_counts(first, steps), "waits": waits, "hat": word}


def _beat_counts(bar, steps):
    """The beats of the bar these sixteenths are on, counted as the Kit pieces line counts them: by the bar's own
    beats (quarter notes in 4/4, 3/4, 2/2 and 3/2, dotted quarters in 6/8, 9/8 and 12/8, the eighths' groups in 5/8 and
    7/8); where one falls between them, by the meter's own note (the eighths of 3/8); else by the sixteenth."""
    starts = [first for first, _length in bar.pulses]
    if all(step in starts for step in steps):
        return [starts.index(step) + 1 for step in steps]
    unit = max(1, 16 // bar.meter[1])
    if all(step % unit == 0 for step in steps):
        return [step // unit + 1 for step in steps]
    return [step + 1 for step in steps]


def _no_closing_note_alone(hits):
    """Rules 7 (25 Oct 2026: "do not place it where no hi-hat is left"): the silent pedal note that closes a half-open
    hi-hat goes with its hi-hat when something leaves that hi-hat out after it was placed (the two hands, a fill
    taking both hands, a crash taking the hand), so steps set as shown, which have no hi-hat there, play the same. Its
    hi-hat is a sixteenth before it (a roll's, half a step)."""
    opens = {round(float(h[0]), 6) for h in hits if h[1] == OPEN_HAT}
    return [h for h in hits if not (h[3] == CHOKE and round(float(h[0]) - 1, 6) not in opens
                                    and round(float(h[0]) - 0.5, 6) not in opens)]


def _the_foot_waits(hits, opened=(), wash=False):
    """Rules 7 (Russell, 25 Oct 2026): the Hi-hat pedal waits where the hand plays an open hi-hat. A General MIDI kit
    closes the open hi-hat with the pedal (the one cuts the other off), so where the foot landed with an open hi-hat
    (in funk and pop with the hi-hat open, or half open, on two and four, where the foot is) the open hi-hat was cut
    off at once and never heard. On a step where an open hi-hat plays, whatever opened it (the style, a pattern, How
    open the hi-hat is, a step set by hand), the foot's hit is left out; the silent pedal note that closes a half-open
    hi-hat a sixteenth later is not a hit and stays. A step you set by hand stays and the other gives way, as with the
    closed and the open hi-hat (_one_hat_a_step): a foot set by hand stays and the style's open hi-hat there gives way
    (with the silent note that closed it), an open hi-hat set by hand stays and the style's foot gives way, and where
    both are set by hand both stay. (The hi-hat build into a louder region has no foot.) After the two hands, so the
    foot waits only for an open hi-hat that is heard.
    opened: the Step pattern view's places of the closed hi-hats that are heard open (_KitPieces.opened_in_view; the
    view shows the hi-hat's own sound): the foot waits there too, so its steps show what is heard and steps set the
    same as the style's play the same.
    wash: where the hand opens the hi-hat on every stroke (_KitPieces.wash: hard rock's grooves, the pattern "open on
    every beat", or How open the hi-hat is fully open, in any style; Russell, 25 Oct 2026, "Foot on two and four", and
    for funk and pop "as in hard rock"; the foot was never heard there), the foot does not wait: at the foot's own
    steps (two and four, or wherever the pedal's pattern or its steps play) the foot plays and closes the hi-hat, so
    the hand's open hi-hat there is a closed one at its own loudness (How open the hi-hat is does not open it there,
    _open_hats), and an open hi-hat ringing into that step is closed by the foot; the open hi-hats keep ringing on the
    other strokes. An open hi-hat set by hand stays open, and the style's foot gives way to it, as above. Where the
    hi-hat is only partly open (half open), the foot waits."""
    def place(h):
        return round(float(h[0]), 6)

    if wash:
        at_the_foot = _foot_places(hits)
        hits = [(h[0], HAT, h[2], h[3]) if h[1] == OPEN_HAT and h[3] != HAND and place(h) in at_the_foot else h
                for h in hits]
    opened = set(opened)
    opens = {place(h) for h in hits if h[1] == OPEN_HAT} | opened
    feet = {place(h) for h in hits if h[1] == PEDAL and h[3] == HAND}
    gone = {place(h) for h in hits if h[1] == OPEN_HAT and h[3] != HAND and place(h) in feet}
    still_open = {place(h) for h in hits if h[1] == OPEN_HAT and not (h[3] != HAND and place(h) in feet)}

    def closes_one_gone(at):
        before = [round(at - gap, 6) for gap in (1, 0.5)]
        return any(b in gone for b in before) and not any(b in still_open for b in before)

    kept = []
    for h in hits:
        at = place(h)
        if h[1] == PEDAL and h[3] not in (HAND, CHOKE) and at in opens:
            continue                    # the style's foot waits for the open hi-hat
        if (h[1] == OPEN_HAT or (h[1] == HAT and at in opened)) and h[3] != HAND and at in feet:
            continue                    # a foot set by hand stays: the style's open hi-hat gives way
        if h[1] == PEDAL and h[3] == CHOKE and closes_one_gone(at):
            continue                    # (the silent note that closed it goes with it)
        kept.append(h)
    return kept


def _no_ghost_under_a_stroke(hits):
    """Rules 3 (the review, 23 Oct 2026): no ghost note on a step where the snare (or the rim) is struck anyway, by the
    groove, a fill or by hand: played softly the main stroke goes to the rim and the ghost stayed on the snare, so the
    two took both hands and the ride or hi-hat stopped."""
    struck = {h[0] for h in hits if h[1] in (SNARE, SNARE2, RIM) and h[3] not in (GHOST, ROW_GHOST)}
    return [h for h in hits if not (h[3] in (GHOST, ROW_GHOST) and h[1] in (SNARE, SNARE2, RIM) and h[0] in struck)]


def _hands_on_the_fill(hits):
    """A fill takes both hands (Russell, 23 Oct 2026, 1:26 PM: "when the fills happen ... the ride is still playing
    ... the drummer has two hands, not three hands"; every project, old and new, his choice): from the fill's first
    note to the end of the bar, the hand keeping time leaves the cymbal, so the ride (its bell and the second ride
    too) and the hi-hats played by hand stop. The feet keep going (the kick and the hi-hat's foot pedal), the crash
    comes back on the next bar's first beat. Steps you set by hand on the ride or the hi-hats give way to the fill too,
    as hand-made snare and tom steps always have (_hand_made), so steps set the same as the style's play the same.
    Before, the ride and the hi-hats were among the sounds that kept playing through a fill (FILL_KEEPS), and only
    notes struck at the very same moment were held to two hands."""
    first = _fill_from(hits)
    if first is None:
        return hits
    return [h for h in hits if not (h[0] >= first and h[1] in _TIMEKEEPING and h[3] != FILL)]


def _fill_from(hits):
    """The step of a bar's fill's first note, or None (no fill). The hi-hat build into a louder region is marked as
    a fill too, but it is the hand keeping time, not the fill."""
    starts = [h[0] for h in hits if h[3] == FILL and h[1] not in _TIMEKEEPING]
    return min(starts) if starts else None


def _two_hands(hits, rules3=False, rules7=False):
    """At most two hand sounds start together (see above). Rules 7: the percussion is a second player's
    (_SECOND_PLAYER), so it is not counted: it is never left out, and it takes no hand from another sound."""
    by_time = {}
    for hit in hits:
        by_time.setdefault(round(float(hit[0]), 6), []).append(hit)
    kept = []
    for together in by_time.values():
        if rules3:
            # rules 3: the same sound twice at one moment is one stroke (it took a hand of its own; the review): the
            # louder one, as it is heard, and set by hand when either was
            loudest, yours = {}, set()
            for h in together:
                if h[3] == HAND:
                    yours.add(h[1])
                if h[1] not in loudest or h[2] > loudest[h[1]][2]:
                    loudest[h[1]] = h
            together = [h if h[1] not in yours or h[3] == HAND else h[:3] + (HAND,)
                        for h in together if loudest.get(h[1]) is h]
        hands = [h for h in together if h[1] in _HAND_RANK and not (rules7 and h[1] in _SECOND_PLAYER)]
        if len(hands) < 2 and not any(h[1] in _CRASHES for h in hands):
            kept += together
            continue
        dropped = set()
        crashes = [h for h in hands if h[1] in _CRASHES]
        if crashes:           # the timekeeping hand moves to the crash (kept only when you set both there yourself)
            yours = all(h[3] == HAND for h in crashes)
            dropped |= {id(h) for h in hands if h[1] in _TIMEKEEPING and not (h[3] == HAND and yours)}
        left = [h for h in hands if id(h) not in dropped]
        left.sort(key=lambda h: (h[3] != HAND, _HAND_RANK[h[1]], -h[2]))
        room = max(2, sum(1 for h in left if h[3] == HAND))
        dropped |= {id(h) for h in left[room:] if h[3] != HAND}
        kept += [h for h in together if id(h) not in dropped]
    return kept


_FEET = (KICK, KICK2, PEDAL)


def _two_feet(hits):
    """Rules 7 (the release check, 26 Oct 2026): a drummer has two feet, as it has two hands (_two_hands): at most two
    of the kick, the second kick and the Hi-hat pedal (its silent note closing a half-open hi-hat too) at one moment.
    No style plays the second kick, but steps set by hand can put both kicks on one step where the style keeps its
    foot on the hi-hat (jazz, funk and pop on two and four): three feet at once. There a step set by hand wins over the
    style's own foot, as with the hands: with both kicks set by hand the pedal gives way, and with the pedal set by
    hand a kick of the style's does (the followed track's, a chord change's, a fill's, the one under a crash). With all
    three set by hand the pedal gives way too: a drummer plays the second bass drum with the left foot, the hi-hat's,
    so with both bass drums struck there is no foot left for the hi-hat (its half-open hi-hat rings on there)."""
    by_time = {}
    for h in hits:
        if h[1] in _FEET:
            by_time.setdefault(round(float(h[0]), 6), []).append(h)
    gone = set()
    for together in by_time.values():
        if len({h[1] for h in together}) < 3:
            continue
        pedal = [h for h in together if h[1] == PEDAL]
        style_kicks = [h for h in together if h[1] != PEDAL and h[3] != HAND]
        if style_kicks and any(h[3] == HAND for h in pedal):
            gone |= {id(h) for h in style_kicks}           # the pedal set by hand stays
        else:
            gone |= {id(h) for h in pedal}
    return [h for h in hits if id(h) not in gone] if gone else hits


def _riding_the_crash(bar, hits):
    """An acoustic drummer riding the crash (Russell, 21 Oct 2026: "when the drummer is selected to play a crash
    cymbal then the ride should automatically be disabled ... research an actual drummer"). A drummer keeps time with
    one hand: on the hi-hat, the ride, or, for a big chorus, the crash ("riding the crash", a crash wash). When the
    crash keeps the time in a bar (at least one crash hit for each beat, as the Crash piece's "every beat" and
    "eighth notes" patterns play), that hand is on the crash, so the ride and the hi-hat played by hand stop for that
    bar; the hi-hat pedal (a foot) and steps you set by hand stay. A single crash on a beat already takes the ride's
    or hi-hat's place on that beat (_two_hands)."""
    # (a fill's own cymbals, rules 9, are not the groove keeping time; no older fill had a cymbal in it)
    crashes = sum(1 for h in hits if h[1] in _CRASHES and h[3] not in (ACCENT, FILL))
    if crashes < len(bar.pulses):
        return hits
    return [h for h in hits if not (h[1] in _TIMEKEEPING and h[3] != HAND)]


# the hand-played sounds of the pieces with a tempo limit for sixteenth notes (the hi-hat pedal is a foot)
_SIXTEENTH_VOICES = {"ride": (RIDE, RIDE_BELL, pp.RIDE2), "hat": (HAT, OPEN_HAT)}


def _eighths_when_fast(bar, hits, style_key):
    """Above a piece's tempo limit (player_pieces.SIXTEENTHS_UP_TO; Russell, 21 Oct 2026: no sixteenth notes on the
    ride over 120 beats a minute), the ride and hi-hat keep their eighth notes and leave out the sixteenths squeezed
    between them, whatever made them (the style, a pattern, Complexity, a fill). A hit between the eighths with no
    other hit of the piece a sixteenth away is not a run, and stays. Steps set by hand stay as set."""
    for key, voices in _SIXTEENTH_VOICES.items():
        if not pp.too_fast_for_sixteenths(key, style_key, bar.tempo):
            continue
        places = [float(h[0]) for h in hits if h[1] in voices and h[3] != CHOKE]

        def in_a_run(step):
            whole = int(step)
            between = step != whole or not 0 <= whole < bar.steps or bar.map[whole] % 2 == 1
            return between and sum(1 for other in places if abs(other - step) < 1.01) > 1

        hits = [h for h in hits if not (h[1] in voices and h[3] not in (HAND, CHOKE) and in_a_run(float(h[0])))]
    return hits


def _perform_drums(settings, bars, chord_spans, hits_in, follow, rng_for, section_starts=(), for_steps=False,
                   next_intensity=None, kit_levels=None):
    """for_steps: for the Step pattern view, the performance as heard but with no fills (each bar's random choices
    are made exactly as they are heard, so everything else stays the same), no swing, and each piece's own sounds.
    next_intensity: the Intensity of the drummer region straight after this one on the track (None: there is none);
    a louder one makes the hi-hat build into it."""
    style_key = settings["style"]
    fills_amount = settings["fills"] / 100.0
    fill_size = settings.get("fill_complexity", 50) / 100.0
    feel = random.Random(_seed(settings, "feel"))          # this performance's own touches (Reforge changes them)
    hat_accents = feel.choice(HAT_ACCENTS)
    pickups = feel.choice((0.0, 0.1, 0.2)) * min(1.0, settings["complexity"] / 50.0)   # an extra kick before a beat
    swing = 0 if for_steps else settings["swing"]
    grid = swing_grid(settings)
    table = pp.style_table(style_key, settings["variation"], _DRUM_STYLES)
    kit = _KitPieces(settings, style_key, table, hits_in, follow, section_starts, for_steps, kit_levels)
    rules_now = new_rules(settings)
    chosen_intensity = settings["intensity"]
    builds_at_all = rules_now and style_key in HAT_BUILD_STYLES and chosen_intensity < 100 and not for_steps
    # no hi-hat playing (turned off by hand, or off for the ride): nothing to build (Russell); a groove with no hi-hat
    # of its own still builds on it, as it did before its hi-hat was said to be off when not in the groove
    builds_at_all = builds_at_all and pp.piece_settings(settings, "hat")["on"]
    if kit.old_hat_own is not None and pp.piece_settings(settings, "hat").get("old_off") == "closed":
        builds_at_all = False       # (rules 1 to 3: the old Closed hi-hat was off, and it was the one that built)
    builds_up = (builds_at_all and next_intensity is not None and next_intensity - chosen_intensity >= BUILD_RISE)
    if rules_now:
        settings = dict(settings, intensity=drum_intensity(settings["intensity"]))   # how hard the notes are played
    kit.settings = settings
    rules3 = rules_3(settings)
    rules8 = rules_8(settings)
    rules9 = rules_9(settings)
    region_start = bars[0].start if bars else 0
    # rules 7: the percussion a second player plays (_SECOND_PLAYER), in the styles a real drummer plays
    second_player = _SECOND_PLAYER if rules_7(settings) and style_key in LIVE_DRUMMER_STYLES else frozenset()
    changing = _changes_only(chord_spans) if rules3 else chord_spans
    if rules_4(settings):
        # a chord change off the grid is heard at the next sixteenth (_changes_on_the_grid, as the bass, keys,
        # synth and guitar play it), so the kick on it lands there too instead of nowhere
        changing = _changes_only(_changes_on_the_grid(chord_spans, bars))
    changing = _ChordSpans(changing)          # (each bar finds the chord changes inside it at once)
    notes = []
    fill_bars = []
    followed = _followed(hits_in, bars, settings) if follow else []
    matched = set()
    for bar in bars:
        rng = rng_for(bar.index)
        hits = kit.three_eight_foot(bar, kit.groove(bar, _drum_bar(bar, style_key, table, settings, rng)))
        if rules_now and style_key in LIVE_DRUMMER_STYLES:
            # only on pieces still playing the style's own pattern: a pattern chosen or steps made by hand stay as set
            own = lambda key: kit.full[key]["pattern"] == "style" and not kit.full[key]["steps"]  # noqa: E731
            if kit.old_hat_own is not None:         # rules 1 to 3: as the old Closed hi-hat was (_old_hat_pieces)
                own = lambda key, was=own: kit.old_hat_own if key == "hat" else was(key)  # noqa: E731
            hits = _performance_touches(bar, hits, hat_accents if own("hat") else HAT_ACCENTS[0],
                                        pickups if own("kick") and kit.full["kick"]["busy"] >= pp.BUSY_DEFAULT
                                        else 0.0, kit.rng_named("touches", bar), settings["intensity"],
                                        _linear(settings))
        fill_start = None
        stopped = None                  # rules 9: where a fill that plays the kick itself starts (None: it does not)
        thinned = set()
        # Fill amount (Russell, 10 Oct 2026): 0 no fills, 100 a fill in every bar; between, the ends of phrases first
        # (every 4 bars, more likely at 8 and at the region's end), then every second bar, then every bar
        if rules_now:
            chance = fill_chance(bar, fills_amount)
        else:                                       # rules 1: the ends of phrases only
            phrase_end = bar.phrase_position == 3 or bar.last_in_region
            chance = (fills_amount * (1.4 if (bar.index % 8 == 7 or bar.last_in_region) else 0.9)
                      if phrase_end else 0.0)
        if chance > 0 and rng.random() < chance:
            if rules_now:
                start = _fill_start(bar, fill_size, rng, rules3)
            else:
                start = bar.steps // 2 if (rng.random() < 0.6 or fills_amount < 0.6) else 0
                start = max(0, min(bar.steps - 2, start + (bar.steps // 4 if rng.random() < 0.4 else 0)))
            # (rules 7: the percussion is a second player's, _SECOND_PLAYER, and all of it plays on through the
            # drummer's fill; the same random numbers are drawn, so the fill and the rest of the bar stay as they were)
            filled = [h for h in hits if h[0] < start or h[1] in FILL_KEEPS or h[1] in second_player]
            kept_through = [h for h in filled if not (h[0] >= start and h[1] in (HAT, OPEN_HAT, SHAKER, FORGE_SHAKER)
                                                      and rng.random() < 0.5 and h[1] not in second_player)]
            thinned = {(h[0], h[1]) for h in filled if h not in kept_through}
            filled = kept_through
            fill = _drum_fill_8 if rules8 else (_drum_fill if rules_now else _drum_fill_rules_1)
            # rules 3: the fill ends where the region does (in a region ending partway through a bar it was cut off)
            played = _played_bar(bar) if rules3 else bar
            if rules9:
                # rules 9: the fills as drummers orchestrate them (_drum_fill_9). A fill that plays the kick itself
                # (a stop break, the hands and the feet in turn, flams with the kick after them) takes the groove's
                # own kick out from where it starts; the others are played over it, as before.
                ends_section = bar.last_in_region or any(bar.start < tick <= bar.end and tick > region_start
                                                         for tick in (section_starts or ()))
                fill_hits, own_feet = _drum_fill_9(played, style_key, settings, rng, start, ends_section,
                                                   *kit.fill_cymbal)
                if own_feet:
                    filled = [h for h in filled if h[0] < start or h[1] not in (KICK, KICK2)]
                    stopped = start
            else:
                fill_hits = fill(played, style_key, settings, rng, start)
            filled += [(step, note, velocity, FILL) for step, note, velocity in fill_hits]
            if not rules3 or fill_hits:
                fill_bars.append(bar.number)
            if not for_steps:
                hits = filled
                fill_start = start
        # the last two bars before a louder region: the hi-hat builds into it, opening gradually (Russell)
        from_end = len(bars) - 1 - bar.index
        if builds_up and from_end < BUILD_BARS:
            length = min(BUILD_BARS, len(bars))
            which = length - 1 - from_end                  # 0: the build's first bar
            hits = [h for h in hits if h[1] not in (HAT, OPEN_HAT, PEDAL)]
            if rules3:
                # the hand keeping time moves to the building hi-hat: the ride stops (it played on top of the build;
                # the review, 23 Oct 2026); ride steps set by hand stay as set
                hits = [h for h in hits if not (h[1] in _RIDES and h[3] != HAND)]
            thinned = set(thinned) | {(st, sound) for st in range(bar.steps) for sound in (HAT, OPEN_HAT, PEDAL)}
            places = list(range(0, _played_steps(bar) if rules3 else bar.steps, 2))   # rules 3: in the bar played
            built = _build_hits([(step, (which + (k + 1) / float(len(places))) / length, 2)
                                 for k, step in enumerate(places)], settings["intensity"],
                                kit.rng_named("region build", bar))
            # a fill in the bar: the building hi-hat stops where the fill starts (both hands on the drums; Russell,
            # 23 Oct 2026, every project)
            first = _fill_from(hits) if style_key in LIVE_DRUMMER_STYLES else None
            hits += [h for h in built if first is None or h[0] < first]
        # a crash on the region's first beat, and after a fill (rules 5: every drummer; Russell, 25 Oct 2026: "think
        # of an actual drummer, a lot of fills have crashes ... when there's fills, there should always be a crash,
        # always"; until then jazz and the hand percussion styles played none)
        if style_key not in ("hand_percussion", "shakers", "jazz") or rules_5(settings):
            if bar.crash_step is not None:
                hits.append((bar.crash_step, CRASH, _velocity(105, settings["intensity"], rng), ACCENT))
            elif bar.index > 0 and (bar.number - 1) in fill_bars:
                crash = CRASH if rng.random() < 0.7 else CRASH2
                if rules3:
                    # rules 3: the crash (the Crash piece's Which is "crash 1" unless you choose otherwise; 3 times in
                    # 10 it was the second crash, and on the Forge Dubstep and Trap kits a reverse-cymbal swell); the
                    # same random numbers, so the rest of the bar stays as it was
                    crash = CRASH
                hits.append((0, crash, _velocity(108, settings["intensity"], rng), ACCENT))
                if style_key == "dubstep" and fills_amount > 0.5:
                    hits.append((0, FORGE_IMPACT, _velocity(100, settings["intensity"], rng), ACCENT))
            # rules 6 (Russell, 25 Oct 2026, from a heavy metal drummer: "when a fill comes in and there's a crash
            # there needs to be the bass pedal too"): a kick lands under every such crash, see
            # _KitPieces.kick_under_the_crash (in finish: after the Crash's When, Follow and the Kick's own settings)
        if style_key == "dubstep" and bar.last_in_region and fills_amount > 0.6 and bar.steps >= 16:
            hits.append((0, FORGE_RISER, _velocity(90, settings["intensity"], rng), ACCENT))
        # the chord track: a kick on every chord change (when following the chord track)
        if settings["follow"] == "chords":
            for start, _end, _change in _spans_from(changing, bar.start, bar.end):
                if bar.start <= start < bar.end and (start - bar.start) % STEP == 0:
                    step = (start - bar.start) // STEP
                    if not any(h[0] == step and h[1] in (KICK, KICK2) for h in hits):
                        hits.append((step, KICK, _velocity(105, settings["intensity"], rng), CHORD_KICK))
        # Follow: the kick locks to the followed part's accents. Rules 7 (Russell, 25 Oct 2026): in a bar where the
        # followed track is silent (not one hit of it), the drummer plays its own groove there, its kicks as they are;
        # until then each kick there stayed only with the chance 100 less the Follow amount (about a third of them at
        # 70), scattered, with nothing to lock to. A bar with a hit of the followed track follows it as before.
        silent = rules_7(settings) and not any(bar.start <= h.tick < bar.end for h in hits_in)
        if follow and not silent:
            amount = settings["follow_amount"] / 100.0
            in_bar = [h for h in followed if bar.start <= h.tick < bar.end]
            kicks = [h for h in hits if h[1] in (KICK, KICK2)]
            others = [h for h in hits if h[1] not in (KICK, KICK2)]
            kept_kicks = []
            for kick in kicks:
                tick = bar.start + kick[0] * STEP
                near = any(abs(h.tick - tick) <= STEP // 2 for h in in_bar)
                # rules 9: a fill's own kicks are part of its figure (the feet of the hands and the feet in turn,
                # the kick after a flam, a stop break's kick) and stay whatever the Follow amount. Until 0.9.13 they
                # were thinned out with the groove's, so at Follow amount 100 such a fill lost its feet.
                if near or (rules9 and kick[3] == FILL) or rng.random() >= amount:
                    kept_kicks.append(kick)
            placed = []
            for accent in in_bar:
                if rng.random() < amount:
                    step = (accent.tick - bar.start) / float(STEP)
                    if abs(step - round(step)) * STEP <= 30:
                        step = float(round(step))
                    kept_kicks = [k for k in kept_kicks if abs(k[0] - step) > 0.5]
                    placed.append((step, KICK, _velocity(80 + 40 * accent.weight, settings["intensity"], rng),
                                   FOLLOWED))
                    matched.add(accent.tick)
            # fills and toms step aside where the followed part hits
            others = [h for h in others if not (bar.number in fill_bars and h[1] in (SNARE, TOM_HIGH, TOM_MID, TOM_LOW,
                                                                                    TOM_FLOOR)
                                                and any(abs(bar.start + h[0] * STEP - a.tick) < STEP // 2
                                                        for a in in_bar))]
            hits = others + kept_kicks + placed
        kit.stopped = None if for_steps else stopped
        hits = kit.finish(bar, hits, fill_start, fill_bars, thinned if not for_steps else ())
        if style_key in LIVE_DRUMMER_STYLES:
            hits = _hands_on_the_fill(hits)
        hits = kit.ghost_loudness(hits)
        if rules_now:                           # (older regions play as they did until they are changed)
            hits = _eighths_when_fast(bar, hits, style_key)
            if style_key in LIVE_DRUMMER_STYLES and not for_steps:   # acoustic drummers only, not drum machines
                hits = _riding_the_crash(bar, hits)
        # eighth swing's triplet feel, the Step pattern view too (it shows where the notes are heard), before the two
        # hands, so a note that joins the "and" still finds only two hands there
        # (rules 7: the Step pattern view counts a closed hi-hat that is heard open as the open one, sound_as_heard)
        sound = kit.sound_as_heard(bar, hits) if for_steps and rules_7(settings) else (lambda h: h[1])
        hits = _triplet_lock(hits, bar, settings["swing"], grid, sound, stays=lambda h: h[3] == CHOKE)
        if grid == 4 and settings["swing"] >= TRIPLET_LOCK_FROM:   # a fill's doubled 32nds have no place in triplets
            # (rules 8: a flam's grace note is no doubled note: it stays with its stroke)
            graces = _graces(hits) if rules8 else {}
            hits = [h for h in hits if not (h[3] == FILL and h[0] != int(h[0])) or (h[0], h[1]) in graces]
        if rules3:
            hits = _no_ghost_under_a_stroke(_one_hat_a_step(hits))
        if style_key in LIVE_DRUMMER_STYLES:        # the Step pattern view too: it shows what is heard
            hits = _two_hands(hits, rules3, rules_7(settings))
        if rules_7(settings):           # (wherever the foot plays; the Step pattern view too: it shows what is heard)
            hits = kit.two_feet(hits)
            hits = _no_closing_note_alone(_the_foot_waits(hits, kit.opened_in_view(bar, hits) if for_steps else (),
                                                          kit.wash))
            # (the half-open hi-hats' silent notes, once the bar is done; none where both kicks take both feet)
            hits = kit.two_feet(kit.closing_notes(bar, hits))
        graces = _graces(hits) if rules8 and style_key in LIVE_DRUMMER_STYLES else {}
        for step, note, velocity, origin in hits:
            tick = _swing_tick(bar, step, swing, grid)
            if (step, note) in graces:
                # rules 8: a flam's grace note is as long before its stroke wherever the swing puts the stroke (notes
                # between the sixteenths are not swung, so it was left far before a stroke that swung late)
                stroke = graces[(step, note)]
                tick = max(bar.start, _swing_tick(bar, stroke, swing, grid) - int(round((stroke - step) * STEP)))
            if tick >= bar.end:
                continue
            length = 480 if note in (CRASH, CRASH2, RIDE, CHINA, OPEN_HAT, FORGE_IMPACT, FORGE_RISER) else STEP
            if origin == CHOKE:
                length = 30
            notes.append(Note(tick, length, note, velocity))
    return _tidy(notes), fill_bars, len(followed), len(matched)


# ----------------------------------------------------------------------
# pitches: chords to notes
# ----------------------------------------------------------------------
def _in_range(pc, low, high):
    """The lowest note with pitch class `pc` at or above `low` (wrapping down if it passes `high`)."""
    note = low + ((pc - low) % 12)
    while note > high:
        note -= 12
    return note


class _ChordSpans(tuple):
    """A performance's chord spans [(from tick, to tick, change)], in their order, with what finding them needs worked
    out once (the random-edit tester, 26 Oct 2026: every note looked through every span for its chord, and every bar
    through every span for the changes inside it, so a long region in a long song with a chord track took time that
    grew with the square of its length: about a minute at 9999 bars). _chord_at, _next_chord and _spans_from find
    exactly what looking through the spans in order finds."""

    def __new__(cls, spans):
        self = tuple.__new__(cls, spans)
        self.starts = [span[0] for span in self]
        self.in_order = all(a <= b for a, b in zip(self.starts, self.starts[1:]))
        # (in order, each ending by the time the next starts, as chordtrack.spans makes them: a tick can then only be
        # in the last span starting at or before it)
        self.apart = self.in_order and all(span[1] <= after for span, after in zip(self, self.starts[1:]))
        self.latest = []                          # the latest start so far, span by span (_next_chord)
        for start in self.starts:
            self.latest.append(start if not self.latest or start > self.latest[-1] else self.latest[-1])
        return self


def _spans_from(chord_spans, low, high):
    """The spans starting from `low` to `high` (both included), in their order, where they are _ChordSpans in order of
    their starts; otherwise all of them. Each caller still tests where a span starts, so it finds the same spans."""
    if isinstance(chord_spans, _ChordSpans) and chord_spans.in_order:
        return chord_spans[bisect.bisect_left(chord_spans.starts, low):bisect.bisect_right(chord_spans.starts, high)]
    return chord_spans


class _ChangeTicks(frozenset):
    """The ticks where the chord changes, with the same ticks in order, so a bar finds the ones inside it at once."""

    def __new__(cls, ticks):
        self = frozenset.__new__(cls, ticks)
        self.in_order = sorted(self)
        return self


def _ticks_from(ticks, low, high):
    """The ticks from `low` to `high` (both included) where they are _ChangeTicks; otherwise all of them (each caller
    still tests where a tick is, as with _spans_from)."""
    if isinstance(ticks, _ChangeTicks):
        return ticks.in_order[bisect.bisect_left(ticks.in_order, low):bisect.bisect_right(ticks.in_order, high)]
    return ticks


def _chord_at(chord_spans, tick):
    if isinstance(chord_spans, _ChordSpans) and chord_spans.apart:
        k = bisect.bisect_right(chord_spans.starts, tick) - 1        # (the one span that can hold the tick)
        if k >= 0 and tick < chord_spans[k][1]:
            return chord_spans[k][2]
    else:
        for start, end, change in chord_spans:
            if start <= tick < end:
                return change
    return chord_spans[-1][2] if chord_spans else chordtrack.ChordChange(0, 0)


def _next_chord(chord_spans, tick):
    if isinstance(chord_spans, _ChordSpans):
        k = bisect.bisect_right(chord_spans.latest, tick)            # (the first span starting after the tick)
        return chord_spans[k][2] if k < len(chord_spans) else None
    for start, _end, change in chord_spans:
        if start > tick:
            return change
    return None


def _voicing(change, low, high, extensions, previous=None, rng=None):
    """Chord tones from low to high, as a hand would play them: the inversion nearest the previous voicing
    (now and then the next nearest, which is what makes a reforged part voice its chords differently)."""
    intervals = list(change.intervals())
    if extensions >= 0.6 and len(intervals) == 3 and change.quality in ("major", "minor"):
        intervals.append(14)       # add a ninth
    if extensions >= 0.8 and change.quality == "major" and 11 not in intervals:
        intervals.append(11 if change.root % 12 in (0, 5) else 10)
    candidates = []
    for base in range(low, low + 12):
        if base % 12 != change.root % 12:
            continue
        for inversion in range(len(intervals)):
            notes = sorted((base + iv + (12 if k < inversion else 0)) for k, iv in enumerate(intervals))
            notes = [n for n in notes if n <= high]
            if len(notes) >= min(3, len(intervals)):
                candidates.append(notes)
    if not candidates:
        root = _in_range(change.root, low, high)
        return [root + iv for iv in intervals if root + iv <= high + 12]
    centre = sum(previous) / float(len(previous)) if previous else (low + high) / 2.0
    ranked = sorted(candidates, key=lambda v: abs(sum(v) / float(len(v)) - centre))
    if rng is not None and len(ranked) > 1 and rng.random() < 0.3:
        return ranked[1]
    return ranked[0]


def _added_tones(change, extensions, key_notes):
    """Rules 3: the chord's intervals with the ninth and seventh Complexity adds, only where they are notes of the key
    (the review, 23 Oct 2026: a seventh was chosen as if every song were in C major, so D major got a C natural)."""
    intervals = list(change.intervals())

    def in_key(interval):
        return not key_notes or (change.root + interval) % 12 in key_notes

    if extensions >= 0.6 and len(intervals) == 3 and change.quality in ("major", "minor") and in_key(14):
        intervals.append(14)       # add a ninth
    if extensions >= 0.8 and change.quality == "major":
        for seventh in (11, 10):   # the major seventh where the key has it, else the flat seventh
            if in_key(seventh):
                intervals.append(seventh)
                break
    return intervals


def _voicing_rules_3(change, low, high, extensions, previous=None, rng=None, key_notes=None):
    """Rules 3 (the review, 23 Oct 2026): chord tones from low to high, every inversion inside the register (one that
    starts below `low` and turns upward too: B flat seven at 60 to 79 is D F A flat B flat), voicings with every
    chord tone first, then the added ninth and seventh; among those the inversion nearest the previous voicing (now
    and then the next nearest). Before, a voicing could leave out the chord's third or seventh."""
    intervals = _added_tones(change, extensions, key_notes)
    core = {(change.root + iv) % 12 for iv in change.intervals()}
    wanted = {(change.root + iv) % 12 for iv in intervals}
    candidates = []
    for base in range(low - 24, high + 1):
        if base % 12 != change.root % 12:
            continue
        for inversion in range(len(intervals)):
            notes = sorted((base + iv + (12 if k < inversion else 0)) for k, iv in enumerate(intervals))
            notes = [n for n in notes if low <= n <= high]
            if len(notes) >= min(3, len(intervals)) and notes not in candidates:
                candidates.append(notes)
    if not candidates:
        root = _in_range(change.root, low, high)
        return sorted(root + iv for iv in intervals if root + iv <= high + 12)
    centre = sum(previous) / float(len(previous)) if previous else (low + high) / 2.0

    def missing(voicing):
        found = {n % 12 for n in voicing}
        return len(core - found), len(wanted - found)

    ranked = sorted(candidates, key=lambda v: (missing(v), abs(sum(v) / float(len(v)) - centre)))
    best = [v for v in ranked if missing(v) == missing(ranked[0])]
    if rng is not None and len(best) > 1 and rng.random() < 0.3:
        return best[1]
    return best[0]


def _power_chord(change, low=40, high=52, rules3=False):
    """Root, fifth and octave. Rules 3: the chord's own fifth (the flat fifth of a diminished or half-diminished
    chord, the sharp fifth of an augmented one), not always the perfect fifth (the review, 23 Oct 2026)."""
    root = _in_range(change.root, low, high)
    return [root, root + (_fifth(change.intervals()) if rules3 else 7), root + 12]


def _guitar_chord(change, low=40, rules3=False):
    """Up to six strings: root, fifth, octave, third, fifth, root (an open-position shape). Rules 3 (the review,
    23 Oct 2026): a seventh, sixth or ninth chord plays its seventh, sixth or ninth on the third string instead of the
    doubled root, and a power chord (root and fifth) doubles no string."""
    root = _in_range(change.root, low, low + 11)
    intervals = change.intervals()
    third = intervals[1] if len(intervals) > 1 else 4
    fifth = 7 if 7 in intervals else (intervals[2] if len(intervals) > 2 else 7)
    shape = [0, fifth, 12, 12 + third, 12 + fifth, 24]
    if rules3:
        if len(intervals) == 2:                        # root and fifth only
            shape = [0, fifth, 12, 12 + fifth, 24]
        elif len(intervals) > 3:
            shape = [0, fifth, intervals[3], 12 + third, 12 + fifth, 24]
        shape = sorted(set(shape))
    return [root + i for i in shape if root + i <= 79]


# ----------------------------------------------------------------------
# melodic players
# ----------------------------------------------------------------------
def _style_rhythm(player, style, bar, settings, rng):
    """[(step, length in steps, accent 0 to 1, role)] for one bar. role picks the pitch:
    "root", "fifth", "octave", "approach", "chord", "arp" or "ghost"."""
    steps = bar.steps
    half = bar.half                          # the beat nearest the middle (8 in 4/4)
    place = bar.map                          # each sixteenth's place in a 4/4 groove (0 to 15)
    on_beat = bar.beats.__contains__         # in every meter, not only every fourth sixteenth
    # Complexity alone decides how many notes there are; intensity only how hard they are played (Russell,
    # 9 Oct 2026: "the intensity is just supposed to change the velocity"). Where intensity used to choose (half
    # notes or whole notes, eighths or sixteenths), complexity now does, at a point that keeps the default settings
    # playing the same rhythm.
    c = settings["complexity"] / 100.0
    events = []
    if player == "bellows":
        if style == "roots":
            events.append((0, steps if c < 0.35 else half, 1.0, "root"))
            if c >= 0.35:
                events.append((half, steps - half, 0.85, "fifth" if rng.random() < c else "root"))
        elif style == "eighths":
            for s in range(0, steps, 2):
                role = "root"
                if place[s] % 4 == 2 and rng.random() < 0.6 * c:
                    role = "octave"
                if s == steps - 2 and rng.random() < c:
                    role = "approach"
                events.append((s, 2, 1.0 if on_beat(s) else 0.8, role))
        elif style == "funk":
            pattern = [1, 0, 0, .5, 0, 0, .6, .4, 0, .3, .8, 0, 0, .5, 0, .4]
            for s in range(steps):
                p = pattern[place[s]] * (0.6 + 0.8 * c) if pattern[place[s]] < 1 else 1.0
                if rng.random() < p:
                    role = rng.choice(["root", "root", "octave", "fifth"]) if s else "root"
                    events.append((s, 1 if s % 2 else 2, 1.0 if on_beat(s) else 0.7, role))
                elif rng.random() < 0.15 * c:
                    events.append((s, 1, 0.3, "ghost"))
        elif style == "walking":
            for b, length in bar.pulses:          # one note a beat: three in 3/4, two in 6/8
                role = "root" if b == 0 else ("approach" if b + length >= steps else "walk")
                events.append((b, length, 0.9 if b == 0 else 0.75, role))
                if rng.random() < 0.15 * c and b + length < steps:
                    events.append((b + length - 1, 1, 0.5, "approach"))
        elif style == "dubstep":
            events.append((0, half, 1.0, "root"))
            if rng.random() < 0.4 + 0.5 * c:
                events.append((half + (2 if rng.random() < c else 0), max(1, steps - half - 2), 0.9,
                               rng.choice(["root", "low", "fifth"])))
            if c > 0.7:
                for s in range(half, steps, 1):
                    if rng.random() < 0.25 * c:
                        events.append((s, 1, 0.8, "root"))
        elif style == "house":
            for b, length in bar.pulses:          # the offbeat of every beat
                s = b + max(2, length // 4 * 2) if length >= 4 else b + length // 2
                if s < steps:
                    events.append((s, 1, 0.9, "octave" if rng.random() < 0.4 * c else "root"))
            if rng.random() < 0.5 * c:
                events.append((steps - 1, 1, 0.7, "approach"))
        elif style == "trap":
            spots = [0] + [s for s in range(1, steps) if place[s] in (3, 6, 7, 10, 11, 14)
                           and rng.random() < 0.25 + 0.35 * c]
            spots = sorted(set(spots))
            for k, s in enumerate(spots):
                end = spots[k + 1] if k + 1 < len(spots) else steps
                events.append((s, end - s, 1.0 if s == 0 else 0.85,
                               rng.choice(["root", "root", "octave", "fifth"]) if s else "root"))
        elif style == "metal":
            figures = {"gallop": [(0, 2), (2, 1), (3, 1)], "reverse": [(0, 1), (1, 1), (2, 2)],
                       "sixteenths": [(0, 1), (1, 1), (2, 1), (3, 1)], "eighths": [(0, 2), (2, 2)]}
            weights = ["gallop", "gallop", "reverse"] + (["sixteenths"] * 2 if c > 0.6 else ["eighths"])
            for b, size in bar.pulses:
                figure = (figures[rng.choice(weights)] if size == 4 else
                          [(o, min(2, size - o)) for o in range(0, size, 2)])     # a dotted beat: three eighths
                for offset, length in figure:
                    if b + offset < steps:
                        events.append((b + offset, length, 1.0 if offset == 0 else 0.75,
                                       "octave" if offset and rng.random() < 0.1 * c else "low"))
    elif player == "ember":
        if style == "block":
            events.append((0, half if c >= 0.35 else steps, 1.0, "chord"))
            if c >= 0.35:
                second = half - (2 if rng.random() < 0.35 * c else 0)         # sometimes pushed early
                events.append((second, steps - second, 0.85, "chord"))
            events.append((0, steps if c < 0.35 else half, 0.9, "left"))
            if rng.random() < 0.3 * c:
                events.append((steps - 2, 2, 0.7, "chord"))
        elif style == "pulse":
            skip = rng.choice([None, 6, 10, 14]) if c > 0.2 else None
            for s in range(0, steps, 2):
                if place[s] == skip:
                    continue
                events.append((s, 2, 1.0 if on_beat(s) else (0.85 if rng.random() < 0.3 else 0.72), "chord"))
            if c > 0.5:
                events.append((0, half, 0.8, "left"))
        elif style == "arpeggio":
            rate = 1 if c > 0.6 else 2
            shape = rng.choice(["up", "updown", "skip", "wave"])
            for k, s in enumerate(range(0, steps, rate)):
                events.append((s, rate * 2, 1.0 if on_beat(s) else 0.7, "{}:{}".format(shape, k)))
            events.append((0, steps, 0.8, "left"))
        elif style == "comping":
            spots = [s for s in range(steps) if place[s] in (0, 3, 6, 8, 10, 14)
                     and rng.random() < (0.35 + 0.5 * c if s else 0.6)]
            if not spots and rules_9(settings):
                # rules 9 (0.9.13, found looking for edge cases): no bar is left empty. At Complexity 0 one bar in
                # twenty had no chord at all (each place is a chance), so the keys dropped out for a whole bar, a
                # chord change with it; now such a bar gets one chord, on one of the style's own places
                spots = [rng.choice([s for s in range(steps) if place[s] in (0, 3, 6, 8, 10, 14)] or [0])]
            for s in spots:
                events.append((s, rng.choice([1, 2, 3]), 0.8, "shell"))
        elif style == "stabs":
            for s in range(steps):
                if place[s] % 4 == 2 or (place[s] % 4 == 3 and rng.random() < 0.3 * c):
                    if rng.random() < 0.7 + 0.3 * c:
                        events.append((s, 1, 0.9, "chord"))
            if not events and rules_9(settings):
                # rules 9: no bar is left empty here either (one bar in eighty was, at Complexity 0): one stab, on
                # one of the offbeats
                events.append((rng.choice([s for s in range(steps) if place[s] % 4 == 2] or [0]), 1, 0.9, "chord"))
    elif player == "spark":
        if style == "pad":
            events.append((0, steps, 0.8, "chord"))
        elif style in ("arp_up", "arp_updown"):
            rate = 1 if c >= 0.4 else 2
            if style == "arp_up":
                shape = rng.choice(["up", "up", "skip", "up3"])
            else:
                shape = rng.choice(["updown", "updown", "wave"])
            start = rng.randrange(3)
            for k, s in enumerate(range(0, steps, rate)):
                events.append((s, rate, 1.0 if on_beat(s) else 0.75, "{}:{}".format(shape, k + start)))
        elif style == "pluck":
            pattern = [1, 0, .7, 1, 0, .7, 1, 0, 1, 0, .7, 1, 0, .7, 1, .5]
            k = 0
            for s in range(steps):
                if rng.random() < pattern[place[s]] * (0.6 + 0.6 * c):
                    events.append((s, 1, 1.0 if on_beat(s) else 0.75, "pluck:{}".format(rng.randrange(8))))
                    k += 1
        elif style == "gate":
            gate = [1, 0, 1, 1, 0, 1, 1, 0, 1, 0, 1, 1, 0, 1, 1, 0]
            for s in range(steps):
                if gate[place[s]] or rng.random() < 0.2 * c:
                    events.append((s, 1, 1.0 if on_beat(s) else 0.7, "chord"))
        elif style == "stabs":
            for s in [st for st in range(steps) if place[st] in (0, 3, 6, 10, 11, 14)]:
                if s == 0 or rng.random() < 0.4 + 0.4 * c:
                    events.append((s, 1 if s % 2 else 2, 1.0, "chord"))
    elif player == "hammer":
        if style == "chugs":
            rate = 1 if c >= 0.35 else 2
            for s in range(0, steps, rate):
                if not on_beat(s) and rng.random() < 0.2 * c:
                    continue      # a rest makes the riff
                events.append((s, rate, 1.0 if on_beat(s) else 0.7, "power"))
        elif style == "gallop":
            figures = [[(0, 2), (2, 1), (3, 1)], [(0, 2), (2, 1), (3, 1)], [(0, 1), (1, 1), (2, 2)],
                       [(0, 2), (2, 2)]]
            for b, size in bar.pulses:
                figure = rng.choice(figures) if (b and rng.random() < 0.3 + 0.5 * c) else figures[0]
                if size != 4:                         # a dotted beat: an eighth, two sixteenths and an eighth
                    figure = [(0, 2), (2, 1), (3, 1), (4, 2)][:3 if size < 6 else 4]
                for offset, length in figure:
                    if b + offset < steps:
                        events.append((b + offset, length, 1.0 if offset == 0 else 0.8,
                                       "power_up" if offset and rng.random() < 0.08 * c else "power"))
        elif style == "hard_rock":
            rings = ()
            for s in range(0, steps, 2):
                if s in rings and rules_3(settings):
                    continue      # rules 3: a ringing chord is not struck again an eighth later (so it never rang)
                ring = s in (0, half)
                if ring:
                    rings += (s + 2,)
                events.append((s, 4 if ring else 2, 1.0 if ring else 0.75, "power"))
            if rng.random() < c:
                events.append((steps - 1, 1, 0.8, "power_up"))
        elif style == "palm_eighths":
            for s in range(0, steps, 2):
                events.append((s, 1, 0.95 if on_beat(s) else 0.75, "power"))
        elif style == "strum":
            pattern = dict([(0, "down"), (4, "down"), (6, "up"), (10, "up"), (12, "down"), (14, "up")])
            for s, direction in [(st, pattern[place[st]]) for st in range(steps) if place[st] in pattern]:
                if s == 0 or rng.random() < 0.6 + 0.4 * c:
                    events.append((s, 2 if direction == "up" else 4, 1.0 if direction == "down" else 0.7,
                                   "strum_" + direction))
        elif style == "arpeggio":
            order = rng.randrange(len(_PICK_ORDERS))
            for k, s in enumerate(range(0, steps, 2)):
                events.append((s, 4, 0.9 if on_beat(s) else 0.7, "pick:{}:{}".format(k, order)))
    return events


_PICK_ORDERS = ([0, 2, 3, 4, 3, 2, 1, 2], [0, 3, 2, 4, 1, 3, 2, 4], [0, 1, 2, 3, 4, 3, 2, 1], [0, 2, 4, 3, 1, 2, 3, 4])


def _arp_note(shape, k, tones):
    """The k-th note of an arpeggio shape over `tones` (low to high)."""
    n = len(tones)
    if shape in ("up", "arp", "pluck"):
        return tones[k % n]
    if shape == "up3":
        return tones[(k * 2) % n]
    if shape == "skip":
        order = [0, 2, 1, 3, 2, 4, 3, 5]
        return tones[order[k % len(order)] % n]
    if shape == "wave":
        order = [0, 1, 2, 1, 2, 3, 2, 1]
        return tones[order[k % len(order)] % n]
    if shape == "alberti":
        order = [0, 2, 1, 2]              # low, high, middle, high
        return tones[order[k % len(order)] % n]
    cycle = tones + tones[-2:0:-1]        # up and down
    return cycle[k % len(cycle)]


PART_REGISTERS = {"ember": (55, 76), "spark": (60, 79), "hammer": (40, 52)}
# Rules 3: the notes each instrument can play (the part's Octave setting folds back inside them): a five-string bass
# from B0, a seven-string guitar from B1 to its 24th fret, a piano's 88 keys (the review, 23 Oct 2026)
INSTRUMENT_RANGE = {"bellows": (23, 79), "hammer": (35, 88), "ember": (21, 108), "spark": (21, 108)}


def _fold(note, low, high):
    """A note moved by octaves until it is inside low to high."""
    while note < low:
        note += 12
    while note > high:
        note -= 12
    return note


def _fifth(intervals):
    """The chord's fifth: the perfect fifth, or the chord's own (the flat fifth of a diminished or half-diminished
    chord, the sharp fifth of an augmented one)."""
    return 7 if 7 in intervals else (intervals[2] if len(intervals) > 2 else 7)


def _bass_run(target, left, up, key_notes):
    """Rules 4 (the second review, 24 Oct 2026): the note of a bass fill run `left` notes before the coming root
    `target`: the last a half step from it, each before that the next note of the key further away, so the run walks
    one way into the root (D E F F sharp G from below, C B A A flat G from above). Before, every note of the run was
    an approach note chosen again at random (a half step or a whole step from the root), so a run of eight was F
    sharp, E, F sharp, F sharp, F, G sharp, F: a jitter around the root, not a run. The run stays inside the bass's
    range (_pitches): a run from below that would go under its lowest note comes from above instead, and failing both,
    the run moves an octave."""
    classes = key_notes or frozenset(range(12))
    step = -1 if up else 1
    note = target + step
    for _k in range(left - 1):
        note += step
        while note % 12 not in classes:
            note += step
    return note


def _chord_tone(change, sound, low):
    """The root, third, fifth or octave of a chord, from its root at or above `low`."""
    intervals = change.intervals()
    root = _in_range(change.root, low, low + 11)
    offset = {"root": 0, "third": intervals[1] if len(intervals) > 1 else 4,
              "fifth": _fifth(intervals), "octave": 12}[sound]
    return root + offset


# Rules 3: jazz comping's shell voicings for each chord quality: (the notes above the root, one or more of them chosen
# by the key, the colour note Complexity adds above 60 or None). "7?" is the major seventh where the key has it, else
# the flat seventh, else the sixth; "b7?" the flat seventh where the key has it, else the sixth (on a diminished
# chord: the diminished seventh); "9?" the ninth where the key has it. Before, a shell was the third and a seventh
# guessed from a few qualities, so a diminished chord got a major seventh and a major seventh chord a sharp ninth.
SHELLS = {"major": ((4, "7?"), "9?"), "minor": ((3, "b7?"), "9?"), "7": ((4, 10), "9?"), "maj7": ((4, 11), "9?"),
          "m7": ((3, 10), "9?"), "sus2": ((2, 7), "b7?"), "sus4": ((5, 10), "9?"), "dim": ((3, 6), "b7?"),
          "m7b5": ((3, 6, 10), None), "dim7": ((3, 6, 9), None), "aug": ((4, 8), None), "6": ((4, 9), "9?"),
          "m6": ((3, 9), "9?"), "add9": ((4, 14), 7), "5": ((7, 12), None),
          # the two chord types added in the review of 25 Oct 2026: the third and the major seventh (and the sharp fifth)
          "mmaj7": ((3, 11), "9?"), "maj7#5": ((4, 8, 11), None)}


def _shell(change, complexity, key_notes):
    """Rules 3: a jazz comping shell voicing (SHELLS), from the root at 48 to 59."""
    root = _in_range(change.root, 48, 59)

    def in_key(interval):
        return not key_notes or (change.root + interval) % 12 in key_notes

    def interval_of(choice):
        if choice == "7?":
            return next((iv for iv in (11, 10) if in_key(iv)), 9)
        if choice == "b7?":
            return 10 if in_key(10) else 9
        if choice == "9?":
            return 14 if in_key(14) else None
        return choice

    tones, colour = SHELLS.get(change.quality, SHELLS["major"])
    notes = [root + interval_of(t) for t in tones]
    colour = interval_of(colour) if colour is not None else None
    if complexity > 0.6 and colour is not None and colour not in [t for t in tones]:
        notes.append(root + colour)
    return sorted(set(notes))


def _step_pitches(player, sound, change, state, rng, settings):
    """The notes for a hand-made step of a part (player_pieces.PART_SOUNDS)."""
    if player == "bellows":
        if sound == "fifth":
            low, high = (24, 40) if settings["style"] in ("dubstep", "trap") else (28, 43)
            return [_in_range((change.root + _fifth(change.intervals())) % 12, low, high + 5)]
        return _pitches(player, sound, change, None, state, rng, settings)
    if sound == "chord":
        return _pitches(player, "chord", change, None, state, rng, settings)
    if sound == "power":
        return _power_chord(change, rules3=rules_3(settings))
    if sound == "strum":
        return _guitar_chord(change, rules3=rules_3(settings))
    return [_chord_tone(change, sound, PART_REGISTERS[player][0])]


def _pitches(player, role, change, next_change, state, rng, settings, ahead=None):
    """The notes for one event, from the chord playing there. next_change: the next chord change, however far
    off (the 0.8 rules' approach notes lead into it); ahead: the chords on the next beat ("beat") and at the start of
    the next bar ("bar"), for the variations' figures."""
    c = settings["complexity"] / 100.0
    ahead = ahead or {}
    new = rules_3(settings)
    if role.startswith("step:"):
        return _step_pitches(player, role[5:], change, state, rng, settings)
    if role == "next":                     # the next bar's chord, pushed in early (struck again if it is the same)
        change, role = ahead.get("bar") or change, "chord"
    if role == "passing":                  # a passing note into the chord change a sixteenth later
        role = "approach"
        if new:                            # rules 3: into that chord change, not the one after it
            next_change = ahead.get("after") or next_change
    elif role == "approach" and new:
        # rules 3 (the review, 23 Oct 2026): an approach note leads into the chord on the next beat (at the end of a
        # bar, the next bar's), not into the next chord change however far off it is
        next_change = ahead.get("beat") or next_change
    if new and player == "bellows" and ahead.get("change_here") and (role in ("fifth", "third", "walk", "approach",
                                                                              "lead") or role.startswith("run:")):
        role = "root"                      # rules 3: a chord change starts on this note: the bass plays its root
    if role.startswith("run:") and player == "bellows":
        # rules 4 (the second review, 24 Oct 2026): a fill run walks into the coming root (_bass_run)
        low, high = (24, 40) if settings["style"] in ("dubstep", "trap") else (28, 43)
        target = _in_range((ahead.get("bar") or change).bass_class(), low, high)
        left = int(role[4:])
        if left >= state.get("run_left", 0):          # a new run: from below mostly, from above now and then
            up = rng.random() < 0.7
            first = _bass_run(target, left, up, ahead.get("key"))
            if not low <= first <= high + 7:          # the whole run inside the bass's range: from the other side
                other = _bass_run(target, left, not up, ahead.get("key"))
                if low <= other <= high + 7:
                    up, first = not up, other
            state["run_up"] = up
            state["run_shift"] = _fold(first, low, high + 7) - first      # (failing both, the run an octave over)
        state["run_left"] = left
        note = _bass_run(target, left, state["run_up"], ahead.get("key")) + state.get("run_shift", 0)
        return [_fold(note, low, high + 7)]
    if role == "lead":                     # a half step from the note on the next beat, leading into it
        target_chord = ahead.get("beat") or change
        if player == "bellows":
            low, high = (24, 40) if settings["style"] in ("dubstep", "trap") else (28, 43)
            target = _in_range(target_chord.bass_class(), low, high)       # a root (or the next bar's first note)
            if ahead.get("role") == "walk":    # the walking note that follows: chosen now, and played there
                previous = state.get("bass", target)
                options = [_in_range((target_chord.root + iv) % 12, low, high + 7) for iv in target_chord.intervals()]
                options += [o + 12 for o in options if o + 12 <= high + 7]
                options = [o for o in options if o != previous] or [target]
                target = min(options, key=lambda n: abs(n - previous))
                state["walk_target"] = target
            note = target + rng.choice([-1, 1])
            return [target + 1 if new and note < low else note]      # rules 3: never below the bass's lowest
        low, high = PART_REGISTERS[player]
        return [_in_range(target_chord.root, low, high) + rng.choice([-1, 1])]
    if role == "approach" and player != "bellows":
        low, high = PART_REGISTERS[player]
        return [_in_range((next_change or change).root, low, high) + rng.choice([-1, 1])]
    if player == "bellows":
        low, high = (24, 40) if settings["style"] in ("dubstep", "trap") else (28, 43)
        root = _in_range(change.bass_class(), low, high)
        walk_target = state.pop("walk_target", None)       # set by an approach note just before (the figures)
        if role == "low":
            if new:      # rules 3: the style's lowest octave (Dubstep and Trap went up to 28 to 39), the slash bass too
                return [_in_range(change.bass_class(), low, low + 11)]
            return [_in_range(change.root, 28, 39)]
        if role == "octave":
            return [root + 12 if root + 12 <= high + 12 else root]
        if role == "fifth":
            # rules 3: the chord's own fifth (the last interval was the seventh of a half-diminished chord)
            fifth = _fifth(change.intervals()) if new else (7 if 7 in change.intervals() else change.intervals()[-1])
            note = _in_range((change.root + fifth) % 12, low, high + 5)
            return [note]
        if role == "third":
            intervals = change.intervals()
            return [_in_range((change.root + (intervals[1] if len(intervals) > 1 else 4)) % 12, low, high + 5)]
        if role == "approach" and next_change is not None:
            target = _in_range(next_change.bass_class(), low, high)
            note = target + rng.choice([-1, 1, -2])
            return [target + 1 if new and note < low else note]      # rules 3: a step above, not below the bass
        if role == "walk":
            if walk_target is not None:
                state["bass"] = walk_target
                return [walk_target]
            tones = [(change.root + iv) % 12 for iv in change.intervals()]
            previous = state.get("bass", root)
            options = [_in_range(pc, low, high + 7) for pc in tones]
            options += [o + 12 for o in options if o + 12 <= high + 7]
            options = [o for o in options if o != previous] or [root]
            note = min(options, key=lambda n: abs(n - previous) + rng.random() * 3)
            state["bass"] = note
            return [note]
        if role == "ghost":
            return [root]
        state["bass"] = root
        return [root]
    if player in ("ember", "spark"):
        low, high = (55, 76) if player == "ember" else (60, 79)
        if role == "left":
            return [_in_range(change.bass_class(), 36, 47)]
        if new:
            # rules 3 (the review, 23 Oct 2026): one voicing for each chord, kept until the chord changes (it was
            # chosen again on every note, so a held chord jumped between inversions), with every chord tone
            chord = (change.root % 12, change.quality, change.bass)
            if state.get("voiced") == chord and state.get("voicing"):
                voicing = state["voicing"]
            else:
                voicing = _voicing_rules_3(change, low, high, c, state.get("voicing"), rng, ahead.get("key"))
                state["voiced"] = chord
        else:
            voicing = _voicing(change, low, high, c, state.get("voicing"), rng)
        state["voicing"] = voicing
        if role == "shell":
            if new:
                return _shell(change, c, ahead.get("key"))
            intervals = change.intervals()
            root = _in_range(change.root, 48, 59)
            third = root + (intervals[1] if len(intervals) > 1 else 4)
            seventh = root + (10 if change.quality in ("m7", "7", "minor", "m7b5") else 11)
            return [third, seventh] + ([seventh + 4] if c > 0.6 else [])
        if ":" in role:
            shape, k = role.split(":")[0], int(role.split(":")[1])
            tones = voicing + [n + 12 for n in voicing]
            if new:              # rules 3: low to high, each note once (a voicing wider than an octave stepped down)
                tones = sorted(set(tones))
            return [_arp_note(shape, k, tones)]
        return voicing
    if player == "hammer":
        if role in ("power", "power_up"):
            chord = _power_chord(change, rules3=new)
            return [n + 2 for n in chord] if role == "power_up" else chord
        if role.startswith("strum"):
            shape = _guitar_chord(change, rules3=new)
            if role.endswith("down"):
                return shape
            # an up strum, from the top string down: rules 3 the four highest strings (it was the four lowest)
            return list(reversed(shape[-4:] if new else shape[:4]))
        if role.startswith("pick:"):
            shape = _guitar_chord(change, rules3=new)
            _name, k, which = role.split(":")
            order = _PICK_ORDERS[int(which) % len(_PICK_ORDERS)]
            return [shape[order[int(k) % len(order)] % len(shape)]]
    return []


def _same_chord(a, b):
    return (a.root % 12, a.quality, a.bass) == (b.root % 12, b.quality, b.bass)


def _changes_only(chord_spans):
    """Rules 3: the chord spans where the chord really changes. Where the chord track is empty each bar has a span of
    the key's own chord, so every bar line counted as a chord change: a passing note came before every bar and a
    drummer following the chords kicked on every bar (the review, 23 Oct 2026). The same chord again is no change."""
    out = []
    before = None
    for span in chord_spans:
        chord = (span[2].root % 12, span[2].quality, span[2].bass)
        if chord != before:
            out.append(span)
        before = chord
    return out


def _bar_finder(bars):
    """bar_at(tick): the first of `bars` with start <= tick < end (None: none), as looking through them in order finds
    it; at once where they are in order, each ending by the time the next starts, as _bars makes them (the random-edit
    tester, 26 Oct 2026: with a chord a bar, a long song looked through every bar for every chord)."""
    starts = [b.start for b in bars]
    if all(a.start <= b.start and a.end <= b.start for a, b in zip(bars, bars[1:])):
        def bar_at(tick):
            k = bisect.bisect_right(starts, tick) - 1
            return bars[k] if k >= 0 and tick < bars[k].end else None
        return bar_at
    return lambda tick: next((b for b in bars if b.start <= tick < b.end), None)


def _changes_on_the_grid(chord_spans, bars):
    """Rules 4 (the audit, 24 Oct 2026): the chord spans with every chord change after the region's start moved up
    to the next sixteenth of its bar. A change off the grid (beat 1.21, say) cut the notes it changed under to a blip
    and nothing was struck again, so the rest of the bar was silent: the players only strike on sixteenths. Two
    changes inside one sixteenth: the later one plays. The first span starts where the region does, as it was."""
    if len(chord_spans) < 2:
        return chord_spans
    starts = [chord_spans[0][0]]
    bar_at = _bar_finder(bars)
    for start, _end, _change in chord_spans[1:]:
        bar = bar_at(start)
        if bar is not None:
            # (never past the bar's end: a bar shorter than its sixteenths, 3/32 say, is 360 ticks, and a change
            # 300 ticks into it would have landed 120 ticks into the next bar, off its grid, so never struck)
            start = min(bar.end, bar.start + STEP * -(-(start - bar.start) // STEP))
        starts.append(start)
    end = chord_spans[-1][1]
    out = []
    for k, (start, (_start, _end, change)) in enumerate(zip(starts, chord_spans)):
        stop = starts[k + 1] if k + 1 < len(starts) else end
        if stop > start and start < end:
            if out and out[-1][1] > start:
                out[-1] = (out[-1][0], start, out[-1][2])
            out.append((start, min(stop, end), change))
    for k in range(len(out) - 1):          # each span ends where the next kept one starts
        out[k] = (out[k][0], out[k + 1][0], out[k][2])
    return out


def _chord_after_the_region(chord_spans, chord_changes, end, lead_into=None, timeline=None):
    """Rules 4 (the audit, 24 Oct 2026): a span for the chord in effect where the region ends, when it is another
    chord, so the last bar leads into it (a passing note, a bass run, a pad pushing the next chord in early) instead
    of into the region's own last chord again. The span starts at the region's end, so nothing plays it.
    lead_into: the tick whose chord that is (None: the region's end; a looping region's own start, say). timeline:
    where the chord track has no chord there (before its first chord, or empty), the key's own chord of that bar, as
    the players play it (the second review, 24 Oct 2026: a looping region starting before the first chord led into
    its own last chord again instead of back into the key's chord it starts on)."""
    tick = end if lead_into is None else lead_into
    after = chordtrack.chord_at(chord_changes, tick)
    if after is None and timeline is not None:
        there = chordtrack.spans(chord_changes, tick, tick + 1, timeline)
        after = there[0][2] if there else None
    if after is None or not chord_spans:
        return chord_spans
    last = chord_spans[-1][2]
    if (after.root % 12, after.quality, after.bass) == (last.root % 12, last.quality, last.bass):
        return chord_spans
    return chord_spans + [(end, end + STEP, after)]


def _lead_in(bar, threes=False):
    """How many sixteenths before a chord change its passing note starts, and how long it lasts: one; threes, rules 7
    (Russell, 25 Oct 2026): two in a meter counted in threes (3/8, 6/8, 9/8 and 12/8, whose beats are three eighths),
    so the lead-in is an eighth before the change and an eighth long. Every other meter keeps the sixteenth."""
    numerator, denominator = getattr(bar, "meter", (4, 4))
    return 2 if threes and denominator == 8 and numerator % 3 == 0 else 1


def _passing_notes(bar, events, chord_spans, threes=False):
    """A short note into each chord change, a sixteenth before it (where nothing else starts). threes: rules 7, an
    eighth before it and an eighth long in a meter counted in threes (_lead_in)."""
    taken = {e[0] for e in events}
    size = _lead_in(bar, threes)
    added = []
    for start, _end, _change in _spans_from(chord_spans, bar.start, bar.end):
        if bar.start < start <= bar.end and (start - bar.start) % STEP == 0:
            step = (start - bar.start) // STEP - size
            # (an eighth's lead-in only where nothing starts in that eighth: a note on its second sixteenth, a walking
            # bass's own lead note or a pickup, already comes before the change, and the lead-in led into it)
            free = step not in taken if size == 1 else not any(step <= t < step + size for t in taken)
            if 0 <= step < bar.steps and free:
                added.append((step, size, 0.7, "passing"))
    return events + added


MAIN_SOUND = {"bellows": "root", "ember": "chord", "spark": "chord", "hammer": "power"}


def _perform_melodic(settings, bars, chord_spans, hits_in, follow, rng_for, for_steps=False):
    """for_steps: for the Step pattern view, the part as heard but with no fill runs (each bar's random choices are
    made exactly as they are heard), no swing and no passing notes."""
    player, style = settings["player"], settings["style"]
    part = pp.piece_settings(settings, "part")
    if part["busy"] != pp.BUSY_DEFAULT:
        # the part's own Complexity, 0 to 100 (50: the player's Complexity) (Russell, 10 Oct 2026); the performance's
        # random choices stay seeded from the region's settings, so only how busy it is changes
        settings = dict(settings, complexity=pp.busy_complexity(settings["complexity"], part["busy"]))
    feel = random.Random(_seed(settings, "feel"))          # this performance's own habits (Reforge changes them)
    rules_now = new_rules(settings)
    accents_here = feel.choice(HAT_ACCENTS) if rules_now else HAT_ACCENTS[0]
    octave_pops = feel.choice((0.0, 0.06, 0.12)) if player == "bellows" and rules_now else 0.0
    run_every = (feel.choice((1, 2)) if settings["complexity"] >= 50 else 2) if player in ("ember", "spark") \
        and rules_now else (1 if player in ("bellows", "hammer") else 2)
    rhythm_style, rhythm_variation = pp.part_pattern(player, style, settings["variation"], part["pattern"])
    figure = pv.figure(player, rhythm_style, rhythm_variation)
    arp_shape = "updown" if (player, rhythm_style) == ("spark", "arp_updown") else "up"
    swing = 0 if for_steps else settings["swing"]
    grid = swing_grid(settings)
    fills = settings["fills"] / 100.0
    fill_size = settings.get("fill_complexity", 50) / 100.0
    hand_made = part["steps"] if not for_steps else None
    chord_spans = _ChordSpans(chord_spans)       # (each note and each bar find their chords at once)
    # (passing notes lead into these)
    changing = _ChordSpans(_changes_only(chord_spans)) if rules_3(settings) else chord_spans
    new = rules_3(settings)
    fourth = rules_4(settings)
    seventh = rules_7(settings)
    change_ticks = _ChangeTicks(span[0] for span in changing)       # rules 3: where the chord really changes
    notes = []
    state = {}
    step_state = {}                       # the hand-made steps' own voice leading
    fill_bars = []
    followed = _followed(hits_in, bars, settings) if follow else []
    matched = set()

    def event_notes(bar, event, rng, own_state, next_role="root", plain=None):
        """The notes of one event (step, length in steps, accent, role[, loudness set by hand]); next_role: the role
        of the event after it (an approach note aims at a walking note that follows it). plain: rules 7, a list that
        also gets the notes as the style plays them at the part's Loudness 50 (even at Loudness 0, where none are
        heard), for the hand-made steps "as the style plays it"."""
        step, length, accent, role = event[:4]
        tick = _swing_tick(bar, step, swing, grid)
        if tick >= bar.end:
            return []
        change = _chord_at(chord_spans, tick)
        next_change = _next_chord(chord_spans, tick)
        beat_end = bar.start + bar.next_beat(int(step)) * STEP
        ahead = {"beat": _chord_at(chord_spans, min(beat_end, bar.end)), "bar": _chord_at(chord_spans, bar.end),
                 "role": next_role}
        if new:
            grid_tick = bar.start + int(round(step * STEP))
            ahead.update(key=bar.key_notes, change_here=grid_tick in change_ticks)
            if role == "passing":                       # the chord change it leads into
                ahead["after"] = _chord_at(chord_spans, min(grid_tick + STEP * _lead_in(bar, seventh), bar.end))
        pitches = _pitches(player, role, change, next_change, own_state, rng, settings, ahead)
        if part["root_only"] and pitches:
            lowest = min(pitches)
            root = change.bass_class() if player == "bellows" else change.root
            below = lowest - ((lowest - root) % 12)
            if new:
                # rules 3 (the review, 23 Oct 2026): the root nearest the part's lowest note, never below the bass's
                # range (it went down as far as 11 semitones under it)
                below = below + 12 if lowest - below > 6 else below
                if player == "bellows":
                    floor = 24 if settings["style"] in ("dubstep", "trap") else 28
                    while below < floor:
                        below += 12
            pitches = [below]
        if part["octave"]:
            pitches = [n + 12 * part["octave"] for n in pitches]
            if new:      # rules 3: folded back inside the instrument (an octave -2 bass went down to 4)
                pitches = list(dict.fromkeys(_fold(n, *INSTRUMENT_RANGE[player]) for n in pitches))
        if new:
            # rules 3: a note ends where the swing puts the next step (a swung note ended late, over the next one)
            ticks = max(30, _swing_tick(bar, step + length, swing, grid) - tick) if step + length < bar.steps \
                else max(30, int(round(bar.start + (step + length) * STEP)) - tick)
        else:
            ticks = max(30, int(length * STEP))
        if player == "hammer" and settings["style"] in ("chugs", "gallop", "palm_eighths"):
            ticks = max(40, int(ticks * 0.55))       # muted: short and tight
        elif player in ("ember", "spark") and settings["style"] in ("stabs", "gate", "pluck"):
            ticks = max(40, int(ticks * 0.6))
        if part["length"] == "short":
            ticks = max(30, ticks // 2)
        elif part["length"] == "long":
            ticks = int(ticks * 1.6)
        ticks = min(ticks, bar.end + 4 * STEP - tick)
        loud = None
        if len(event) > 4:
            velocity = event[4]                      # a hand-made step: its own loudness
        else:
            base = 96 if role != "ghost" else 40
            if step == int(step) and int(step) < len(bar.map):
                base *= accents_here[bar.map[int(step)] % 4]      # this performance's accents
            velocity = _velocity(base * accent, settings["intensity"], rng)
            if octave_pops and role == "root" and pitches and touch.random() < octave_pops:
                pitches = [n + 12 for n in pitches if n + 12 <= 127] or pitches   # a bass octave pop now and then
            loud = velocity                           # (as the style plays it, at the part's Loudness 50)
            if part["level"] != pp.LEVEL_DEFAULT:
                velocity = pp.level_velocity(velocity, part["level"])       # (None at loudness 0)
        spread = 0
        if role.startswith("strum") or role == "step:strum":
            spread = 14 if (role.endswith("down") or role == "step:strum") else 10

        def struck(how_hard):
            return [Note(tick + k * spread, ticks, pitch, max(1, how_hard - (k * 3 if spread else 0)))
                    for k, pitch in enumerate(pitches) if 0 <= pitch <= 127]

        if plain is not None:
            plain.extend(struck(velocity if loud is None else loud))
        return [] if velocity is None else struck(velocity)          # loudness 0: silent

    touch = None
    for bar in bars:
        rng = rng_for(bar.index)
        touch = random.Random(_seed(settings, ["touch", bar.index]))
        if figure:
            events = pv.figure_events(figure, bar.steps, bar.beat_steps, arp_shape, bar.map, bar.beats,
                                      bar.pulses if new else None)
        else:
            events = _style_rhythm(player, rhythm_style, bar, settings, rng)
        run_start = None
        top = _played_steps(bar) if new else bar.steps     # rules 3: a run ends where the region does
        # a little fill at phrase ends: an extra run or pickup into the next bar
        if rules_now:
            chance = _melodic_fill_chance(bar, fills) if has_fills(settings) else 0.0
        else:                                       # rules 1: a run at the ends of phrases only
            chance = fills * 0.8 if (bar.phrase_position == 3 or bar.last_in_region) else 0.0
        if chance > 0 and rng.random() < chance:
            # Fill complexity (Russell, 10 Oct 2026): a two-step pickup when small, the last beat in the middle (as runs
            # always were), up to half the bar when big
            pick, pulse = rng.random(), bar.pulses[-1][1]
            middle = bar.steps // 2
            if new:      # rules 3: from a beat (the middle of a 7/8 bar is a sixteenth off it), in the bar played
                last = max(first for first, _length in bar.pulses if first < top)
                pulse, middle = top - last, _beat_nearest(bar, top / 2.0, top)
            if not rules_now:
                start = top - (pulse if pick < 0.6 else 2)
            elif fill_size < 0.25:
                start = top - 2
            elif fill_size <= 0.6:
                start = top - (pulse if pick < 0.6 else 2)
            else:
                start = middle if pick < (fill_size - 0.6) / 0.4 else top - pulse
            start = max(0, min(top - 1, start))
            fill_bars.append(bar.number)
            if not for_steps:
                run_start = start
                every = run_every
                if fourth:
                    # rules 4 (the second review, 24 Oct 2026): a run is never thinner than the part it replaces (a
                    # synth arpeggio in sixteenths got a "fill" of eighths: a hole in the arpeggio)
                    own = sorted({int(e[0]) for e in events if run_start <= e[0] < top})
                    if any(b - a == 1 for a, b in zip(own, own[1:])):
                        every = 1
                events = [e for e in events if e[0] < run_start]
                run_steps = list(range(run_start, top, every))
                if fourth and swing >= TRIPLET_LOCK_FROM and grid == 4:
                    # rules 4: the triplet feel of eighth swing (_triplet_lock) drops a run's note on the "a" of a beat
                    # where its "and" plays; left out here, so the run still ends a half step from the coming root
                    run_steps = [s for s in run_steps if not (s % 4 == 3 and bar.pulse_at(s)[1] == 4
                                                               and s - 1 in run_steps)]
                for k, s in enumerate(run_steps):
                    if player == "bellows":
                        # rules 4: a run walking into the coming root (_bass_run), not approach notes at random
                        role = "run:{}".format(len(run_steps) - k) if fourth else "approach"
                    elif player == "hammer":
                        # rules 4: a strummed or picked part's run is strums or picked notes, not power chords
                        sounds = FILL_SOUND.get(style) if fourth else None
                        role = sounds[k % len(sounds)].format(s) if sounds else "power"
                    else:
                        role = "arp:{}".format(s)
                    events.append((s, 1, 0.8, role))
        in_bar = [h for h in hits_in if bar.start <= h.tick < bar.end] if follow else []
        # rules 7 (Russell, 25 Oct 2026): a bar where the followed track plays nothing plays the style's own part,
        # untouched (about 100 - Follow amount percent of its notes were kept, at random: two or three scattered notes)
        if follow and (in_bar or not seventh):
            amount = settings["follow_amount"] / 100.0
            rhythm_hits = followed and [h for h in in_bar if h in followed] or in_bar
            kept = []
            for event in events:
                tick = bar.start + event[0] * STEP
                near = any(abs(h.tick - tick) <= STEP // 2 for h in in_bar)
                if near or rng.random() >= amount:
                    kept.append(event)
            events = kept
            role = {"bellows": "root", "ember": "chord", "spark": "chord", "hammer": "power"}[player]
            if new and player == "hammer" and style in FOLLOW_SOUND:
                role = FOLLOW_SOUND[style]      # rules 3: strummed or picked as the style plays, not power chords
            for k, hit in enumerate(rhythm_hits):
                if rng.random() < amount:
                    step = (hit.tick - bar.start) / float(STEP)
                    following = rhythm_hits[k + 1].tick if k + 1 < len(rhythm_hits) else bar.end
                    length = max(1.0, min((following - hit.tick) / float(STEP), 8.0))
                    events = [e for e in events if abs(e[0] - step) > 0.5]
                    events.append((step, length, 0.6 + 0.4 * hit.weight, role.format(k)))
                    matched.add(hit.tick)
        if part["passing"]:
            events = _passing_notes(bar, events, changing, seventh)
        events = _triplet_lock(events, bar, settings["swing"], grid, lambda e: None)   # the Step view too
        if new:
            events = _struck_again_at_changes(bar, events, change_ticks, player,
                                              chord_spans if rules_6(settings) else None, seventh)
        if seventh and part["passing"] and player == "bellows":
            # (hand-made steps win: a step set by hand on that eighth stays as set, see _part_steps; where none is set
            # the style's own lead-in is kept for the passing note that comes back there by itself, so steps set as
            # the Step pattern view shows them play the same)
            mine = ({step for step, _velocity, _sound in hand_made["bars"][bar.pattern_index % len(hand_made["bars"])]}
                    if hand_made else ())
            events = _the_last_eighth(bar, events, changing, mine)
        events.sort(key=lambda e: e[0])
        # every event's notes, exactly as the style plays the bar (hand-made steps then choose from them); rules 7:
        # with the part's Loudness at 0, where none of the style is heard, also as the style plays them at Loudness 50
        # (for the steps "as the style plays it"; at any other Loudness they play the style's notes as heard there, so
        # steps set exactly as the Step pattern view shows them play the same: the fifth review, 25 Oct 2026)
        plain = [] if hand_made and seventh and part["level"] <= 0 else None
        made = []
        for k, event in enumerate(events):
            own = None if plain is None else []
            made.append((event, event_notes(bar, event, rng, state, events[k + 1][3] if k + 1 < len(events) else "root",
                                            own)))
            if plain is not None:
                plain.append((event, own))
        if hand_made:
            made = _part_steps(bar, made, hand_made, run_start, changing, part, player, settings,
                               lambda event, step_rng: event_notes(bar, event, step_rng, step_state), plain)
        for event, event_list in made:
            if for_steps and event[3] == "passing":
                continue                          # passing notes come back by themselves on hand-made steps
            notes.extend(event_list)
    if new:
        notes = _melodic_rules_3(_tidy(notes), player, chord_spans)
    return _tidy(notes), fill_bars, len(followed), len(matched)


# Rules 3: what Follow plays on each followed hit in the guitar styles that do not play power chords
FOLLOW_SOUND = {"strum": "strum_down", "arpeggio": "pick:{}:0"}
# Rules 4: what a fill run plays, step by step, in those styles (strums down and up in turn; picked notes)
FILL_SOUND = {"strum": ("strum_down", "strum_up"), "arpeggio": ("pick:{}:0",)}
# Rules 3: the roles struck again where the chord changes under a held note (the bass plays the new root)
HELD_AGAIN = {"chord": "chord", "left": "left", "shell": "shell", "power": "power", "power_up": "power",
              "strum_down": "strum_down", "strum_up": "strum_down"}
BASS_HELD = ("root", "low", "fifth", "octave", "walk", "third")
# Rules 7: the bass's own chord tones, which take the passing note's pitch on the last eighth before a chord change
BASS_TONES = ("root", "low", "fifth", "octave", "third")


def _the_last_eighth(bar, events, chord_spans, hand_made=()):
    """Rules 7 (Russell, 25 Oct 2026: "Take that last eighth"): in a meter counted in threes (_lead_in), with passing
    notes on, where the bass's own note, a chord tone (BASS_TONES), already starts on the eighth before a chord change
    (straight eighths, say), so no passing note fits there, that note becomes the passing note: its own start, length
    (never past the change) and loudness, with the passing note's pitch, aimed at the chord after the change as a
    passing note's is (_pitches). A note that already leads in (a walking, approach or passing note), a fill's run, a
    ghost note, a note on a beat or where the chord changes, and one with another note after it before the change stay
    as they are; so do the keys, synth and guitar, and hand-made steps (only the style's own part comes here).
    hand_made: the steps where a step set by hand starts in this bar: the style's own note there stays as it is (it is
    what a step "as the style plays it" plays); elsewhere the style's lead-in is what comes back by itself."""
    if _lead_in(bar, True) != 2:
        return events
    into = {(start - bar.start) // STEP for start, _end, _change in _spans_from(chord_spans, bar.start, bar.end)
            if bar.start < start <= bar.end and (start - bar.start) % STEP == 0}
    starts = [e[0] for e in events]
    out = []
    for event in events:
        step, length, role = event[0], event[1], event[3]
        change = step + 2
        if (role in BASS_TONES and change in into and step not in into and step not in bar.beats
                and not any(step < other < change for other in starts) and step not in hand_made):
            event = (step, min(length, 2), event[2], "passing") + tuple(event[4:])
        out.append(event)
    return out


def _played_steps(bar):
    """The sixteenths of a bar inside the region (fewer than the bar's when the region ends partway through it)."""
    return max(1, min(bar.steps, -(-(bar.end - bar.start) // STEP)))


def _played_bar(bar):
    """The bar as far as the region plays it (a copy with fewer sixteenths when the region ends partway through)."""
    top = _played_steps(bar)
    if top == bar.steps:
        return bar
    played = copy.copy(bar)
    played.steps = top
    return played


def _beat_nearest(bar, place, top=None):
    """The first sixteenth of the beat nearest `place` (the earlier of two as near), before `top`."""
    top = bar.steps if top is None else top
    starts = [first for first, _length in bar.pulses if first < top] or [0]
    return min(starts, key=lambda first: (abs(first - place), first))


def _picked(player, role):
    """Rules 7: an arpeggio note (the keys' or the synth's: a shape and a place in it, "up:3", an Alberti bass's, a
    pluck's) or a guitar's picked note ("pick:2:0"): its pitch is worked out on the chord where it is played."""
    if player == "hammer":
        return role.startswith("pick:")
    return player in ("ember", "spark") and ":" in role and not role.startswith("step:")


def _struck_again_at_changes(bar, events, change_ticks, player, chord_spans=None, arpeggios=False):
    """Rules 3 (the review, 23 Oct 2026): a held note or chord that the chord track changes under is cut where the
    chord changes and struck again on the new chord (a pad, a whole note or a ringing chord kept the old chord to the
    end of the bar); the bass plays the new chord's root there. chord_spans: rules 6 (the third review, 25 Oct 2026):
    the next bar's chord pushed in early ("next") is not cut where the chord changes to that very chord (a pad pushed
    in on the and of four, with the change on the last sixteenth, was cut to a sixteenth and the last sixteenth was
    silent); where it changes to another chord, that chord is struck. arpeggios: rules 7 (Russell, 25 Oct 2026): an
    arpeggio or picked note (_picked) cut where the chord changes gives way to the new chord at once: the same note of
    the arpeggio, worked out on the new chord, from the change until the cut note would have ended or the next note
    starts (it was silent until the next note: half a beat in a figure of one note a beat). Where two ringing notes
    are cut, the later one goes on, so it is one note, as the arpeggio plays. Rules 7 too (the review of 25 Oct
    2026): a passing note starting where the chord changes gives way to what is struck again there (an eighth's
    lead-in, _lead_in, into a change an eighth after another started on the first one and took the place of the
    chord the chord track holds for that eighth: the keys' right hand and the pad never played it)."""
    changes = sorted((t - bar.start) // STEP for t in _ticks_from(change_ticks, bar.start, bar.end)
                     if bar.start < t < bar.end and (t - bar.start) % STEP == 0)
    if not changes:
        return events
    out, again, picked = [], [], []
    for event in events:
        step, length, role = event[0], event[1], event[3]
        cuts = [c for c in changes if step < c < step + length]
        if cuts and role == "next" and chord_spans is not None:
            coming = _chord_at(chord_spans, bar.end)
            cuts = [c for c in cuts if not _same_chord(_chord_at(chord_spans, bar.start + c * STEP), coming)]
        if not cuts:
            out.append(event)
            continue
        out.append((step, cuts[0] - step) + tuple(event[2:]))
        sound = "root" if player == "bellows" and role in BASS_HELD else HELD_AGAIN.get(role)
        if role == "next" and chord_spans is not None:
            sound = "chord"
        if sound is None:
            if arpeggios and _picked(player, role):
                bounds = cuts + [step + length]
                picked += [(step, (a, b - a) + tuple(event[2:])) for a, b in zip(bounds, bounds[1:])]
            continue                       # a passing, approach or arpeggio note: the next one comes by itself
        bounds = cuts + [step + length]
        again += [(a, b - a, event[2], sound) for a, b in zip(bounds, bounds[1:])]

    def kind(role):
        return "left" if role == "left" else "main"

    if arpeggios:          # (rules 7: a passing note gives way to the chord struck again where it starts)
        struck = {e[0] for e in again if kind(e[3]) == "main"}
        out = [e for e in out if not (e[3] == "passing" and e[0] in struck)]
    starts = {(e[0], kind(e[3])) for e in out}
    for event in again:
        if (event[0], kind(event[3])) not in starts:
            starts.add((event[0], kind(event[3])))
            out.append(event)
    if picked:
        heard = sorted({e[0] for e in out if kind(e[3]) == "main"})
        for _first, event in sorted(picked, key=lambda item: -item[0]):     # the latest struck first
            at = event[0]
            if (at, "main") in starts:
                continue                   # the arpeggio's next note (or a later one cut there) starts there already
            following = next((s for s in heard if s > at), None)
            end = at + event[1] if following is None else min(at + event[1], following)
            starts.add((at, "main"))
            out.append((at, end - at) + tuple(event[2:]))
    return out


def _melodic_rules_3(notes, player, chord_spans):
    """Rules 3 (the review, 23 Oct 2026), on a melodic part's notes: a note stops where the chord changes to one
    without it (it rang on over the new chord), a note struck again stops where it is struck again, and the bass plays
    one note at a time (a long note rang under the next one)."""
    changes = [(start, change.pitch_classes()) for start, _end, change in _changes_only(chord_spans)]
    ticks = [tick for tick, _classes in changes]
    out = []
    for note in notes:
        length = note.length
        for k in range(bisect.bisect_right(ticks, note.tick), len(changes)):
            tick, classes = changes[k]
            if tick >= note.tick + length:
                break
            if note.pitch % 12 not in classes:
                length = tick - note.tick
                break
        out.append(note if length == note.length else Note(note.tick, length, note.pitch, note.velocity))
    return _one_at_a_time(out, player)


def _one_at_a_time(notes, player, end=None):
    """Rules 3: a note ends where the same note is struck again (and, for the bass, where any next note starts), and
    nothing rings past `end` (the end of the region)."""
    ordered = sorted(notes, key=lambda n: (n.tick, n.pitch))
    starts = sorted({n.tick for n in ordered})
    following = {}
    out = []
    for note in reversed(ordered):
        stop = note.tick + note.length
        again = following.get(note.pitch)
        if again is not None and again < stop:
            stop = again
        if player == "bellows":
            later = bisect.bisect_right(starts, note.tick)
            if later < len(starts) and starts[later] < stop:
                stop = starts[later]
        if end is not None:
            stop = min(stop, end)
        following[note.pitch] = note.tick         # (the notes come latest first)
        length = max(1, stop - note.tick)
        out.append(note if length == note.length else Note(note.tick, length, note.pitch, note.velocity))
    return sorted(out, key=lambda n: (n.tick, n.pitch))


def _part_steps(bar, made, steps, run_start, chord_spans, part, player, settings, notes_of, plain=None):
    """A part's hand-made steps in one bar. made: [(event, notes)], the bar as the style plays it. A step "as the
    style plays it" plays the style's own notes on that step, at the step's loudness (or, where the style plays
    nothing on it in this bar, the player's main sound); any other sound is worked out from the chord and lasts until
    the next step. A fill still takes over where its run starts, and with passing notes on, a short note still leads
    into each chord change where no step starts. plain: rules 7, at the part's Loudness 0, `made` as the style plays
    it at Loudness 50 (None: `made` itself): a step "as the style plays it" plays those notes, at the step's loudness
    (Russell, 25 Oct 2026: at Loudness 0 the style's notes were silent, so the step played the player's main sound
    instead, a full chord on the keys). At any other Loudness it plays the notes as heard, so steps set as the Step
    pattern view shows them play the same. Returns [(event, notes)]."""
    pattern = steps["bars"][bar.pattern_index % len(steps["bars"])]
    limit = bar.steps if run_start is None else run_start
    on = [(step, velocity, sound) for step, velocity, sound in pattern if step < limit]
    step_rng = random.Random(_piece_seed(settings, "part", bar.index))
    style_notes, passing = {}, {}
    for event, event_list in made:
        if run_start is not None and event[0] >= run_start:
            continue
        where = passing if event[3] == "passing" else style_notes
        where.setdefault(int(round(event[0])), []).extend(event_list)
    if plain is not None:
        style_notes = {}
        for event, event_list in plain:
            if event[3] != "passing" and (run_start is None or event[0] < run_start):
                style_notes.setdefault(int(round(event[0])), []).extend(event_list)
    out = [(event, event_list) for event, event_list in made if run_start is not None and event[0] >= run_start]
    for k, (step, velocity, sound) in enumerate(on):
        following = on[k + 1][0] if k + 1 < len(on) else limit
        if sound == "style" and style_notes.get(step):
            found = style_notes[step]
            top = max(n.velocity for n in found)
            out.append(((step, 1, 1.0, "step:style", velocity),
                        [Note(n.tick, n.length, n.pitch, max(1, min(127, int(round(velocity * n.velocity / float(top))))))
                         for n in found]))
            continue
        sound = MAIN_SOUND[player] if sound == "style" else sound
        event = (step, max(1, following - step), 1.0, "step:" + sound, velocity)
        out.append((event, notes_of(event, step_rng)))
    if rules_4(settings):
        out = _steps_struck_again(bar, out, chord_spans, notes_of, step_rng)
    if part["passing"]:
        taken = [event for event, _notes in out]
        added = _passing_notes(bar, taken, chord_spans, rules_7(settings))[len(taken):]
        # eighth swing's triplet feel, as on the style's own passing notes (a passing note on an "a" joins the "and",
        # or is left out where something already starts there)
        locked = _triplet_lock(added + [(e[0], None) for e in taken], bar, settings["swing"], swing_grid(settings),
                               lambda e: None)
        added = [e for e in locked if len(e) > 2]
        for event in added:
            step = event[0]
            if run_start is not None and step >= run_start:
                continue
            out.append((event, passing.get(step) or notes_of(event, step_rng)))
    return out


def _steps_struck_again(bar, made, chord_spans, notes_of, step_rng):
    """Rules 4 (the second review, 24 Oct 2026): a hand-made step (the root, the chord, a power chord...) held
    across a chord change is cut there and struck again on the new chord, with its own sound and loudness (as the
    style's own held notes are, _struck_again_at_changes). Before, the notes the new chord does not have were cut
    (rules 3) and nothing struck the new chord, so the rest of the step was silent or one common tone rang on alone.
    A step "as the style plays it" plays the style's own notes, already cut and struck again as the style does (the
    Step pattern view shows that strike as a step of its own). made: [(event, notes)]; the hand-made events are
    those whose role starts with "step:"."""
    changes = sorted((start - bar.start) // STEP
                     for start, _end, _change in _spans_from(chord_spans, bar.start, bar.end)
                     if bar.start < start < bar.end and (start - bar.start) % STEP == 0)
    if not changes:
        return made
    out = []
    for event, notes in made:
        step, length, role = event[0], event[1], event[3]
        cuts = [c for c in changes if step < c < step + length]
        if not cuts or not role.startswith("step:"):
            out.append((event, notes))
            continue
        bounds = cuts + [step + length]
        cut_tick = bar.start + cuts[0] * STEP
        out.append(((step, cuts[0] - step) + tuple(event[2:]),
                    [n if n.tick + n.length <= cut_tick else Note(n.tick, max(1, cut_tick - n.tick), n.pitch, n.velocity)
                     for n in notes]))
        for a, b in zip(bounds, bounds[1:]):
            again = (a, b - a) + tuple(event[2:])
            out.append((again, notes_of(again, step_rng)))
    return out


def _tidy(notes):
    """Sorted, no two notes of the same pitch starting together."""
    seen = {}
    for note in notes:
        key = (note.tick, note.pitch)
        if key not in seen or note.velocity > seen[key].velocity:
            seen[key] = note
    return sorted(seen.values(), key=lambda n: (n.tick, n.pitch))


# ----------------------------------------------------------------------
# the one function
# ----------------------------------------------------------------------
# ----------------------------------------------------------------------
# a human feel (Russell, 21 Oct 2026: "make sure it sounds a bit more human because some performances sound a bit
# rigid ... both regular performances and then performances that have swing ... and all rhythm players"; and: "for
# electronic drummers we obviously don't need that logic ... but definitely for acoustic drummers")
# ----------------------------------------------------------------------
# Until 0.9.6 every note fell exactly on the grid (only its loudness varied), as a drum machine plays. People are a
# few milliseconds early or late, and not at random only: studies of drummers measure note-to-note timing that varies
# by about 5 to 10 ms, a time that drifts slowly as the band breathes, and a "pocket" of their own, most of all a
# backbeat played a little behind the beat in rock and pop (laid back), while the kick anchors the beat. Each player
# below gets that, in milliseconds (so it is the same feel at any tempo), after swing, so swung notes are human too.
# The Step pattern view stays on the grid, and so do the drum machines (dubstep, house, trap) and the synth (its
# arpeggios and gates are a sequencer's). Each performance has its own feel: Reforge changes it.
#   jitter: how far each note strays (one standard deviation, in ms; never more than 2.5 of them)
#   pocket: {sounds: (least, most)} ms, chosen per performance, + late, - early
#   roll: ms between the notes of a chord, low to high, at most (a keyboard player's chords are not one click)
_SNARES = (SNARE, SNARE2, CLAP, RIM)
_RIDES = (RIDE, RIDE_BELL, pp.RIDE2)
HUMAN_FEEL = {
    ("anvil", "rock"): {"jitter": 4.0, "pocket": {_SNARES: (3.0, 9.0), (HAT, OPEN_HAT) + _RIDES: (-2.0, 1.0)}},
    ("anvil", "hard_rock"): {"jitter": 3.5, "pocket": {_SNARES: (2.0, 7.0), (HAT, OPEN_HAT) + _RIDES: (-2.0, 1.0)}},
    ("anvil", "metal"): {"jitter": 2.5, "pocket": {_SNARES: (0.0, 3.0)}},
    ("anvil", "pop"): {"jitter": 3.5, "pocket": {_SNARES: (2.0, 8.0), (HAT, OPEN_HAT) + _RIDES: (-2.0, 1.0)}},
    ("anvil", "funk"): {"jitter": 3.0, "pocket": {_SNARES: (0.0, 4.0), (HAT, OPEN_HAT): (-1.5, 1.5)}},
    ("anvil", "jazz"): {"jitter": 5.0, "pocket": {_RIDES: (-4.0, 0.0), _SNARES + (KICK,): (0.0, 6.0)}},
    ("anvil", "hand_percussion"): {"jitter": 4.5, "pocket": {}},
    ("anvil", "shakers"): {"jitter": 4.0, "pocket": {}},
    "bellows": {"jitter": 4.0, "pocket": {"all": (0.0, 5.0)}},
    "ember": {"jitter": 4.0, "pocket": {"all": (-2.0, 3.0)}, "roll": 6.0},
    "hammer": {"jitter": 3.5, "pocket": {"all": (-1.0, 3.0)}},
}
DRIFT_MS = 4.0                  # how far the time drifts, slowly, beat by beat (the band breathes)
GRACE_TICKS = STEP * 45 // 100  # rules 8: the same drum struck again this soon is a flam's grace note and its stroke
CHORD_TICKS = 100               # notes this close (under a tenth of a beat) are one chord or strum (a six-string strum
                                # spreads over 70)


def human_feel(settings):
    """This player's and style's human feel (HUMAN_FEEL), or None when it plays on the grid."""
    return HUMAN_FEEL.get((settings["player"], settings["style"])) or HUMAN_FEEL.get(settings["player"])


# Where a region's feel comes from (Russell, 25 Oct 2026: "Play with the loop's own feel" and "Keep its feel"). Each
# note's own numbers come from its place in the song, and the drift is counted from the region's start, so the same
# performance somewhere else had a feel of its own there, a few milliseconds off: a copy carrying a loop on did not
# sound like the loop, nor a moved region like itself. A region that is moved or copied keeps where its feel came
# from in its settings, "feel_from": [anchor, into], the feel of a region that started at tick `anchor`, from `into`
# ticks into its playing. A region without one (every region of an older project) plays its own: (its start, 0).
# (clean_settings leaves out a feel_from as far as this: past the farthest place a song can have, bar 10000 of the
# longest bars, 32/1. The sixth review, 26 Oct 2026: it was 10 ** 12, and the drift is walked beat by beat up to
# where the feel comes from, so a damaged [0, 100000000000] took minutes and gigabytes each time it was played)
FEEL_LIMIT = (MAX_BARS + 1) * MAX_NUMERATOR * 4 * PPQ
# A feel_from's third item (the sixth review, 26 Oct 2026): the tempos of the place its feel comes from as they were
# when it was set, [[ticks from the anchor, bpm], ...] in order (freeze_feel), so its notes never move when that
# place changes later (a section with its own tempo moved there, or a time signature change that shifts a tempo
# change, moved them 1 to 11 ticks). One without them (none were saved outside 26 Oct 2026's work) plays as before,
# with the tempo found there each time.
FEEL_TEMPOS = 10000             # (the most it keeps: a region over more tempo changes keeps none)


def _clean_feel_tempos(raw):
    """A feel_from's tempos from a project file, or None when they are damaged."""
    if not isinstance(raw, (list, tuple)) or not 0 < len(raw) <= FEEL_TEMPOS:
        return None
    tempos = []
    for entry in raw:
        if not isinstance(entry, (list, tuple)) or len(entry) != 2:
            return None
        at, bpm = entry
        if type(at) is not int or abs(at) >= FEEL_LIMIT or type(bpm) not in (int, float) \
                or not MIN_BPM <= bpm <= MAX_BPM or (tempos and at <= tempos[-1][0]):
            return None
        tempos.append([at, float(bpm)])
    return tempos


def feel_origin(settings, start):
    """(anchor, into): where the human feel of a region starting at `start` with these settings comes from."""
    found = settings.get("feel_from")
    return (found[0], found[1]) if found else (start, 0)


def feel_tempos(settings):
    """The tempos kept with a feel_from (freeze_feel), or None: the tempo found where its feel comes from."""
    found = settings.get("feel_from")
    return found[2] if found and len(found) > 2 else None


def _with_a_feel(settings):
    """The clean settings, when they play with a human feel (so where it comes from matters); otherwise None."""
    clean = clean_settings(settings) if settings else None
    return clean if clean and new_rules(clean) and human_feel(clean) else None


def _feeling(settings, anchor, into, start, tempos=None):
    """New settings for a region starting at `start` that plays the feel (anchor, into), with the tempos kept there:
    none where that is its own. (A region's settings are never changed in place: an undo step holds them.)"""
    kept = dict(settings)
    if (anchor, into) == (start, 0):
        kept.pop("feel_from", None)
    else:
        kept["feel_from"] = [anchor, into] + ([tempos] if tempos else [])
    return kept


def keep_feel(settings, was_start, start, grid_shift=None):
    """A rhythm player region that started at tick was_start now starts at `start` (moved, nudged, pasted or duplicated,
    or its bars moved): it keeps the human feel it had, so it sounds exactly as it did. grid_shift: how far its notes
    moved (default: as far as the region; moved by part of a bar its notes stay on the bars, so they move only as far
    as the bar it starts in). Back where its feel comes from, it needs none. Returns the settings to give it (the same
    ones for a player with no human feel)."""
    clean = _with_a_feel(settings)
    if clean is None:
        return settings
    anchor, into = feel_origin(clean, was_start)
    moved = start - was_start
    return _feeling(settings, anchor, into + moved - (moved if grid_shift is None else grid_shift), start,
                    feel_tempos(clean))


def keep_loop_feel(settings, loop_settings, loop_start, loop_length, start, at):
    """A copy starting at `start` (settings: its own) carries a loop on (loop_settings: the loop's, from loop_start,
    loop_length ticks a time) with what the loop played from tick `at`: it plays the loop's own feel there. Returns
    the settings to give the copy."""
    if _with_a_feel(settings) is None:
        return settings
    loop = clean_settings(loop_settings) or {}
    anchor, into = feel_origin(loop, loop_start)
    return _feeling(settings, anchor, into + (at - loop_start) % max(1, loop_length), start, feel_tempos(loop))


def carry_feel(settings, start, into=0):
    """The settings of a copy of a region that starts at `start` (a copy of some bars, arrange.extract), with the
    human feel it plays written in, so it keeps it wherever the copy is put. into: how far into the region's playing
    the copy starts (a copy of a loop's repeats). Returns the settings to give the copy (new ones, as keep_feel)."""
    clean = _with_a_feel(settings)
    if clean is None:
        return settings
    anchor, own_into = feel_origin(clean, start)
    tempos = feel_tempos(clean)
    # (never left out: the copy goes somewhere else)
    return dict(settings, feel_from=[anchor, own_into + into] + ([tempos] if tempos else []))


def unfrozen(settings):
    """Whether a region's settings have a feel_from still without the tempos of where its feel comes from."""
    found = settings.get("feel_from") if isinstance(settings, dict) else None
    return isinstance(found, list) and len(found) == 2


def freeze_feel(settings, timeline, length):
    """The settings of a region `length` ticks long whose feel_from has no tempos yet, with the tempos of the place its
    feel comes from as they are in `timeline`: the song before the edit that gave it that feel (Session._freeze_feel),
    so a later change there never moves its notes. Returns the settings to give it."""
    clean = clean_settings(settings) if unfrozen(settings) else None
    found = clean.get("feel_from") if clean else None
    if not found or len(found) != 2:
        return settings
    anchor, into = found
    first, last = anchor + into, anchor + into + max(1, length)
    tempos = {into: float(timeline.tempo_at_tick(max(0, first)))}
    for change in timeline.tempos:
        tick = timeline.position_to_tick(change.bar, change.beat)
        if first < tick < last:
            tempos[tick - anchor] = float(change.bpm)
    if len(tempos) > FEEL_TEMPOS:
        return settings
    return dict(settings, feel_from=[anchor, into, [[at, bpm] for at, bpm in sorted(tempos.items())]])


def _humanize(notes, settings, timeline, start, end):
    """Each note moved by its own small amount, decided by the performance and the note's own place and sound (so
    changing one note, a hand-made step say, never moves another), plus the performance's pocket and a slow drift. A
    region moved or copied plays the feel it had where it came from (feel_origin)."""
    feel = human_feel(settings)
    if not feel or not notes:
        return notes
    base = _seed(settings, "human")
    # (a region moved or copied: each note's numbers, the drift and the tempo of its place where its feel comes from;
    # for any other region shift and into are 0, so it plays exactly as it always did)
    anchor, into = feel_origin(settings, start)
    shift = anchor + into - start
    frozen = feel_tempos(settings)          # (the tempos there as they were when it took that feel: freeze_feel)
    frozen_at = [at for at, _bpm in frozen] if frozen else None
    choose = random.Random(base)
    pocket = {sounds: choose.uniform(*span) for sounds, span in sorted(feel["pocket"].items(), key=str)}
    walk = [0.0]
    steps = random.Random(base + 1)

    def drift_at(beat):                       # a slow random walk, one step per beat, kept within DRIFT_MS
        while len(walk) <= beat:
            walk.append(max(-DRIFT_MS, min(DRIFT_MS, walk[-1] * 0.9 + steps.gauss(0.0, 0.8))))
        return walk[beat]

    prefix = str(base).encode("ascii")

    def own(*place):
        """A note's own random numbers (the same on every computer and run): (a bell-curve number, an even one)."""
        digest = hashlib.blake2b(prefix + repr(place).encode("ascii"), digest_size=16).digest()
        u1 = (int.from_bytes(digest[:6], "big") + 1) / float(2 ** 48 + 1)
        u2 = int.from_bytes(digest[6:12], "big") / float(2 ** 48)
        return math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2), int.from_bytes(digest[12:], "big") / 2.0 ** 32

    def ticks(ms, tick):
        if frozen:
            return ms / 1000.0 * frozen[max(0, bisect.bisect_right(frozen_at, tick - anchor) - 1)][1] / 60.0 * PPQ
        return ms / 1000.0 * timeline.tempo_at_tick(tick) / 60.0 * PPQ

    limit = 2.5 * feel["jitter"]
    drums = settings["player"] == "anvil"
    # rules 8: a flam's grace note moves with its stroke, so the flam stays as wide as it is played (each moved by
    # its own few milliseconds: a flam could close up to nothing or open to twice its width). A grace note: the same
    # sound struck again within GRACE_TICKS.
    strokes = {}
    if drums and rules_8(settings):
        last = {}
        for note in sorted(notes, key=lambda n: (n.tick, n.pitch), reverse=True):
            later = last.get(note.pitch)
            if later is not None and 0 < later - note.tick <= GRACE_TICKS:
                strokes[(note.tick, note.pitch)] = later
            last[note.pitch] = note.tick
    # what is played together: for a melodic player a chord or a strum (notes within CHORD_TICKS of its first, so a
    # strum's spread stays in order, all moved alike), for the drummer each note on its own (each limb)
    groups = []
    for note in sorted(notes, key=lambda n: (n.tick, n.pitch)):
        if not drums and groups and note.tick - groups[-1][0] <= CHORD_TICKS:
            groups[-1][1].append(note)
        else:
            groups.append((note.tick, [note]))
    out = []
    for tick, together in groups:
        # (rules 8: a flam's grace note takes every number of its stroke's, its drift too; any other note its own)
        at = strokes.get((tick, together[0].pitch), tick) if strokes else tick
        drift = drift_at(max(0, at - start + into) // PPQ)
        shared = own(tick + shift)[0] * feel["jitter"]
        rolled = 0.0
        for k, note in enumerate(together):
            if drums:
                ms = own(at + shift, note.pitch)[0] * feel["jitter"]
                ms += next((late for sounds, late in pocket.items() if note.pitch in sounds), 0.0)
            else:
                # a rolled chord, low to high: each note a little after the one below it (the review, 23 Oct 2026:
                # each note was its own random share of k times the roll, so a higher note could come first)
                if k:
                    rolled += own(tick + shift, note.pitch)[1] * feel.get("roll", 0.0)
                ms = shared + pocket.get("all", 0.0) + rolled
            ms = max(-limit, min(limit + 10.0, ms + drift))
            moved = int(round(note.tick + ticks(ms, max(0, at + shift))))
            out.append(Note(max(start, min(end - 1, moved)), note.length, note.pitch, note.velocity))
    if drums:
        grid = sorted(notes, key=lambda n: (n.tick, n.pitch))
        out = _chokes_after_their_hats(grid, _each_sound_in_order(grid, out, start, end))
    return sorted(out, key=lambda n: (n.tick, n.pitch))


def _each_sound_in_order(grid, moved, start, end):
    """Each drum sound's hits stay in the order of the grid, a tick apart at least (the review, 23 Oct 2026): at a
    fast tempo the few milliseconds each note moves could put a flam's grace note after its main hit, swap two 32nds
    of a roll or land them on one tick; and the hi-hat is one sound here, so a closed hi-hat struck on the same step as
    an open one stays before it instead of landing on or after it and choking it. moved[i] is grid[i] (in order of
    place, and of sound on a step) after moving."""
    voices = {}
    for i, note in enumerate(grid):
        voices.setdefault(HAT if note.pitch == OPEN_HAT else note.pitch, []).append(i)
    ticks = [n.tick for n in moved]
    for places in voices.values():
        # the same sound twice on one grid tick is one note played twice: it stays as it is
        apart = [k > 0 and (grid[places[k]].tick, grid[places[k]].pitch) != (grid[places[k - 1]].tick,
                                                                              grid[places[k - 1]].pitch)
                 for k in range(len(places))]
        for k in range(1, len(places)):
            if apart[k] and ticks[places[k]] <= ticks[places[k - 1]]:
                ticks[places[k]] = ticks[places[k - 1]] + 1
        for k in range(len(places) - 1, -1, -1):            # kept inside the region at its end
            if ticks[places[k]] > end - 1:
                ticks[places[k]] = end - 1
            if k + 1 < len(places) and apart[k + 1] and ticks[places[k]] >= ticks[places[k + 1]]:
                ticks[places[k]] = max(start, ticks[places[k + 1]] - 1)
    return [n if n.tick == tick else Note(tick, n.length, n.pitch, n.velocity) for n, tick in zip(moved, ticks)]


def _chokes_after_their_hats(grid, moved):
    """A half-open hi-hat is closed by a silent pedal note a sixteenth (or a thirty-second) after it: its choke.
    Each moves by its own few milliseconds, so at a very fast tempo the choke could land before its hat and the hat
    would ring open; the choke is kept just after its hat. moved[i] is grid[i] (in order of place) after moving."""
    last_open = None
    out = []
    for before, after in zip(grid, moved):
        if before.pitch == OPEN_HAT:
            last_open = after.tick
        elif before.pitch == PEDAL and before.velocity == 1 and last_open is not None and after.tick <= last_open:
            after = Note(last_open + 1, after.length, after.pitch, after.velocity)
        out.append(after)
    return out


def perform(settings, start, end, timeline, chord_changes, follow_hits=None, section_starts=(), for_steps=False,
            next_intensity=None, humanize=False, kit_levels=None, lead_into=None):
    """The notes a rhythm player plays in [start, end).

    settings: the region's player settings. chord_changes: the song's chord track (an empty one
    plays the key's own chord). follow_hits: [Hit] of the followed track, or None. section_starts:
    the ticks where the song's sections start (for a crash at the start of each section).
    next_intensity: drums only: the Intensity of the drummer region straight after this one (a louder one gets a
    hi-hat build in this one's last two bars).
    for_steps: what the Step pattern view starts from: the performance as heard, but without fills, swing or
    passing notes (they still come on top of hand-made steps), each drum piece with its own sounds (before the
    hi-hat's openness and the rim click change them).
    humanize: play with a human feel (human_feel; what is heard and exported), not exactly on the grid. Regions
    under the rules from before 10 Oct 2026 and the Step pattern view stay on the grid.
    kit_levels: drums only: the track's kit-piece loudness ({piece key: percent}; Track settings, every project);
    None or empty plays every piece as the drummer plays it.
    lead_into: rules 4, not the drums: the tick whose chord the last bar leads into (None: the region's end). A
    looping region leads back into its own first chord on every repeat but the last (Russell, 24 Oct 2026; see
    arrangement.sounding_notes).
    Same inputs, same notes."""
    settings = clean_settings(settings) or new_settings("anvil")
    bars = _bars(timeline, start, end)
    cut = rules_3(settings) and bars and bars[0].start < start
    if cut:
        _starting_partway(bars, start)
    if settings["player"] != "anvil" and not pp.piece_settings(settings, "part")["chords"]:
        chord_changes = []                 # the part plays the key's own chord, not the chord track
    chord_spans = chordtrack.spans(chord_changes, start, end, timeline)
    if settings["player"] != "anvil" and rules_4(settings):
        # rules 4 (the audit, 24 Oct 2026): a chord change off the sixteenth grid is played from the next sixteenth,
        # and the last bar leads into the chord after the region (the drummer is not changed)
        if cut:
            # the first bar's notes before the start (carried into the region, _carried_into_region) are worked out
            # from the chord playing there, not from the last span, which _chord_at falls back on before the first
            # (the chord after the region: a pad came in missing notes and the bass came in late)
            chord_spans = chordtrack.spans(chord_changes, bars[0].start, end, timeline)
        chord_spans = _chord_after_the_region(_changes_on_the_grid(chord_spans, bars), chord_changes, end,
                                              end if lead_into is None else lead_into, timeline)
    follow = settings["follow"] == "track" and follow_hits is not None

    def rng_for(index):
        return random.Random(_seed(settings, index))

    hits_in = [h for h in (follow_hits or []) if start <= h.tick < end]
    if rules_6(settings):
        hits_in = _hits_together(hits_in)      # (the drummer too: its kick followed each string of a strum)
    if settings["player"] == "anvil":
        notes, fill_bars, accent_count, matched = _perform_drums(settings, bars, chord_spans, hits_in, follow, rng_for,
                                                                 section_starts, for_steps, next_intensity,
                                                                 kit_levels)
    else:
        notes, fill_bars, accent_count, matched = _perform_melodic(settings, bars, chord_spans, hits_in, follow,
                                                                   rng_for, for_steps)
    if cut and settings["player"] != "anvil":
        notes = _carried_into_region(notes, start)
    notes = [n for n in notes if start <= n.tick < end]
    if humanize and not for_steps and new_rules(settings):
        notes = _humanize(notes, settings, timeline, start, end)
    if rules_3(settings) and settings["player"] != "anvil":
        # rules 3: nothing rings past the region's end (up to a beat did, over the next region), after the human
        # feel too (a note moved a little later kept its length)
        notes = _one_at_a_time(notes, settings["player"], end)
    return Performance(notes, fill_bars, accent_count, matched, len(hits_in))


CARRIED_AT_LEAST = STEP // 2     # a note held into a region's start is heard there when this much of it is left


def _starting_partway(bars, start):
    """Rules 3, a region starting partway through its first bar (the review, 23 Oct 2026): the crash on the region's
    first step (it was on the bar's first beat, before the region, so it was never heard), and the first whole bar
    plays the first bar of hand-made steps (the part of a bar before it plays the end of the last one)."""
    first = -(-(start - bars[0].start) // STEP)            # the first step at or after the start
    bars[0].crash_step = first if first < bars[0].steps else None
    if bars[0].crash_step is None and len(bars) > 1:
        bars[1].crash_step = 0                             # the region starts in the bar's last sixteenth
    for bar in bars:
        bar.pattern_index = bar.index - 1


def whole_bars(timeline, start, end):
    """The bars of a region from its first whole bar (as the Step pattern view shows them): a region that starts
    partway through a bar shows the bar after as bar 1 (the review, 23 Oct 2026). All of them when none is whole."""
    bars = _bars(timeline, start, end)
    if len(bars) > 1 and bars[0].start < start:
        return bars[1:]
    return bars


def _carried_into_region(notes, start):
    """Rules 3, a melodic player's region starting partway through a bar: a note struck before the start that still
    sounds after it is heard from the start, shortened (a whole note or a held chord was lost, so the region began in
    silence until the next chord; the review, 23 Oct 2026). A note struck at the start itself keeps its place."""
    struck = {n.pitch for n in notes if n.tick == start}
    out = [n for n in notes if n.tick >= start]
    for note in sorted((n for n in notes if n.tick < start), key=lambda n: -n.tick):   # the latest strike first
        left = note.tick + note.length - start
        if left >= CARRIED_AT_LEAST and note.pitch not in struck:
            struck.add(note.pitch)
            out.append(Note(start, left, note.pitch, note.velocity))
    return sorted(out, key=lambda n: (n.tick, n.pitch))


def summary(settings, performance, bars, follow_text=""):
    """'Anvil, dubstep, variation 2 of 6, 8 bars, 31 notes. Fills in bars 4 and 8.' plus how Follow went, and the
    pieces that are not as the style plays them."""
    player = PLAYERS[settings["player"]]
    style = player.style(settings["style"])
    text = "{}, {}, variation {} of {}, {} bar{}, {} note{}.".format(
        player.name, style.name.lower(), settings["variation"], variation_count(settings), bars,
        "" if bars == 1 else "s", len(performance.notes), "" if len(performance.notes) == 1 else "s")
    if performance.fill_bars:
        numbers = [str(b) for b in performance.fill_bars]
        joined = numbers[0] if len(numbers) == 1 else ", ".join(numbers[:-1]) + " and " + numbers[-1]
        text += " Fill{} in bar{} {}.".format("s" if len(numbers) > 1 else "", "s" if len(numbers) > 1 else "",
                                             joined)
    if follow_text:
        text += " " + follow_text
    pieces = pieces_words(settings)
    if pieces:
        text += " " + pieces
    return text


def pieces_words(settings):
    """'Pieces off: Ride. Hand-made: Snare. Changed: Hi-hat.' (empty when every piece is as the style plays
    it)."""
    stored = settings.get("pieces") or {}
    if not stored:
        return ""
    off, hand, changed = [], [], []
    for piece in pp.pieces_for(settings["player"]):
        own = stored.get(piece.key)
        if not own:
            continue
        name = piece.name if piece.kind != "part" else "the part"
        if own.get("on") is False:
            off.append(name)
        elif own.get("steps"):
            hand.append(name)
        else:
            changed.append(name)
    parts = []
    if off:
        parts.append("Off: {}.".format(pp.join_words(off)))
    if hand:
        parts.append("Hand-made: {}.".format(pp.join_words(hand)))
    if changed:
        parts.append("Changed: {}.".format(pp.join_words(changed)))
    return " ".join(parts)
