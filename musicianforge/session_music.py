"""Session features from version 0.8: the chord track, rhythm players (with Follow and Reforge),
and trimming and looping regions. Mixed into session.Session; like the rest of the Session,
nothing here touches a window, so it is all tested headless."""

import copy
import dataclasses
import json
import logging
import os

from . import arrangement, chords, keyboard_map, onsets, player_pieces, players, regions, theory
from .song import AUDIO_RATE, MAX_BARS, NO_TRACK_YET, Instrument, Note
from .timeline import format_number

log = logging.getLogger("musicianforge.session")

FOLLOW_CHOICES = ("chords", "track", "none")
FOLLOW_NAMES = {"chords": "Chord track", "track": "Another track", "none": "Nothing (the style alone)"}
COALESCE = ("intensity", "complexity", "fills", "fill_complexity", "swing", "follow_amount", "sensitivity")
SETTING_WORDS = {"style": "style", "intensity": "intensity", "complexity": "complexity", "fills": "fill amount",
                 "fill_complexity": "fill complexity",
                 "swing": "swing", "swing_note": "swing feel", "follow": "follow", "follow_track": "track to follow",
                 "follow_amount": "follow amount", "sensitivity": "hit sensitivity",
                 "play_after_reforge": "play after Reforge"}
PIECE_COALESCE = ("busy", "level", "ghost_level", "octave")       # sliders and number boxes: one undo step per run
REFORGE_WORDS = "Regenerated performance"     # what Reforge says, and nothing more (Russell, 21 Oct 2026)


def for_each_selected_region(method):
    """While the rhythm player editor is open on several selected regions (Russell, 10 Oct 2026: "if multiple
    regions are selected the Open region button ... edits all the regions"), a change to the region the editor
    is on is made to every one of them too, as one undo step. A change one of the others cannot take (a variation
    its style does not have, say) leaves that one as it was."""
    def wrapped(self, track_id, index, *args, **kwargs):
        group = getattr(self, "player_group", None)
        if not group or getattr(self, "_in_player_group", False) or group[0] != track_id:
            return method(self, track_id, index, *args, **kwargs)
        track = self.song.track_by_id(track_id)
        here = track.note_regions[index].start if track is not None and 0 <= index < len(track.note_regions) else None
        others = [start for start in group[1] if start != here]
        if here not in group[1] or not others:
            return method(self, track_id, index, *args, **kwargs)
        key = (method.__name__, track_id, tuple(sorted(group[1])), args[:1], tuple(sorted(kwargs)))
        reforging = method.__name__ == "reforge"
        # one undo step per run of a slider, as for one region (COALESCE, PIECE_COALESCE); Space on a piece twice
        # is two steps (until the review of 24 Oct 2026 every change to several regions joined the one before)
        changed = [k for k in kwargs if k != "speak"]
        merge = len(changed) == 1 and changed[0] in (COALESCE if method.__name__ == "update_player" else
                                                     PIECE_COALESCE if method.__name__ == "update_piece" else ())
        self._in_player_group = True
        try:
            with self.edit_group("{} in {} regions".format(method.__name__.replace("_", " "), len(group[1])),
                                 merge=merge, merge_key=key):
                # a Reforge plays its region once every region has its new performance (below)
                result = method(self, track_id, index, *args, **(dict(kwargs, play=False) if reforging else kwargs))
                turn_words = getattr(self, "turn_words", None)   # update_piece: what the editor's region said
                # the others say nothing, and a Reforge plays only the region in the editor (the final review,
                # 10 Oct 2026: each one took the playing over in turn, so the last region of the selection played)
                quiet = dict(kwargs, speak=False)
                if reforging:
                    quiet["play"] = False
                stayed = 0
                for start in others:
                    other = next((i for i, r in enumerate(self.song.track_by_id(track_id).note_regions)
                                  if r.start == start and r.player), None)
                    if other is None:
                        continue
                    try:
                        method(self, track_id, other, *args, **quiet)
                    except ValueError:
                        stayed += 1              # a variation its style does not have, hand-made steps...
                self.turn_words = turn_words
                # a Reforge of several says only "Regenerated performance", as one does (Russell, 21 Oct 2026)
                if stayed:                       # said, so a change that missed some regions is never a surprise
                    self.announce("{} of the {} regions could not take that and stayed as {} {}".format(
                        stayed, len(group[1]), "it" if stayed == 1 else "they", "was" if stayed == 1 else "were"))
        finally:
            self._in_player_group = False
        if reforging and kwargs.get("play", True) and not self.engine.playing:
            settings = players.clean_settings(self.song.track_by_id(track_id).note_regions[index].player)
            if settings and settings.get("play_after_reforge", True):
                self.play_note_region(track_id, index)
        return result
    wrapped.__name__ = method.__name__
    wrapped.__doc__ = method.__doc__
    return wrapped



def builds_into(settings):
    """Whether a looping drummer region's last repeat builds into the louder drummer that starts where the loop's
    playing stops (Russell, 25 Oct 2026, 0.9.11: "Yes, in the last repeat"): rules 7. Before, only a drummer that
    started where the region's first play ends was seen, so a looping region never built. When the louder drummer
    cuts that repeat short, the part of it that is heard builds, in its last bars ("Lead in wherever it is cut";
    MusicMixin._lead_in_where_cut)."""
    return bool(settings) and settings["player"] == "anvil" and players.rules_7(settings)


def leads_into_a_chord(settings):
    """Whether a region's last bar leads into the chord that follows it (players._chord_after_the_region): a bass,
    keys, synth or guitar region under rules 4."""
    return bool(settings) and settings["player"] != "anvil" and players.rules_4(settings)


def in_the_groove(settings, piece_key):
    """Whether the region's variation plays this piece in its groove (always for the part)."""
    if settings["player"] != "anvil" or piece_key == "part":
        return True
    table = player_pieces.style_table(settings["style"], settings["variation"], players._DRUM_STYLES)
    return bool(player_pieces.piece_rows(table, player_pieces.PIECE_BY_KEY[piece_key]))

class HandMadeSteps(ValueError):
    """Changing the variation would reset hand-made steps: the message says which, for the warning."""


def _steps_have_hits(steps):
    """True for hand-made steps with at least one hit (steps that sound; all of them taken away turn nothing on)."""
    return isinstance(steps, dict) and any(bar for bar in steps.get("bars") or ())


class MusicMixin:
    # ------------------------------------------------------------------
    # the chord track
    # ------------------------------------------------------------------
    def _flats_at(self, tick):
        key = self.song.timeline.key_at_tick(tick)
        return theory.key_prefers_flats(key.tonic, key.scale)

    def describe_chord(self, index):
        change = self.song.chords[index]
        return chords.describe_change(change, self.song.timeline, self._flats_at(change.tick))

    def chord_at_playhead(self):
        """Control+Shift+H in a list, or the status: the chord playing now."""
        tick = self.position_tick()
        change = chords.chord_at(self.song.chords, tick)
        if change is None:
            return "No chord yet. The chord track is empty here, so rhythm players use the key's own chord."
        return "{}: {}".format(self.describe_position(tick), chords.name(change, self._flats_at(change.tick)))

    def set_chord(self, bar, beat, root, quality, bass=None, replacing=None, speak=True):
        """Add a chord change (or replace the one at `replacing`). Returns its place in the chord track.
        speak=False: the Chord track window's list lands on the chord change, and the screen reader reads its line
        ("Bar 5, beat 1: G major"), which is all that is said here, so nothing is said (said as well, NVDA said the
        line twice; the keyboard monkey, 26 Oct 2026)."""
        tl = self.song.timeline
        if int(bar) < 1:
            # (a chord before bar 1 saved a project that could not be opened again: "a chord change cannot start
            # before the song"; the review, 24 Oct 2026)
            raise ValueError("A chord change must be at bar 1 or later")
        beats = tl.time_signature_at_bar(int(bar)).numerator
        if not 1.0 <= float(beat) < beats + 1.0:
            raise ValueError("Bar {} has {} beats, so the beat must be from 1 to {}".format(bar, beats, beats))
        if quality not in chords.QUALITY_KEYS:
            raise ValueError("Unknown chord type")
        tick = tl.position_to_tick(int(bar), float(beat))
        if replacing is not None and any(c.tick == tick for i, c in enumerate(self.song.chords) if i != replacing):
            # moved onto another chord change: refused in words, like an automation point (the third review of 25 Oct
            # 2026; it silently took that change's place). Adding a chord at a beat that has one still replaces it.
            raise ValueError("Another chord change is already at bar {}, beat {}, so this one was not moved. Choose "
                             "another beat, or edit that one instead".format(int(bar), format_number(float(beat))))
        change = chords.ChordChange(tick, int(root) % 12, quality, None if bass is None else int(bass) % 12)
        with self.edit("chord change"):
            items = [c for i, c in enumerate(self.song.chords) if i != replacing]
            items = [c for c in items if c.tick != tick] + [change]
            self.song.chords = chords.sort(items)
        index = next(i for i, c in enumerate(self.song.chords) if c.tick == tick)
        if speak:
            self.announce(self.describe_chord(index))
        return index

    def remove_chord(self, index):
        if not 0 <= index < len(self.song.chords):
            raise ValueError("That chord change is not there any more")
        with self.edit("remove chord change"):
            del self.song.chords[index]
        self.announce("Chord change removed. {} left".format(self._count_words(len(self.song.chords), "chord change")))

    def _span_ticks(self, start_bar, end_bar):
        tl = self.song.timeline
        start_bar = max(1, int(start_bar))
        end_bar = max(start_bar + 1, int(end_bar))
        return start_bar, end_bar, tl.bar_to_tick(start_bar), tl.bar_to_tick(end_bar)

    def fill_chords(self, progression, start_bar, end_bar, bars_per_chord=1, sevenths=False):
        """Fill bars start_bar .. end_bar - 1 with a progression (an index into chords.PROGRESSIONS),
        built from the song's key in each bar. Replaces the chord changes there. Returns how many."""
        name, degrees = chords.PROGRESSIONS[int(progression)]
        start_bar, end_bar, t0, t1 = self._span_ticks(start_bar, end_bar)
        made = chords.progression_chords(self.song.timeline, start_bar, end_bar, degrees, max(1, int(bars_per_chord)),
                                         sevenths)
        self._replace_chords(t0, t1, made, "fill chords")
        self.announce("Chord track filled from bar {} to bar {} with {}: {}".format(
            start_bar, end_bar - 1, name.split(":")[0].split(" (")[0], self._chord_list_words(made)))
        return len(made)

    def chords_from_track(self, track_id, start_bar, end_bar, step="bar"):
        """Work out the chord track from what a track plays (for example, chord strips you recorded)."""
        track = self.song.track_by_id(track_id)
        if track is None or track.is_audio:
            raise ValueError("Choose an instrument track that has notes")
        start_bar, end_bar, t0, t1 = self._span_ticks(start_bar, end_bar)
        notes = self.sounding_notes(track)
        if track.instrument.is_drum_kit or not any(t0 <= n.tick < t1 for n in notes):
            raise ValueError("{} has no notes to work chords out from between bars {} and {}".format(
                track.name, start_bar, end_bar - 1))
        made = chords.chords_from_notes(notes, self.song.timeline, t0, t1, step)
        self._replace_chords(t0, t1, made, "chords from track")
        self.announce("Worked out {} from {}: {}".format(self._count_words(len(made), "chord change"), track.name,
                                                         self._chord_list_words(made)))
        return len(made)

    def clear_chords(self, start_bar, end_bar):
        start_bar, end_bar, t0, t1 = self._span_ticks(start_bar, end_bar)
        removed = sum(1 for c in self.song.chords if t0 <= c.tick < t1)
        self._replace_chords(t0, t1, [], "clear chords")
        self.announce("Removed {}".format(self._count_words(removed, "chord change")))
        return removed

    def _replace_chords(self, t0, t1, made, label):
        with self.edit(label):
            kept = [c for c in self.song.chords if not t0 <= c.tick < t1]
            self.song.chords = chords.sort(kept + list(made))

    def _chord_list_words(self, made, limit=8):
        names = [chords.short_name(c, self._flats_at(c.tick)) for c in made[:limit]]
        text = ", ".join(names)
        if len(made) > limit:
            text += ", and {} more".format(len(made) - limit)
        return text or "none"

    # ------------------------------------------------------------------
    # rhythm players
    # ------------------------------------------------------------------
    def _player_region(self, track_id, index):
        track = self.song.track_by_id(track_id)
        if track is None or track.is_audio or not 0 <= index < len(track.note_regions):
            raise ValueError("That region is not there any more")
        region = track.note_regions[index]
        if not region.player:
            raise ValueError("This is not a rhythm player region. Add one with New rhythm player (Control+Shift+R).")
        return track, region

    def is_player_region(self, track_id, index):
        track = self.song.track_by_id(track_id)
        return bool(track is not None and not track.is_audio and 0 <= index < len(track.note_regions)
                    and track.note_regions[index].player)

    def player_patch(self, player_key, style_key):
        """The patch a style starts with (an instrument the sound set lacks falls back to its bank 0 version)."""
        style = players.PLAYERS[player_key].style(style_key)
        bank, program, name = style.patch
        if player_key == "hammer":
            return style.patch      # a guitar pack not downloaded yet: the synthesizer plays a stand-in until it is
        if not self._preset_available(bank, program):
            fallback = (128, 0) if bank == 128 else (0, program)     # a kit falls back to the standard kit
            for preset in self.presets:
                if (preset.bank, preset.program) == fallback:
                    return (preset.bank, preset.program, preset.name)
        for preset in self.presets:
            if (preset.bank, preset.program) == (bank, program):
                return (bank, program, preset.name)
        return style.patch

    def _preset_available(self, bank, program):
        if not self.presets:
            return True
        return any(p.bank == bank and p.program == program and not getattr(p, "missing", False) for p in self.presets)

    def add_player_region(self, player_key, style_key=None, start_tick=None, end_tick=None, track_id=None):
        """A rhythm player region: on a new track (track_id None) or on an instrument track, from start_tick
        to end_tick (default: the section the playhead is in). Whatever was there is replaced.
        Returns (track id, region index)."""
        if self.engine.recording:
            raise ValueError("Stop recording before adding a rhythm player")
        if player_key not in players.PLAYERS:
            raise ValueError("Unknown rhythm player")
        player = players.PLAYERS[player_key]
        settings = players.new_settings(player_key, style_key)
        if start_tick is None or end_tick is None:
            index = self.current_section_index()
            start_tick, end_tick = self.section_ticks(index)
        start_tick, end_tick = int(start_tick), int(end_tick)
        if end_tick <= start_tick:
            raise ValueError("A rhythm player region needs at least one beat")
        bank, program, patch_name = self.player_patch(player_key, settings["style"])
        if track_id is not None:
            existing = self.song.track_by_id(track_id)
            if existing is None or existing.is_audio:
                raise ValueError("Rhythm players go on instrument tracks")
        end_bar_before = self.song.end_bar()     # (_new_length_words: put past the end, the last section grows)
        loops = self._loop_stops()      # (put in a loop's repeats, the new region stops the loop there)
        with self.edit("add {}".format(player.name)):
            if track_id is None:
                position = self.song.index_of(self.selected_track_id) + 1 if self.selected_track_id else None
                track = self.song.add_track(player.title.replace(", ", " (", 1) + ")",
                                            Instrument(bank, program, patch_name), index=position)
            else:
                track = self.song.track_by_id(track_id)
            regions.clear_span(track, start_tick, end_tick)
            region = regions.claim(track, start_tick, end_tick, player=settings)
            track_id = track.id
        track = self.song.track_by_id(track_id)
        index = next(i for i, r in enumerate(track.note_regions) if r.start == region.start)
        self.selected_track_id = track_id
        self.notify("selection")
        words = "Added a rhythm player region on {}. {}".format(track.name, self.player_summary(track_id, index))
        longer = self._new_length_words(end_bar_before)
        if longer:
            words += (" " if words.endswith(".") else ". ") + longer
        self.announce(self._and_loops(words, self._loop_words(loops)))      # (its words, the new length, the loops)
        return track_id, index

    def add_player_region_here(self, track_id=None):
        """New rhythm player region (Russell, 10 Oct 2026: a new section has no region, and there was no way to give
        a rhythm player track one there): on a track that already has a rhythm player, a region at the playhead that
        fills the empty stretch of the section the playhead is in. It is the same player and style as the nearest
        player region (the one before the playhead, or else the one after), starting fresh from that style's
        defaults and its first variation, not the other region's settings (Russell: "you don't want it to use the
        previous settings of the previous region"). Returns (track id, region index)."""
        if self.engine.recording:
            raise ValueError("Stop recording before adding a region")
        track_id = self.selected_track_id if track_id is None else track_id
        track = self.song.track_by_id(track_id)
        if track is None:
            raise ValueError(NO_TRACK_YET if not self.song.tracks else
                             "There is no track selected. Press Control+T to add one.")
        players_here = [r for r in track.note_regions if r.player] if not track.is_audio else []
        if not players_here:
            raise ValueError("{} has no rhythm player yet, so New player region has nothing to play on. Press "
                             "Control+Shift+R for a new rhythm player.".format(track.name))
        tick = self.position_tick()
        song_end = self.song.song_end_tick()
        sounding = []                                    # (start, end heard, region), loops included
        for i, region in enumerate(track.note_regions):
            _count, stop = arrangement.note_region_repeats(track, i, song_end)
            sounding.append((region.start, max(region.end, stop), region))
        for i, (first, stop, region) in enumerate(sounding):
            if first <= tick < stop:
                raise ValueError("There is already a region here: {}. Move the playhead to an empty stretch, for "
                                 "example into the new section.".format(self.region_name(track_id, i)))
        section_start, section_end = self.section_ticks(self.current_section_index(tick))
        start = max([section_start] + [stop for _first, stop, _r in sounding if stop <= tick])
        end = min([section_end] + [first for first, _stop, _r in sounding if first > tick])
        if end <= start:
            # only at the end of the song, where a song played to its end stays (0.9.11), with a region or its loop
            # playing up to it: no bars are left there, and it stopped with "Something went wrong" (Russell, 25 Oct
            # 2026)
            raise ValueError("There is no empty stretch at the end of the song. Add a section first.")
        before = [r for first, _stop, r in sounding if r.player and first <= tick]
        source = before[-1] if before else next(r for first, _stop, r in sounding if r.player)
        nearest = players.clean_settings(source.player)
        if nearest is None:
            raise ValueError("The rhythm player on {} could not be read".format(track.name))
        settings = players.new_settings(nearest["player"], nearest["style"])     # the style's defaults, variation 1
        player = players.PLAYERS[settings["player"]]
        with self.edit("add {} region".format(player.name)):
            region = regions.claim(self.song.track_by_id(track_id), start, end, player=copy.deepcopy(settings))
        track = self.song.track_by_id(track_id)
        index = next(i for i, r in enumerate(track.note_regions) if r.start == region.start)
        self.notify("selection")
        tl = self.song.timeline
        first_bar, last_bar = tl.tick_to_bar(start), tl.tick_to_bar(end - 1)
        where = "bar {}".format(first_bar) if first_bar == last_bar else "bars {} to {}".format(first_bar, last_bar)
        self.announce("Added a rhythm player region on {}, {}: {}, variation 1 of {}".format(
            track.name, where, players.describe_settings(settings), players.variation_count(settings)))
        return track_id, index

    def player_settings(self, track_id, index):
        _track, region = self._player_region(track_id, index)
        return players.clean_settings(region.player)

    @for_each_selected_region
    def update_player(self, track_id, index, speak=True, **changes):
        """Change a rhythm player's settings (each change is one undo step; moving one slider several
        times in a row is a single step). Returns the summary. The variation is changed with set_variation,
        and the performance only by Reforge."""
        track, region = self._player_region(track_id, index)
        settings = players.clean_settings(region.player)
        before = copy.deepcopy(settings)
        old_style = settings["style"]
        reset_note = ""
        for key, value in changes.items():
            if key == "style":
                if value not in [s.key for s in players.PLAYERS[settings["player"]].styles]:
                    raise ValueError("Unknown style")
                settings["style"] = value
                # a style with fewer variations starts again at its first
                if settings["variation"] > players.variation_count(settings):
                    settings["variation"] = 1
                    reset_note = " This style has {} variations, so it is on variation 1.".format(
                        players.variation_count(settings))
            elif key == "follow":
                if value not in FOLLOW_CHOICES:
                    raise ValueError("Unknown Follow choice")
                settings["follow"] = value
            elif key == "follow_track":
                settings["follow_track"] = None if value is None else int(value)
            elif key == "play_after_reforge":
                settings["play_after_reforge"] = bool(value)
            elif key == "swing_note":
                if value not in players.SWING_NOTES:
                    raise ValueError("Swing feel is eighth notes or sixteenth notes")
                settings["swing_note"] = value
            elif key in players.SETTING_RANGES:
                low, high = players.SETTING_RANGES[key]
                settings[key] = int(max(low, min(high, int(value))))
            else:
                raise ValueError("Unknown setting {}".format(key))
        if settings["follow"] == "track":
            problem = self._follow_problem(track, settings.get("follow_track"))
            if problem:
                raise ValueError(problem)
        patch_note = ""
        new_patch = None
        if settings["style"] != old_style:
            player_key = settings["player"]
            old_patch = self.player_patch(player_key, old_style)
            if (track.instrument.bank, track.instrument.program) == old_patch[:2]:
                new_patch = self.player_patch(player_key, settings["style"])
                if new_patch[:2] != old_patch[:2]:
                    patch_note = " Patch {}.".format(new_patch[2])
            settings["swing"] = players.PLAYERS[player_key].style(settings["style"]).swing
            if "swing_note" not in changes:          # a new style starts on its own swing feel, as its own swing
                settings["swing_note"] = players.natural_swing_note(player_key, settings["style"])
        self.turn_words = None
        if settings["style"] != old_style and settings["player"] == "anvil":
            self.turn_words = self._turns_after_a_change(before, settings)
        # 0.9.15: metal and hard rock drummers at Intensity 100, and back to 60 when leaving them untouched; an
        # Intensity moved by hand is the user's own
        intensity_note = ""
        if "intensity" in changes:
            settings.pop("intensity_auto", None)
        else:
            intensity_note = players.intensity_after_style_change(settings, old_style)
        # for the player editor, which says them after the Style list's own reading (as turn_words)
        self.intensity_words = intensity_note.strip().rstrip(".") or None
        merge = len(changes) == 1 and next(iter(changes)) in COALESCE
        what = SETTING_WORDS.get(next(iter(changes)), "settings") if len(changes) == 1 else "settings"
        label = "{} {}".format(players.PLAYERS[settings["player"]].name, what)
        if settings != before or new_patch is not None:        # nothing changed: no undo step
            with self.edit(label, merge=merge, merge_key=(track_id, region.start)):
                target = self.song.track_by_id(track_id)
                players.to_todays_rules(settings)          # changed by hand: it plays by today's rules
                target.note_regions[index].player = settings
                if new_patch is not None:
                    target.instrument = Instrument(*new_patch)
        text = self.player_summary(track_id, index) + patch_note + reset_note + intensity_note
        if speak:
            self.announce(text)
        return text

    def set_player_patch(self, track_id, preset):
        """The patch (instrument or kit) a rhythm player plays: the track's instrument."""
        self.set_instrument(track_id, preset)

    @for_each_selected_region
    def reforge(self, track_id, index, speak=True, play=True):
        """A new performance of the same region: the fills and the small details change, the variation (the groove
        or part itself) and every setting stay (Russell, 8 Oct 2026). Control+Z goes back to the one before.
        speak and play False: the other regions of several edited together (for_each_selected_region), which
        neither say anything nor take over the playing from the region in the editor."""
        track, region = self._player_region(track_id, index)
        settings = players.clean_settings(region.player)
        settings["performance"] = players.random_performance(settings["performance"])
        settings.pop("feel_from", None)        # (a new performance plays a feel of its own where it is: keep_feel)
        with self.edit("reforge"):
            players.to_todays_rules(settings)               # changed by hand: it plays by today's rules
            self.song.track_by_id(track_id).note_regions[index].player = settings
        text = REFORGE_WORDS                    # all it says (Russell, 21 Oct 2026)
        if speak:
            self.announce(text)
        # while the song plays, the new performance comes in where the playhead is and the playing goes on (Russell,
        # 25 Oct 2026: "it should just keep playing, even when you regenerate it ... so you can rapidly sample
        # different generations"); stopped, Play after Reforge plays the region once from its start
        if play and settings.get("play_after_reforge", True) and not self.engine.playing:
            self.play_note_region(track_id, index)
        return text

    def variation_warning(self, track_id, index, variation):
        """The warning to show before going to `variation`, or "" when nothing hand-made would be reset."""
        settings = self.player_settings(track_id, index)
        made = player_pieces.hand_made(settings)
        if not made or int(variation) == settings["variation"]:
            return ""
        names = [p.name if p.kind != "part" else "the part" for p in made]
        return ("Changing to variation {} resets your hand-made steps on {}. Change the variation?".format(
            int(variation), player_pieces.join_words(names)))

    @staticmethod
    def variation_words(settings):
        """'Variation 3 of 6': all that is said when the variation changes (Russell, 10 Oct 2026: it read out the
        whole summary; the Variation list and the summary box still describe it)."""
        return "Variation {} of {}".format(settings["variation"], players.variation_count(settings))

    @for_each_selected_region
    def set_variation(self, track_id, index, variation, reset_steps=False, speak=True):
        """Go to another variation of the style (its own groove or part). Hand-made steps are reset with it, so
        unless reset_steps is True (after the warning), HandMadeSteps is raised with the warning's words first.
        One undo step brings the old variation and the hand-made steps back together. speak False: say nothing
        (the Variation list, which the screen reader reads, made the change)."""
        track, region = self._player_region(track_id, index)
        settings = players.clean_settings(region.player)
        count = players.variation_count(settings)
        variation = int(variation)
        if not 1 <= variation <= count:
            raise ValueError("This style has variations 1 to {}".format(count))
        if variation == settings["variation"]:                  # already there: nothing is reset
            text = self.variation_words(settings)
            if speak:
                self.announce(text)
            return text
        warning = self.variation_warning(track_id, index, variation)
        if warning and not reset_steps:
            raise HandMadeSteps(warning)
        before = copy.deepcopy(settings)
        settings["variation"] = variation
        for stored in settings["pieces"].values():
            stored.pop("steps", None)
        settings["pieces"] = {key: value for key, value in settings["pieces"].items() if value}
        # The hi-hat, the ride and the crash go back to what the new groove plays (_turns_after_a_change; 0.9.12,
        # Russell, 10 Nov 2026), so the cymbal the variation keeps time on always plays: a cymbal that kept time with
        # hand-made steps and has nothing to play now the steps are gone gives the turn back the same way.
        # self.turn_words says what changed ("Ride off, hi-hat on"), or None.
        self.turn_words = None
        words = [self._turns_after_a_change(before, settings)]
        with self.edit("variation"):
            players.to_todays_rules(settings)               # changed by hand: it plays by today's rules
            self.song.track_by_id(track_id).note_regions[index].player = settings
        text = self.variation_words(settings)
        self.turn_words = ". ".join(w for w in words if w) or None
        if speak:
            self.announce(text)
        return text

    def next_variation(self, track_id, index, step=1, reset_steps=False):
        """The next (or with step -1, the previous) variation; at either end it says so."""
        settings = self.player_settings(track_id, index)
        target = settings["variation"] + step
        if not 1 <= target <= players.variation_count(settings):
            text = "{} is the {} variation".format(self.variation_words(settings), "last" if step > 0 else "first")
            self.announce(text)
            return text
        return self.set_variation(track_id, index, target, reset_steps)

    def previous_variation(self, track_id, index, reset_steps=False):
        return self.next_variation(track_id, index, -1, reset_steps)

    # -- the pieces of a rhythm player (0.9.2) ------------------------------
    def kit_program(self, track_id):
        """The drum kit's program number when the track plays a drum kit (for the Forge kits' own sound names)."""
        track = self.song.track_by_id(track_id)
        return track.instrument.program if track is not None and track.instrument.bank == 128 else None

    def kit_notes(self, track_id):
        """The drum notes the track's kit has, or None when it has every one (a GeneralUser GS kit)."""
        return keyboard_map.KIT_NOTES.get(self.kit_program(track_id))

    def piece_settings(self, track_id, index, piece_key):
        """Every setting of one piece, with "on" as it plays (player_pieces.piece_on: off when the groove has
        nothing for it, unless turned on by hand)."""
        settings = self.player_settings(track_id, index)
        full = player_pieces.piece_settings(settings, piece_key)
        full["on"] = player_pieces.piece_on(settings, piece_key, in_the_groove(settings, piece_key))
        return full

    def describe_pieces(self, track_id, index):
        """The Kit pieces list (or the part's line): [(piece key, words)]."""
        settings = self.player_settings(track_id, index)
        table = None
        if settings["player"] == "anvil":
            table = player_pieces.style_table(settings["style"], settings["variation"], players._DRUM_STYLES)
        kit, notes = self.kit_program(track_id), self.kit_notes(track_id)
        meter = None
        if settings["player"] == "anvil":   # (the Hi-hat pedal's line is worked out in the region's first bar's meter)
            _track, region = self._player_region(track_id, index)
            tl = self.song.timeline
            signature = tl.time_signature_at_bar(tl.tick_to_bar(region.start))
            meter = (signature.numerator, signature.denominator)
        found = []
        for piece in player_pieces.pieces_for(settings["player"]):
            groove = True if table is None else bool(player_pieces.piece_rows(table, piece))
            found.append((piece.key, player_pieces.describe_piece(settings, piece.key, groove, kit, notes, meter)))
        return found

    def describe_piece(self, track_id, index, piece_key):
        return dict(self.describe_pieces(track_id, index))[piece_key]

    @staticmethod
    def _turn_states(settings):
        """{piece key: 'on' or 'off'} for the ride, the hi-hat, the crash and the toms (player_pieces.turn_state)."""
        return {key: player_pieces.turn_state(settings, key, in_the_groove(settings, key))
                for key in tuple(player_pieces.TAKES_TURNS) + ("crash", "toms")}

    def _take_turns(self, before, settings, piece_key, changes):
        """The ride and the hi-hat taking turns (player_pieces.TAKES_TURNS; every project, Russell, 23 and 24 Oct
        2026), on a drummer a real drummer plays: after a change to this piece (already in settings, before is the
        region's settings before it), changes the other in settings. When this piece starts playing by hand (Space,
        Play this piece, a Pattern, hand-made steps) the other is turned off, marked off for this one; when this
        piece stops, the other comes back if this one had turned it off. Returns what a ride with nothing of its own
        to play was given ("the hi-hat's rhythm", "eighth notes") or None. Nothing happens unless the piece starts
        or stops playing by hand, so an older region with the ride and the hi-hat both on keeps them both until
        then."""
        others = player_pieces.takes_turns(settings["style"], piece_key)
        # A piece the other turned off ("off_for") comes back whatever the style is now: a region changed to a drum
        # machine after the ride took the hi-hat's turn in rock still says "Hi-hat: off, the ride keeps time", and
        # turning that ride off would leave nothing keeping time (the review of 24 Oct 2026). Turning on takes the
        # other's turn only on a drummer a real drummer plays (takes_turns).
        taken = player_pieces.TAKES_TURNS.get(piece_key, ())
        if settings["player"] == "anvil" and piece_key == "crash" and "on" in changes:
            self._crash_turned(before, settings)        # (0.9.12: where the groove keeps time on the crash)
        if settings["player"] == "anvil" and piece_key == "crash":
            self._crash_wash_turned(before, settings)   # (0.9.13: a Pattern of its own that keeps time)
        if settings["player"] == "anvil" and piece_key == "toms":
            self._toms_turned(before, settings, changes)    # (0.9.13: the Toms take the hand that keeps time)
        if settings["player"] != "anvil" or not taken:
            return None
        pieces = settings["pieces"]
        hand = self._hand

        def change(key, **values):
            own = dict(pieces.get(key, {}))
            for name, value in values.items():
                if name == "on":
                    self._store_on(settings, key, own, value)
                elif value:
                    own[name] = value
                else:
                    own.pop(name, None)
            if own:
                pieces[key] = own
            else:
                pieces.pop(key, None)

        rhythm = None
        if (others and piece_key == "ride" and changes.get("on")
                and player_pieces.piece_on(settings, "ride", in_the_groove(settings, "ride"))
                and not player_pieces.piece_on(before, "ride", in_the_groove(before, "ride"))
                and not hand(settings, "ride")):
            rhythm = self._give_the_ride_a_rhythm(settings)     # turned on with nothing of its own to play
        if (piece_key == "hat" and changes.get("on")
                and player_pieces.piece_on(settings, "hat", in_the_groove(settings, "hat"))
                and not player_pieces.piece_on(before, "hat", in_the_groove(before, "hat"))
                and not hand(settings, "hat")):
            # Russell, 25 Oct 2026: "In every drummer, if the hihat turns on, it must keep time regardless": a Hi-hat
            # turned on with nothing of its own to play (jazz's grooves have no hi-hat) plays eighth notes, and so
            # takes the ride's turn (until then it read on, played nothing, and the ride stayed on)
            rhythm = self._give_the_hat_a_rhythm(settings)
        now, then = hand(settings, piece_key), hand(before, piece_key)
        if now and not then:
            change(piece_key, off_for="")                   # on by hand: not the other's to give back
            for other in others:
                if hand(settings, other):
                    change(other, on=False, off_for=piece_key)
            if others and self._toms_keep_time(settings):
                change("toms", on=False, off_for=piece_key)     # (0.9.13: the Toms give the hand back)
        elif then and not now:
            change(piece_key, off_for="")                   # off by hand: it stays off
            for other in taken:
                if pieces.get(other, {}).get("off_for") == piece_key:
                    change(other, on=True, off_for="")      # it took the other's turn: the other comes back
                    if other == "ride":
                        rhythm = self._give_the_ride_a_rhythm(settings)
                    elif not hand(settings, "hat"):
                        rhythm = self._give_the_hat_a_rhythm(settings)   # (it keeps time when it comes back)
            if pieces.get("toms", {}).get("off_for") == piece_key:
                change("toms", on=True, off_for="")         # (0.9.13: it took the Toms' turn: the Toms come back)
                keeper = next((key for key in taken + (piece_key,) if hand(settings, key)), None)
                if keeper and self._toms_keep_time(settings):
                    change("toms", on=False, off_for=keeper)    # (a cymbal came back with them: it keeps time)
        if piece_key in player_pieces.CRASH_GIVES_WAY_TO:
            # where the crash keeps time (no hi-hat and no ride in the groove: metal 3 and 4), the Hi-hat turned on
            # takes its turn, and turned off again gives it back (player_pieces.CRASH_GIVES_WAY_TO)
            crash_rides = (in_the_groove(settings, "crash") and not in_the_groove(settings, "hat")
                           and not in_the_groove(settings, "ride"))
            # (0.9.13: a crash keeping time by a Pattern of your own gives way the same, on a drummer a real drummer
            # plays; until then the Hi-hat turned on read on and was not heard under the wash, _riding_the_crash)
            wash = bool(others) and self._crash_wash(settings)
            if now and not then and (wash or crash_rides and player_pieces.piece_on(settings, "crash", True)):
                change("crash", on=False, off_for=piece_key)
                for other in taken:         # (0.9.12: one that was off for the crash is off for this one now)
                    if pieces.get(other, {}).get("off_for") == "crash":
                        change(other, off_for=piece_key)
        # the crash gave way to a cymbal that stopped (turned off, or giving way to the other one: Hi-hat on, then
        # the Ride): it stays off for the one keeping time now, and comes back once neither keeps time (0.9.11, the
        # Ride taking the crash's turn as the Hi-hat does)
        crash_for = pieces.get("crash", {}).get("off_for")
        if crash_for in player_pieces.CRASH_GIVES_WAY_TO and not hand(settings, crash_for):
            keeper = next((key for key in player_pieces.CRASH_GIVES_WAY_TO if hand(settings, key)), None)
            if keeper is None and self._toms_keep_time(settings):
                keeper = "toms"                             # (0.9.13: the Toms came back and keep time)
            if keeper:
                change("crash", off_for=keeper)
            else:
                change("crash", on=True, off_for="")
        return rhythm

    # -- the Toms take the hand that keeps time (0.9.13) --------------------
    @staticmethod
    def _toms_keep_time(settings):
        """Whether the Toms keep time (player_pieces.TOMS_TAKE_TURNS_WITH): they are on and play a pattern (the
        groove's own, the one given when they were turned on, or one you chose). Tom hits set by hand in the Step
        pattern view do not: a tom struck here and there leaves the other hand on its cymbal."""
        if player_pieces.piece_settings(settings, "toms")["steps"]:
            return False
        return MusicMixin._plays_something(settings, "toms")

    @staticmethod
    def _crash_keeps(settings):
        """Whether the Crash cymbals keep time: they are on, and either the groove keeps time on them (a crash or a
        china in it with no hi-hat and no ride: metal's thrash and breakdown) or a Pattern of your own does
        (_crash_wash)."""
        if not player_pieces.piece_on(settings, "crash", in_the_groove(settings, "crash")):
            return False
        rides = (in_the_groove(settings, "crash") and not in_the_groove(settings, "hat")
                 and not in_the_groove(settings, "ride"))
        return rides or MusicMixin._crash_wash(settings)

    def _toms_turned(self, before, settings, changes):
        """0.9.13 (Russell, 10 Nov 2026: "when you turn the toms on, the hi-hat should turn off"; the ride, and the
        crash or china where it keeps time, the same): after a change to the Toms (already in settings). When they
        start playing because they were turned on or given a Pattern, on a drummer a real drummer plays, the cymbal
        that keeps time is turned off, marked off for the toms; when they stop, what they had turned off plays again
        (whatever the style is now, so something keeps time). Steps set by hand take no turn (_toms_keep_time), and
        nothing happens unless the Toms start or stop, so an older region with the Toms and the hi-hat both on keeps
        them both until then."""
        plays, played = self._plays_something(settings, "toms"), self._plays_something(before, "toms")
        if plays and not played:
            own = settings["pieces"].get("toms", {})
            if "off_for" in own:                # playing by hand (steps set while they waited): no longer waiting
                settings["pieces"]["toms"] = {k: v for k, v in own.items() if k != "off_for"}
            if (settings["style"] in player_pieces.LIVE_DRUMMER_STYLES and self._toms_keep_time(settings)
                    and ("on" in changes or "pattern" in changes)):
                for key in player_pieces.TAKES_TURNS:
                    if self._hand(settings, key):
                        self._off_for(settings, key, "toms")
                if self._crash_keeps(settings):
                    self._off_for(settings, "crash", "toms")
        elif played and not plays:
            self._back_from(settings, "toms")

    def _back_from(self, settings, keeper):
        """The pieces that were off for `keeper` (their "off_for") play again now that it has stopped. Returns
        their keys. Where more than one of them would keep time, one does (_one_keeps_time)."""
        pieces = settings["pieces"]
        came = []
        for key in ("hat", "ride", "crash", "toms"):
            own = dict(pieces.get(key, {}))
            if own.get("off_for") != keeper:
                continue
            own.pop("off_for")
            own.pop("on", None)
            self._store_on(settings, key, own, True)
            if own:
                pieces[key] = own
            else:
                pieces.pop(key, None)
            came.append(key)
        if came:
            self._one_keeps_time(settings)
        return came

    def _one_keeps_time(self, settings):
        """One hand keeps time on one thing, on a drummer a real drummer plays: where more than one of the crash (where
        it keeps time, _crash_keeps), the hi-hat, the ride and the toms would, the first of them in that order does
        (of the hi-hat and the ride, the groove's own first), and the others are turned off for it."""
        if settings["style"] not in player_pieces.LIVE_DRUMMER_STYLES:
            return
        hands = [key for key in ("hat", "ride") if self._hand(settings, key)]
        if self._crash_keeps(settings):
            keeper = "crash"
        elif hands:
            keeper = next((key for key in hands if in_the_groove(settings, key)), hands[0])
        else:
            return
        for key in hands:
            if key != keeper:
                self._off_for(settings, key, keeper)
        if self._toms_keep_time(settings):
            self._off_for(settings, "toms", keeper)

    def _crash_wash_turned(self, before, settings):
        """0.9.13: the Crash cymbals given, or losing, a Pattern of their own that keeps time (a hit on every beat,
        _crash_wash; "a crash on every beat", "a wash in eighth notes"), on a drummer a real drummer plays. The hand
        that kept time is on the crash now, so the hi-hat or the ride (or the Toms) is turned off for it, and plays
        again when the crash stops keeping time. Until then the Hi-hat still read on while the drummer, riding the
        crash, played none of it (players._riding_the_crash)."""
        was, now = self._crash_wash(before), self._crash_wash(settings)
        if now and not was and settings["style"] in player_pieces.LIVE_DRUMMER_STYLES:
            for key in player_pieces.TAKES_TURNS:
                if self._hand(settings, key):
                    self._off_for(settings, key, "crash")
            if self._toms_keep_time(settings):
                self._off_for(settings, "toms", "crash")
        elif was and not now:
            self._back_from(settings, "crash")

    @staticmethod
    def _hand(settings, piece_key):
        """Whether a hand plays this piece (the ride and the hi-hat taking turns): it is on (player_pieces.piece_on)
        and what it plays (its groove, pattern or steps) has its sounds in it: a piece turned on with nothing to play
        (hand-made steps all silent, say) takes no hand. The Hi-hat pedal is the foot, never a hand."""
        if piece_key not in player_pieces.TAKES_TURNS:
            return False
        return MusicMixin._plays_something(settings, piece_key)

    @staticmethod
    def _plays_something(settings, piece_key):
        """Whether a drum piece is on and what it plays (its groove, pattern or steps) has its sounds in it."""
        if not player_pieces.piece_on(settings, piece_key, in_the_groove(settings, piece_key)):
            return False
        sounds = player_pieces.PIECE_BY_KEY[piece_key].voices
        full = player_pieces.piece_settings(settings, piece_key)
        if full["steps"]:
            return any(hit[2] in sounds for bar in full["steps"]["bars"] for hit in bar)
        rows = player_pieces.drum_pattern_rows(settings["style"], settings["variation"], piece_key, full["pattern"],
                                               players._DRUM_STYLES)
        if rows is None:
            rows = player_pieces.piece_rows(
                player_pieces.style_table(settings["style"], settings["variation"], players._DRUM_STYLES),
                player_pieces.PIECE_BY_KEY[piece_key])
        return any(sound in rows for sound in sounds)

    @staticmethod
    def _give_the_ride_a_rhythm(settings):
        """A ride turned on with nothing of its own to play (not in the groove, no other pattern, no steps; Russell's
        tester, 23 Oct 2026: "Ride on, hi-hats off" and then nothing kept time) takes over the hand's hi-hat rhythm,
        as a drummer moves the riding hand: the Closed hi-hat's hand-made steps when it has some, else its pattern
        ("The hi-hat's rhythm" in the ride's Pattern list), eighth notes when the hi-hat has no hand rhythm either.
        Returns what it was given, or None."""
        ride = player_pieces.piece_settings(settings, "ride")
        if ride["steps"] or ride["pattern"] not in ("style", "none") or (ride["pattern"] == "style"
                                                                         and in_the_groove(settings, "ride")):
            return None
        hat = player_pieces.piece_settings(settings, "hat")
        if hat.get("old_off"):
            # a region from before 0.9.8 with one of its two hi-hat pieces off: the ride takes the rhythm that was
            # heard, not the part that was off (what players.to_todays_rules keeps of the pattern once the region
            # is changed by hand; until the review of 24 Oct 2026 the ride took both parts)
            resolved = players.to_todays_rules(copy.deepcopy(settings))
            hat = player_pieces.piece_settings(resolved, "hat")
            if not player_pieces.piece_on(resolved, "hat", in_the_groove(resolved, "hat")):
                hat["pattern"] = "style"            # (nothing of it was heard: the hi-hat's own rhythm)
        own = dict(settings["pieces"].get("ride", {}))
        steps = hat["steps"] and {"bars": [[[step, velocity, players.RIDE] for step, velocity, sound in bar
                                            if sound == players.HAT] for bar in hat["steps"]["bars"]]}
        if steps and any(steps["bars"]):
            own["steps"] = steps
            given = "the hi-hat's steps"
        else:
            own["auto"] = True                      # (given: the new groove's ride takes over after a change)
            pattern = hat["pattern"] if hat["pattern"] not in ("none",) else "style"
            own["pattern"] = player_pieces.HAT_RHYTHM + pattern
            if player_pieces.hand_hat_row(settings["style"], settings["variation"], pattern,
                                          players._DRUM_STYLES) is not None:
                given = "the hi-hat's rhythm"
            else:
                own["pattern"] = "g:eighths"
                given = "eighth notes"
        MusicMixin._store_on(settings, "ride", own, True)   # (on by itself now, so "on" is not kept)
        settings["pieces"]["ride"] = own
        return given

    @staticmethod
    def _give_the_hat_a_rhythm(settings):
        """A Hi-hat turned on with nothing of its own to play (not in the groove, no other pattern, no steps): eighth
        notes, the first of its patterns, as a ride is given a rhythm (_give_the_ride_a_rhythm). Returns what it was
        given, or None."""
        hat = player_pieces.piece_settings(settings, "hat")
        if hat["steps"] or hat["pattern"] not in ("style", "none"):
            return None
        own = dict(settings["pieces"].get("hat", {}))
        own["pattern"] = "g:eighths"
        own["auto"] = True
        MusicMixin._store_on(settings, "hat", own, True)
        settings["pieces"]["hat"] = own
        return "eighth notes"

    def _turns_after_a_change(self, before, settings):
        """After a change of style or variation, the Hi-hat, the Ride and the Crash cymbals go back to what the new
        groove plays (0.9.12; Russell, 10 Nov 2026: "when you switch to the variations, the cymbals should switch, or
        whatever needs to switch should switch". Until then a hi-hat turned on in metal's thrash stayed on in the
        breakdown and kept its china off, and a ride turned off by hand stayed off in the ride's own variation).
        Each one's on or off set by hand, a turn it gave to another ("off_for") and a pattern it was given for having
        nothing to play (player_pieces "auto") go, so a cymbal turned off by hand plays again where the new groove
        has it ("Bring it back on"); a Pattern you chose stays. Another piece's given pattern goes where the new
        groove has that piece, as before.
        On a drummer a real drummer plays, one cymbal keeps time: the one the new groove keeps time on (its hi-hat,
        its ride, or its crash or china where it has neither). A hi-hat or ride that would play there only by a
        Pattern of your own is turned off for it and keeps the pattern ("The variation's cymbal"), so it plays again
        after a change to a groove of its own; so is a crash whose own Pattern keeps time (a hit on every beat) where
        the hi-hat or the ride keeps it. Where the groove keeps time on no cymbal (pop's toms), one that plays a
        Pattern of your own does: the one that kept time before, the Hi-hat when neither did.
        Changes settings; returns what to say ("Hi-hat off, crash on") or None."""
        if settings["player"] != "anvil":
            return None
        cymbals = player_pieces.CYMBALS
        states = self._turn_states(before)
        pieces = settings["pieces"]
        crash_was = pieces.get("crash", {})
        crash_set = "on" in crash_was or bool(crash_was.get("off_for"))      # (by hand, or by a turn)
        for key, own in list(pieces.items()):
            given = own.get("auto") and (key in cymbals or in_the_groove(settings, key))
            kept = {k: v for k, v in own.items() if not (given and k in ("auto", "pattern"))
                    and not (key in cymbals and k in ("on", "off_for"))}
            if kept:
                pieces[key] = kept
            else:
                pieces.pop(key)
        if settings["style"] in player_pieces.LIVE_DRUMMER_STYLES:
            keeper = next((key for key in cymbals if in_the_groove(settings, key)), None)
            playing = [key for key in ("hat", "ride") if self._hand(settings, key)]
            if keeper is None:
                first = "ride" if self._hand(before, "ride") and not self._hand(before, "hat") else "hat"
                keeper = first if first in playing else (playing[0] if playing else None)
            for key in playing:
                if keeper is not None and key != keeper:
                    self._off_for(settings, key, keeper)
            if keeper in player_pieces.TAKES_TURNS and self._crash_wash(settings):
                self._off_for(settings, "crash", keeper)
            # 0.9.13, the Toms (player_pieces.TOMS_TAKE_TURNS_WITH). Toms that had given the hand to a cymbal wait for
            # the one keeping time now, and play again where none does; Toms that keep time (turned on, a Pattern of
            # your own, or the new groove's own: pop's "Toms instead of hi-hats") keep the hand through the change,
            # so the new groove's cymbal waits for them.
            toms = dict(pieces.get("toms", {}))
            if toms.get("off_for"):
                waits = keeper is not None and (self._crash_keeps(settings) if keeper == "crash"
                                                else self._hand(settings, keeper))
                if waits:
                    toms["off_for"] = keeper
                    pieces["toms"] = toms
                else:
                    self._toms_back(settings)
            if self._toms_keep_time(settings):
                for key in player_pieces.TAKES_TURNS:
                    if self._hand(settings, key):
                        self._off_for(settings, key, "toms")
                if self._crash_keeps(settings):
                    self._off_for(settings, "crash", "toms")
        elif pieces.get("toms", {}).get("off_for"):
            self._toms_back(settings)           # (a drum machine: nothing takes turns there)
        now = self._turn_states(settings)
        names = player_pieces.TURN_NAMES
        # (the crash is said only where its on or off was set, by hand or by a turn, before or now: by itself it is
        # on wherever the groove has a crash or a china in it, which is not news)
        said = [key for key in cymbals if key != "crash" or crash_set or pieces.get("crash", {}).get("off_for")]
        if before["pieces"].get("toms", {}).get("off_for") or pieces.get("toms", {}).get("off_for"):
            said.append("toms")                 # (said like the crash: only where a turn set them on or off)
        words = ", ".join(["{} off".format(names[key]) for key in said if (states[key], now[key]) == ("on", "off")]
                          + ["{} on".format(names[key]) for key in said if (states[key], now[key]) == ("off", "on")])
        return words[0].upper() + words[1:] if words else None

    @staticmethod
    def _toms_back(settings):
        """The Toms no longer wait for a cymbal (their "off_for" and the off that came with it go)."""
        own = {k: v for k, v in settings["pieces"].get("toms", {}).items() if k not in ("off_for", "on")}
        if own:
            settings["pieces"]["toms"] = own
        else:
            settings["pieces"].pop("toms", None)

    @staticmethod
    def _off_for(settings, piece_key, keeper):
        """Turn a cymbal off for the one that keeps time (its "off_for"), keeping its pattern."""
        own = dict(settings["pieces"].get(piece_key, {}))
        MusicMixin._store_on(settings, piece_key, own, False)
        own["off_for"] = keeper
        settings["pieces"][piece_key] = own

    @staticmethod
    def _crash_wash(settings):
        """Whether the Crash cymbals keep time by a Pattern of your own: on, and one of its cymbals has a hit on every
        beat (a crash on every beat, a wash in eighth notes, another variation's crash or china on the beats)."""
        full = player_pieces.piece_settings(settings, "crash")
        if full["pattern"] in ("style", "none") or full["steps"] or not player_pieces.piece_on(
                settings, "crash", in_the_groove(settings, "crash")):
            return False
        rows = player_pieces.drum_pattern_rows(settings["style"], settings["variation"], "crash", full["pattern"],
                                               players._DRUM_STYLES) or {}
        return any(all(entry[0][place] >= 1.0 for place in range(0, 16, 4)) for entry in rows.values())

    def _crash_turned(self, before, settings):
        """0.9.12: the Crash cymbals turned on or off by hand where the groove keeps time on them (metal's thrash and
        breakdown: a crash or china in the groove, with no hi-hat and no ride). Turned off, a hi-hat or ride that was
        off for them plays again (the Hi-hat first; the Ride then stays off, for the hi-hat), so something keeps
        time. Turned on, the hi-hat or ride keeping time there gives way: one given its pattern for being turned on
        (player_pieces "auto") goes back to what the groove gives it, and one with a Pattern of your own is turned
        off for the crash and keeps the pattern."""
        if (settings["style"] not in player_pieces.LIVE_DRUMMER_STYLES or not in_the_groove(settings, "crash")
                or in_the_groove(settings, "hat") or in_the_groove(settings, "ride")):
            return
        was = player_pieces.piece_on(before, "crash", True)
        now = player_pieces.piece_on(settings, "crash", True)
        pieces = settings["pieces"]

        def keep(key, own, gone):
            own = {k: v for k, v in own.items() if k not in gone}
            if own:
                pieces[key] = own
            else:
                pieces.pop(key, None)

        if was and not now:
            for key in ("hat", "ride", "toms"):         # (the Toms too, 0.9.13)
                own = pieces.get(key, {})
                if own.get("off_for") == "crash":
                    keep(key, own, ("off_for", "on"))
            if self._hand(settings, "hat") and self._hand(settings, "ride"):
                self._off_for(settings, "ride", "hat")
            keeper = next((key for key in ("hat", "ride") if self._hand(settings, key)), None)
            if keeper and self._toms_keep_time(settings):
                self._off_for(settings, "toms", keeper)     # (a cymbal came back with the Toms: it keeps time)
        elif now and not was:
            for key in ("hat", "ride"):
                if self._hand(settings, key) and pieces.get(key, {}).get("auto"):
                    keep(key, pieces[key], ("auto", "pattern", "on", "off_for"))
                if self._hand(settings, key):
                    self._off_for(settings, key, "crash")
            if self._toms_keep_time(settings):
                self._off_for(settings, "toms", "crash")    # (0.9.13: the Toms give the hand back)

    def pieces_turned_off(self, track_id, index, piece_key, on=True, **changes):
        """What turning this piece on (on True), or another change (pattern=..., steps=...), would stop the hand
        playing in this region (the ride and the hi-hats taking turns): [piece key]. Nothing is changed."""
        if not changes:
            changes = {"on": on}
        settings = self.player_settings(track_id, index)
        after = self._apply_piece_change(settings, piece_key, changes, self.kit_notes(track_id))
        others = player_pieces.takes_turns(settings["style"], piece_key) or (
            player_pieces.CRASH_GIVES_WAY_TO if piece_key in ("crash", "toms") else ())
        found = [key for key in others if self._hand(settings, key) and not self._hand(after, key)]
        if piece_key in player_pieces.CRASH_GIVES_WAY_TO or piece_key == "toms":
            was, now = (player_pieces.piece_on(s, "crash", in_the_groove(s, "crash")) for s in (settings, after))
            if was and not now:
                found.append("crash")           # (where the crash keeps time; the review of 25 Oct 2026)
        if piece_key != "toms" and self._plays_something(settings, "toms") and not self._plays_something(
                after, "toms"):
            found.append("toms")                # (0.9.13: the Toms give the hand back)
        return found

    @staticmethod
    def _store_on(settings, piece_key, stored, on):
        """Put a piece's on or off into its stored settings, kept only when it differs from what the piece does by
        itself (so a piece turned back on follows its groove again when the variation changes)."""
        stored["on"] = bool(on)
        by_itself = dict(settings, pieces=dict(settings["pieces"], **{piece_key: {k: v for k, v in stored.items()
                                                                                   if k != "on"}}))
        if stored["on"] == player_pieces.piece_on(by_itself, piece_key, in_the_groove(settings, piece_key)):
            stored.pop("on")

    def _apply_piece_change(self, settings, piece_key, changes, kit_notes=None):
        """The region's settings with this change to one piece made, the ride and the hi-hats taking turns included
        (a copy; settings are left as they were). Sets self._last_rhythm to what a ride with nothing to play was
        given (_take_turns)."""
        settings = copy.deepcopy(settings)
        before = copy.deepcopy(settings)
        piece = player_pieces.PIECE_BY_KEY.get(piece_key)
        if piece is None or piece not in player_pieces.pieces_for(settings["player"]):
            raise ValueError("{} has no such piece".format(players.PLAYERS[settings["player"]].name))
        stored = dict(settings["pieces"].get(piece_key, {}))
        defaults = player_pieces.defaults_for(piece)
        # Hand-made steps for a piece turned off by hand turn it on (Russell, 23 Oct 2026): until then it stayed
        # silent and read "Kick: off, hand-made". Made when the steps are set, so a project that already has a piece
        # off with steps plays as it did until it is changed.
        steps_turn_on = (_steps_have_hits(changes.get("steps")) and "on" not in changes and piece.kind != "part"
                         and stored.get("on") is False)
        for key, value in changes.items():
            value = player_pieces.clean_value(piece, key, value, settings["player"])
            if value == defaults.get(key):
                stored.pop(key, None)
            else:
                stored[key] = value
        if "pattern" in changes:
            stored.pop("auto", None)                    # chosen by hand: yours (player_pieces "auto")
        if "on" in changes:
            # on or off by hand: no longer another piece's to give back (the review of 25 Oct 2026: a crash turned
            # off by hand came back on with the hi-hat)
            stored.pop("off_for", None)
            if changes["on"] and piece.kind != "part" and stored.get("steps") and not any(
                    hit[2] in piece.voices for bar in stored["steps"]["bars"] for hit in bar):
                # hand-made steps with nothing in them, turned on: the silence goes, so it plays (the review of
                # 25 Oct 2026: it read on and played nothing)
                stored.pop("steps")
            self._store_on(settings, piece_key, stored,
                           player_pieces.clean_value(piece, "on", changes["on"], settings["player"]))
        elif steps_turn_on:
            self._store_on(settings, piece_key, stored, True)
        if stored:
            settings["pieces"][piece_key] = stored
        else:
            settings["pieces"].pop(piece_key, None)
        if ("pattern" in changes and "on" not in changes and settings["player"] == "anvil" and piece.kind not in
                ("part", "crash", "pedal")
                and player_pieces.piece_on(settings, piece_key, in_the_groove(settings, piece_key))
                and not self._plays_something(settings, piece_key)):
            # a Pattern with nothing in it for this piece (the variation's own where it has none): off, since a
            # piece that is on always plays (Russell, 25 Oct 2026)
            own = dict(settings["pieces"].get(piece_key, {}))
            self._store_on(settings, piece_key, own, False)
            settings["pieces"][piece_key] = own
        if (changes.get("on") and settings["player"] == "anvil" and piece_key != "hat"
                and not (piece_key == "ride" and player_pieces.takes_turns(settings["style"], "ride"))
                and piece.kind not in ("part", "crash", "pedal")
                and player_pieces.piece_on(settings, piece_key, in_the_groove(settings, piece_key))
                and not player_pieces.piece_on(before, piece_key, in_the_groove(before, piece_key))
                and not self._plays_something(settings, piece_key)):
            # Russell, 25 Oct 2026: "The only time something is not in the groove is if it's off": a piece turned on
            # with nothing of its own to play (its variation's groove has none of it) plays the first of its
            # patterns. (The hi-hat, and the ride where it takes turns, are given theirs by _take_turns; the pedal
            # plays the foot on two
            # and four by itself; the crash plays where sections start and after fills.)
            self._give_a_pattern(settings, piece_key, kit_notes)
        self._last_rhythm = self._take_turns(before, settings, piece_key, changes)
        return settings

    @staticmethod
    def _give_a_pattern(settings, piece_key, kit_notes=None):
        """A piece turned on with nothing to play: the first of its common patterns (player_pieces.GENERIC) whose
        sounds the kit has (the review of 25 Oct 2026: the shaker on a kit without one was silent)."""
        found = [key for key, _words, rows in player_pieces.GENERIC.get(piece_key, ())
                 if kit_notes is None or all(voice in kit_notes for voice in rows)]
        if not found:
            return                                      # (the kit has none of this piece: "not in this kit")
        own = dict(settings["pieces"].get(piece_key, {}))
        own["pattern"] = "g:" + found[0]
        own["auto"] = True
        MusicMixin._store_on(settings, piece_key, own, True)
        settings["pieces"][piece_key] = own

    @for_each_selected_region
    def update_piece(self, track_id, index, piece_key, speak=True, **changes):
        """Change one piece's settings (one undo step; moving one slider several times in a row is one step).
        Returns the piece's line, which is also said. On an acoustic drummer the ride and the hi-hats take turns
        in the same undo step (_take_turns; every project), and self.turn_words is what the windows say for it
        ("Ride on, hi-hat foot only"), or None when no other piece changed."""
        track, region = self._player_region(track_id, index)
        settings = players.clean_settings(region.player)
        states = self._turn_states(settings)
        after = self._apply_piece_change(settings, piece_key, changes, self.kit_notes(track_id))
        piece = player_pieces.PIECE_BY_KEY[piece_key]
        merge = len(changes) == 1 and next(iter(changes)) in PIECE_COALESCE
        # (in words: "Undo part root only", never the setting's own name, "root_only"; the sixth review, 26 Oct 2026)
        label = "{} {}".format(piece.name if piece.kind != "part" else "part",
                               next(iter(changes)).replace("_", " ") if len(changes) == 1 else "settings")
        if after["pieces"] != settings["pieces"]:                # nothing changed: no undo step
            # The change is made inside edit(), which then hands the new notes to the sound engine. (From 10 Oct
            # 2026, 3:50 PM until the final review that evening it was made just after, so a piece's change, the
            # kick turned off say, was not heard until some other change came along.)
            with self.edit(label, merge=merge, merge_key=(track_id, region.start, piece_key)):
                players.to_todays_rules(after)                  # changed by hand: it plays by today's rules
                self.song.track_by_id(track_id).note_regions[index].player = after
        text = self.describe_piece(track_id, index, piece_key)
        self.turn_words = None
        if piece.kind != "part":
            now = self._turn_states(after)
            self.turn_words = player_pieces.turns_words(piece_key, states, now, self._last_rhythm)
            others = player_pieces.others_words(piece_key, states, now)
            if others:                                          # "Ride: on, ... . Hi-hat foot only"
                text += ". " + others[0].upper() + others[1:]
        if speak:
            self.announce(text)
        return text

    def toggle_piece(self, track_id, index, piece_key):
        """Space in the Kit pieces list: a piece on or off, as it stands now (piece_settings). On a drummer a real
        drummer plays, the ride and the hi-hat take turns in the same undo step (_take_turns): the one turned on
        turns the other off, marked off for it ("off_for"), and turning that one off brings the other back;
        self.turn_words says so ("Ride on, hi-hat off")."""
        on = self.piece_settings(track_id, index, piece_key)["on"]
        return self.update_piece(track_id, index, piece_key, on=not on)

    def piece_steps(self, track_id, index, piece_key, bars=None):
        """A piece's steps for the Step pattern view: {"bars": [[[step, velocity, sound], ...], ...]}. Hand-made
        steps when there are some; otherwise exactly what the piece plays in the region's first bars now, without
        fills, swing or passing notes (players.perform with for_steps; the same random choices as what is heard), so
        changing one step changes only that step: a drum step lists every sound on it, and a part's steps start as
        "as the style plays it". A piece that is off shows what it plays when it is on. bars: how many bars (1 to 4)
        when starting afresh."""
        track, region = self._player_region(track_id, index)
        settings = players.clean_settings(region.player)
        own = player_pieces.piece_settings(settings, piece_key)["steps"]
        if own and bars is None:
            return own
        bars = max(1, min(player_pieces.MAX_STEP_BARS, int(bars or 1)))
        viewed = copy.deepcopy(settings)
        mine = viewed["pieces"].setdefault(piece_key, {})
        mine.pop("steps", None)
        if not mine.get("on"):
            # a piece turned off shows what it plays when it is on (the style's own); one turned on by hand keeps its
            # "on", which a piece the style leaves off needs to play at all: the Hi-hat pedal turned on in rock, metal,
            # house or trap plays the foot on two and four, and its view was empty (the fifth review, 25 Oct 2026)
            mine.pop("on", None)
        tl = self.song.timeline
        result = players.perform(viewed, region.start, region.end, tl, self.song.chords,
                                 self._follow_hits(track, region, settings), self._section_starts(region),
                                 for_steps=True)
        piece = player_pieces.PIECE_BY_KEY[piece_key]
        out = []
        for bar in players.whole_bars(tl, region.start, region.end)[:bars]:   # bar 1: the first whole one
            found = {}
            for note in result.notes:
                if not bar.start <= note.tick < bar.end:
                    continue
                step = int(round((note.tick - bar.start) / float(players.STEP)))
                if not 0 <= step < bar.steps:
                    continue
                if piece.kind == "part":
                    key, sound = step, "style"
                elif note.pitch in piece.voices and note.velocity > 1 and (note.tick - bar.start) % players.STEP == 0:
                    key, sound = (step, note.pitch), note.pitch         # (a roll's notes between the steps stay a roll)
                else:
                    continue
                if key not in found or note.velocity > found[key][1]:
                    found[key] = [step, note.velocity, sound]
            out.append([found[k] for k in sorted(found)])
        while len(out) < bars:
            out.append([])
        return {"bars": out}

    def set_piece_steps(self, track_id, index, piece_key, steps, speak=True):
        """Hand-made steps for one piece (one undo step); they stay through Reforge. Every step off is a hand-made
        silence: the piece then plays nothing but its fills."""
        return self.update_piece(track_id, index, piece_key, speak=speak, steps=steps)

    def clear_piece_steps(self, track_id, index, piece_key):
        """Back to the pattern: the hand-made steps go (Control+Z brings them back)."""
        return self.update_piece(track_id, index, piece_key, steps=None)

    def play_note_region(self, track_id, index):
        """Play one region through once from its start (after a Reforge, so it can be judged at once)."""
        if self.engine.recording:
            return
        start, end = self.region_span(track_id, index)
        if self.engine.playing:
            self.stop(speak=False)
        self._playhead = start
        self._play_start = start
        self._region_play_start = start      # played through: the playhead comes back here (session.poll)
        self.new_write_pass()
        self.engine.locate(start)
        self.engine.set_region(None, end, None)
        self._limiter_start()
        self.engine.play(start)
        self.notify("transport")

    def turn_into_notes(self, track_id, index):
        """Make a rhythm player region's performance into ordinary notes you can edit.

        A looping region becomes one longer region, from its start to where its playing stops, that plays once and
        holds every repeat as it is heard (0.9.11; Russell, 25 Oct 2026): what arrangement.sounding_notes plays for
        it, each repeat leading on as it does there, cut where its playing stops. Until then the loop was kept over
        one performance, so every repeat led into the chord that follows the region's first play."""
        track, region = self._player_region(track_id, index)
        stop = None
        if region.loops == 1:
            notes = list(self.performance(track, region).notes)
        else:
            song_end = self.song.song_end_tick()
            _count, stop = arrangement.note_region_repeats(track, index, song_end)
            # (a note of the last repeat ringing past the song's end ends there, as it is heard: it would make the song
            # longer; regions.loop_pieces)
            notes = [n if n.end <= song_end else Note(n.tick, song_end - n.tick, n.pitch, n.velocity)
                     for n in self._heard_in_loop(track, region, stop)]
        with self.edit("turn into notes"):
            target = self.song.track_by_id(track_id)
            spot = target.note_regions[index]
            target.notes.extend(copy.deepcopy(notes))
            target.sort_notes()
            spot.player = None
            if stop is not None:
                spot.end, spot.loops = stop, 1
        if stop is None:
            self.announce("Turned into {}. The region is now ordinary notes; Enter lists them.".format(
                self._count_words(len(notes), "note")))
        else:
            tl = self.song.timeline
            bars = tl.tick_to_bar(stop - 1) - tl.tick_to_bar(region.start) + 1
            self.announce("Turned into {} over {}. The region is now ordinary notes; Enter lists them.".format(
                self._count_words(len(notes), "note"), self._count_words(bars, "bar")))
        return len(notes)

    def _heard_in_loop(self, track, region, stop):
        """What a looping region plays, every repeat up to `stop` (where its playing stops), as it is heard, apart from
        its own notes in its first play (they are on the track already). It is the track's sounding_notes there, so it
        is always what plays; a muted region gives what it would play unmuted."""
        own = {id(n) for n in track.notes if region.start <= n.tick < region.end}
        heard_on = track
        if region.mute:
            heard_on = copy.copy(track)
            unmuted = copy.copy(region)
            unmuted.mute = False
            heard_on.note_regions = [unmuted if r is region else r for r in track.note_regions]
        return [n for n in self.sounding_notes(heard_on) if region.start <= n.tick < stop and id(n) not in own]

    def player_summary(self, track_id, index):
        """'Anvil, dubstep, 8 bars, 31 notes. Fills in bars 4 and 8.' and what Follow did."""
        track, region = self._player_region(track_id, index)
        settings = players.clean_settings(region.player)
        result = self.performance(track, region)
        tl = self.song.timeline
        bars = tl.tick_to_bar(region.end - 1) - tl.tick_to_bar(region.start) + 1
        return players.summary(settings, result, bars, self._follow_words(track, region, settings, result))

    def _follow_words(self, track, region, settings, result):
        player = players.PLAYERS[settings["player"]]
        if settings["follow"] == "none":
            return ""
        own = player_pieces.piece_settings(settings, "kick" if player.key == "anvil" else "part")
        if player.key == "anvil" and not player_pieces.piece_on(settings, "kick", in_the_groove(settings, "kick")):
            return "The kick is off, so Follow has nothing to move."
        if player.key != "anvil" and own["steps"] and settings["follow"] == "track":
            return "The part is hand-made, so Follow does not move its steps."
        if settings["follow"] == "chords":
            if player.key == "anvil":
                return "Kicks land on the chord changes."
            if not own["chords"]:
                return "It plays the key's own chord: the part does not follow the chord track."
            return "Plays the chord track." if self.song.chords else ("The chord track is empty, so it plays the "
                                                                       "key's own chord.")
        followed = self.song.track_by_id(settings.get("follow_track"))
        if followed is None:
            return "The followed track is gone, so it follows the chord track."
        name = self._track_label(followed)
        if result.hits == 0:
            return "{} follows {}, but it has no hits here, so it plays its own style.".format(player.name, name)
        what = "Kicks land on" if player.key == "anvil" else "It plays along with"
        if followed.is_audio:
            text = "{} follows {}. {} hit{} found. {} {} of them.".format(
                player.name, name, result.hits, "" if result.hits == 1 else "s", what, result.matched)
            tl = self.song.timeline
            bars = tl.tick_to_bar(region.end - 1) - tl.tick_to_bar(region.start) + 1
            if result.hits < bars:
                text += " Few clear hits found; try raising the sensitivity, or follow the chord track."
            return text
        # ("the hits it follows": from 0.9.12 every hit of a bar with few of them, and the stronger half of a busy
        # bar's, players._followed; until 0.9.13 this still said "of its N accents")
        return "{} follows {}. {} {} of the {} hits it follows.".format(player.name, name, what, result.matched,
                                                                       result.accents)

    def _track_label(self, track):
        number = self.song.index_of(track.id) + 1
        if track.is_audio:
            return "Track {}, recorded audio".format(number)
        return "Track {}, {}".format(number, track.instrument.name)

    def follow_candidates(self, track_id, index):
        """Tracks a rhythm player region can follow: [(track id, label)] of tracks with notes or a recording
        in the region's span (never the player's own track)."""
        track, region = self._player_region(track_id, index)
        found = []
        tl = self.song.timeline
        song_end = self.song.song_end_tick()

        def plays_here(other, number, part):
            """Whether a region or recording of another track plays inside this region, its loop's repeats too
            (0.9.12: a track was offered only where its region itself lay, so a region under a looping riff's or a
            looping recording's repeats could not choose it)."""
            if other.is_audio:
                stop = part.end_tick(tl) if part.loops == 1 else arrangement.audio_region_repeats(
                    other, number, tl, song_end)[1]
                return part.tick < region.end and stop > region.start
            if part.loops == 1:
                return bool(part.player) and part.start < region.end and part.end > region.start
            stop = arrangement.note_region_repeats(other, number, song_end)[1]
            return (part.start < region.end and stop > region.start
                    and (bool(part.player) or any(part.start <= n.tick < part.end for n in other.notes)))

        for other in self.song.tracks:
            if other.id == track.id:
                continue
            if other.is_audio:
                busy = any(plays_here(other, number, r) for number, r in enumerate(other.regions))
            else:
                busy = any(region.start <= n.tick < region.end for n in other.notes) or any(
                    plays_here(other, number, r) for number, r in enumerate(other.note_regions))
            if busy:
                found.append((other.id, self._track_label(other)))
        return found

    def _follow_problem(self, track, follow_id):
        """Why a track cannot be followed, or '' if it can."""
        if follow_id is None:
            return "Choose the track to follow"
        if follow_id == track.id:
            return "A rhythm player cannot follow its own track"
        other = self.song.track_by_id(follow_id)
        if other is None:
            return "That track is not there any more"
        loop = self._follow_loop(follow_id, track.id)
        if len(loop) == 1:
            return ("{} already follows this track, and two players cannot follow each other. Change that "
                    "one first.".format(other.name))
        if loop:
            # a longer loop (A follows B, B follows C, C would follow A) played forever: refused (the review,
            # 23 Oct 2026; it was accepted and then stopped playback and export)
            names = [self.song.track_by_id(tid).name for tid in loop]
            links = ["{} follows {}".format(a, b) for a, b in zip(names, names[1:] + ["this track"])]
            chain = ", ".join(links[:-1]) + " and " + links[-1]
            return ("That would make a loop: {}. Players in a loop cannot follow each other. Change one of them "
                    "first.".format(chain))
        return ""

    def _followed_tracks(self, track):
        """The ids of the tracks this track's rhythm players follow."""
        found = []
        for region in track.note_regions:
            settings = players.clean_settings(region.player) if region.player else None
            if settings and settings["follow"] == "track" and settings.get("follow_track") is not None:
                if settings["follow_track"] not in found:
                    found.append(settings["follow_track"])
        return found

    def _follow_loop(self, start_id, back_id):
        """The chain of tracks from `start_id` that leads back to `back_id` by following ([start_id, ..., the one
        that follows back_id]), or [] when following from there never comes back."""
        seen = set()

        def walk(tid, path):
            if tid in seen:
                return []
            seen.add(tid)
            current = self.song.track_by_id(tid)
            if current is None or current.is_audio:
                return []
            followed = self._followed_tracks(current)
            if back_id in followed:
                return path + [tid]
            for next_id in followed:
                found = walk(next_id, path + [tid])
                if found:
                    return found
            return []

        return walk(start_id, [])

    # -- performances (cached) ----------------------------------------------
    def _section_starts(self, region):
        """Where the song's sections start inside a region (a crash can come at each)."""
        tl = self.song.timeline
        starts = [tl.bar_to_tick(self.song.section_bounds(i)[0]) for i in range(len(self.song.sections))]
        return [tick for tick in starts if region.start <= tick < region.end]

    @staticmethod
    def _next_intensity(track, region, at=None):
        """The Intensity of the drummer region that starts where this one ends on the same track (None: none
        there, or it is muted, or not a drummer). A louder one gets a hi-hat build in this region's last bars.
        at: where to look instead of the region's end (where a looping region's playing stops, for its last repeat;
        rules 7)."""
        end = region.end if at is None else at
        for other in track.note_regions:
            if other is region or other.start != end or other.mute or not other.player:
                continue
            found = players.clean_settings(other.player)
            if found and found["player"] == "anvil":
                return found["intensity"]
        return None

    @staticmethod
    def _cut_by_the_next_part(track, region, settings, lead_into):
        """Where the part heard of a looping region's last repeat ends (counted in its first play) when another part
        cuts the loop partway through that repeat: a rhythm player region with other settings than the loop's, starting
        where the loop's playing stops (lead_into; arrangement.sounding_notes). Rules 7 (Russell, 25 Oct 2026, "Lead in
        wherever it is cut"). None, and the repeat plays as before, when the last repeat heard is a whole one, the
        song's end cuts it, or what starts there carries the loop on: a copy with the loop's settings, or notes (what
        Split, Delete and a take leave there, so they keep what you hear)."""
        if not settings or not players.rules_7(settings) or lead_into is None or lead_into <= region.end:
            return None
        part = (lead_into - region.start) % max(1, region.length)
        after = next((r for r in track.note_regions if r is not region and r.start == lead_into), None)
        if not part or after is None or not after.player or after.player == region.player:
            return None
        return region.start + part

    @staticmethod
    def _lead_in_where_cut(settings, cut, coming, play):
        """The part heard of a loop's last repeat that another part cuts at `cut` (_cut_by_the_next_part), played as a
        region ending there plays it: a bass, keys, synth or guitar part's last bar leads into the chord there, and
        nothing rings past it; a drummer builds into the louder drummer there, in the last two bars (fewer when less
        is heard), and only then (one that would not build plays as before). play(end, next_intensity) performs the
        region's first play up to `end`; coming: the Intensity of the drummer there (_next_intensity). None: the whole
        repeat, cut where the playing stops, as before (until then the build or the lead-in, at the end of the repeat,
        was always cut off with it)."""
        if cut is None:
            return None
        if settings["player"] != "anvil":
            return play(cut, coming)
        if coming is None:
            return None
        built = play(cut, coming)
        return None if built.notes == play(cut, None).notes else built

    def _cut_on_the_grid(self, region, settings, lead_into, cut):
        """Rules 7: where (counted in its first play) a looping region's last repeat heard is cut partway by another
        part (cut, _cut_by_the_next_part: a rhythm player region with other settings) or by the song's end, for
        _played_whole; None for a whole repeat, for what carries the loop on (a copy with the loop's settings, or
        notes: what Split, Delete and a take leave there, cut where it is heard as before, so they keep what you
        hear), and for older rules. lead_into: where the loop's playing stops."""
        if cut is not None:
            return cut
        if not settings or not players.rules_7(settings) or lead_into is None or lead_into <= region.end \
                or lead_into < self.song.song_end_tick():
            return None
        part = (lead_into - region.start) % max(1, region.length)
        return region.start + part if part else None

    def _played_whole(self, settings, region, where, coming, play, human):
        """A looping region's last repeat heard played whole, as before, when _lead_in_where_cut gives None (a drummer
        that does not build, what carries the loop on, or the song's end cutting it). Cut partway by another part or
        by the song's end (rules 7; where: _cut_on_the_grid), what is heard of it is decided by the notes' places on
        the grid, not by where the human feel moved them (the sanity sweep, 26 Oct 2026): a note on the grid at the
        cut or after it is never heard (the loop's kick, moved a few milliseconds earlier, was heard just before the
        next region's own kick and crash), and one before it always is, at the latest just before the cut, as a region
        ending there plays it (moved past it, it was lost). Where the song's end cuts it, a bass, keys, synth or guitar
        note ends there (a pad chord rang on past the end, and an export ran on with it). play(end, next_intensity,
        humanize) performs the region's first play up to `end`; human: whether play uses the human feel."""
        whole = play(region.end, coming)
        if where is None:
            return whole
        clean = players.clean_settings(settings)
        melodic = clean["player"] != "anvil"
        notes = whole.notes
        if human and players.human_feel(clean):
            tl = self.song.timeline
            grid = sorted(play(region.end, coming, False).notes, key=lambda n: (n.tick, n.pitch))
            if melodic:
                # (each note's place on the grid, from the human feel itself: a note's length never moves it, so it
                # carries the note's place in the grid; the lengths are the ones heard)
                lengths = {}
                for n in notes:
                    lengths.setdefault((n.tick, n.pitch, n.velocity), []).append(n.length)
                tagged = [Note(n.tick, i + 1, n.pitch, n.velocity) for i, n in enumerate(grid)]
                kept = []
                for moved in players._humanize(tagged, clean, tl, region.start, region.end):
                    found = lengths.get((moved.tick, moved.pitch, moved.velocity))
                    if not found:
                        kept = None          # (never so: the notes heard are these, moved)
                        break
                    length = found.pop(0)
                    if grid[moved.length - 1].tick < where:
                        kept.append(Note(min(moved.tick, where - 1), length, moved.pitch, moved.velocity))
                if kept is not None:
                    notes = players._one_at_a_time(kept, clean["player"])
            else:
                notes = players._humanize([n for n in grid if n.tick < where], clean, tl, region.start, where)
        if melodic:          # (cut by the song's end: another part cutting it is played to the cut, _lead_in_where_cut)
            notes = [n if n.tick + n.length <= where else Note(n.tick, max(1, where - n.tick), n.pitch, n.velocity)
                     for n in notes]
        return dataclasses.replace(whole, notes=notes)

    def kit_levels(self, track):
        """The kit-piece loudness a drummer on this track plays with ({piece key: percent}, only those not at 50):
        the track's own (Track settings), in every project. An older project's tracks have none (every piece at 50),
        so they play as they did."""
        if track is None:
            return {}
        return player_pieces.clean_kit_levels(track.kit_levels)

    def track_has_drummer(self, track_id):
        """True when the track has a drummer (Anvil) rhythm player region."""
        track = self.song.track_by_id(track_id)
        if track is None or track.is_audio:
            return False
        for region in track.note_regions:
            settings = players.clean_settings(region.player) if region.player else None
            if settings and settings["player"] == "anvil":
                return True
        return False

    def performance(self, track, region, chain=(), human=None, lead_into=None):
        """A rhythm player region's notes (worked out once for each set of inputs).
        chain: the tracks whose players are being worked out and wait for this one (they are not followed back).
        human: False for the notes on the grid, with no human feel (what another player follows).
        lead_into: the tick whose chord the last bar leads into (players.perform; None: the region's end). Only a
        rules-4 bass, keys, synth or guitar region leads into a chord, and a rules-7 drummer builds into the region
        that starts there (a looping region's last repeat, builds_into); for any other it is left out."""
        settings = players.clean_settings(region.player)
        if not (leads_into_a_chord(settings) or builds_into(settings)) or lead_into == region.end:
            lead_into = None
        # (the chord at the region's end too: from 0.9.8 the last bar leads into it, players._chord_after_the_region)
        span_chords = [c.to_list() for c in self.song.chords if c.tick <= region.end]
        hits = self._follow_hits(track, region, settings, chain)
        sections = self._section_starts(region)
        coming = self._next_intensity(track, region, lead_into) if settings["player"] == "anvil" else None
        if human is None:
            human = getattr(self, "human_feel", True)      # tests that check the grid itself turn it off
        mix = self.kit_levels(track) if settings["player"] == "anvil" else {}
        cut = self._cut_by_the_next_part(track, region, settings, lead_into)     # (rules 7: the last repeat cut short)
        where = self._cut_on_the_grid(region, settings, lead_into, cut)        # (rules 7: _played_whole)
        key = json.dumps([settings, region.start, region.end, span_chords, self._timeline_key(), sections, coming,
                          human, None if hits is None else [(h.tick, round(h.weight, 3)) for h in hits]]
                         + ([mix] if mix else [])
                         + ([lead_into, [c.to_list() for c in self.song.chords if c.tick <= lead_into]]
                            if lead_into is not None else []) + ([["cut", cut]] if cut is not None else [])
                         + ([["on the grid", where]] if where is not None else []), sort_keys=True, default=str)
        cache = self.__dict__.setdefault("_performances", {})
        found = cache.get(key)
        if found is None:
            if hits is None and settings["follow"] == "track":
                settings = dict(settings, follow="chords")     # the followed track is gone: follow the chords

            def play(end, next_intensity, humanize=human):
                return players.perform(settings, region.start, end, self.song.timeline, self.song.chords, hits,
                                       sections, next_intensity=next_intensity, humanize=humanize, kit_levels=mix,
                                       lead_into=lead_into)

            found = self._lead_in_where_cut(settings, cut, coming, play)
            if found is None:
                found = self._played_whole(settings, region, where, coming, play, human)
            if len(cache) > 256:
                cache.clear()
            cache[key] = found
        return found

    def _timeline_key(self):
        tl = self.song.timeline
        return json.dumps(tl.to_dict(), sort_keys=True)

    def _follow_hits(self, track, region, settings, chain=()):
        """The followed track's hits in the region (None when not following a track). chain: as for performance."""
        if settings["follow"] != "track":
            return None
        other = self.song.track_by_id(settings.get("follow_track"))
        if other is None or other.id == track.id:
            return None
        tl = self.song.timeline
        if other.is_audio:
            hits = []
            # rules 8 (0.9.12): a recording that loops is followed through every repeat that plays in the region.
            # Until then only its first time through was heard, so a player following a looping riff locked to it in
            # the first bars and played its own style under all the repeats.
            repeats = players.rules_8(settings)
            song_end = self.song.song_end_tick() if repeats else 0
            for number, recording in enumerate(other.regions):
                if recording.mute or recording.take is None:
                    continue
                found = self._recording_hits(recording, settings["sensitivity"])
                began = tl.tick_to_seconds(recording.tick)
                first, last, stop = 0, 0, None
                each = recording.frames / float(AUDIO_RATE)
                if repeats and recording.loops != 1 and each > 0 and found:
                    count, stop = arrangement.audio_region_repeats(other, number, tl, song_end)
                    # (only the repeats that can reach the region: a loop to the end of a long song has thousands)
                    first = max(0, int((tl.tick_to_seconds(region.start) - began) / each) - 1)
                    last = min(count - 1, int((tl.tick_to_seconds(region.end) - began) / each) + 1)
                for k in range(first, last + 1):
                    for hit in found:
                        seconds = began + k * each + hit.sample / float(AUDIO_RATE)
                        tick = int(round(tl.seconds_to_tick(seconds)))
                        if region.start <= tick < region.end and (stop is None or tick < stop):
                            hits.append(players.Hit(tick, 0.5 * hit.loudness + 0.3 * hit.low + 0.2, hit.low))
            hits.sort(key=lambda h: h.tick)
            return hits
        # the followed player's notes on the grid (the review, 23 Oct 2026): with its human feel each note of a rolled
        # chord was a hit of its own, a few milliseconds apart, and the follower played off the grid
        notes = self.sounding_notes(other, avoid=set(chain) | {track.id}, human=False)
        return players.hits_from_notes(notes, region.start, region.end, tl)

    def _recording_hits(self, recording, sensitivity):
        """Hits found in a recording (the take that plays), cached by file and sensitivity."""
        path = os.path.normcase(self.audio_path(recording.take.file))
        key = (path, recording.offset, recording.length, int(sensitivity))
        cache = self.__dict__.setdefault("_onsets", {})
        found = cache.get(key)
        if found is None:
            data = self.load_audio(recording.take.file)
            if data is None:
                return []
            data = data[recording.offset:]
            if recording.length:
                data = data[:recording.length]
            try:
                found = onsets.find_hits(data, AUDIO_RATE, sensitivity)
            except Exception:  # noqa: BLE001 - a recording that cannot be read for hits is simply not followed
                log.exception("Finding hits failed in %s", recording.take.file)
                found = []
            if len(cache) > 128:
                cache.clear()
            cache[key] = found
        return found

    def sounding_notes(self, track, avoid=None, human=None):
        """What an instrument track really plays (loops repeated, rhythm players performed).
        avoid: a track id, or a set of them, whose players must not be followed back: the tracks waiting for this
        one's notes. A player that would follow one of them follows the chords instead, so a loop of followers
        (refused now, but a project file may hold one) plays instead of going round forever.
        human: False for the rhythm players' notes on the grid, with no human feel (what another player follows)."""
        chain = set() if avoid is None else ({avoid} if isinstance(avoid, int) else set(avoid))
        feel = getattr(self, "human_feel", True) if human is None else human

        def perform_for(t, region, lead_into=None):
            settings = players.clean_settings(region.player)
            if not (leads_into_a_chord(settings) or builds_into(settings)) or lead_into == region.end:
                lead_into = None
            if settings and settings["follow"] == "track" and settings.get("follow_track") in chain:
                settings = dict(settings, follow="chords")
                coming = self._next_intensity(t, region, lead_into)

                def play(end, next_intensity, humanize=feel):
                    return players.perform(settings, region.start, end, self.song.timeline, self.song.chords,
                                           None, self._section_starts(region), next_intensity=next_intensity,
                                           humanize=humanize,
                                           kit_levels=self.kit_levels(t) if settings["player"] == "anvil" else None,
                                           lead_into=lead_into)

                cut = self._cut_by_the_next_part(t, region, settings, lead_into)
                found = self._lead_in_where_cut(settings, cut, coming, play)
                return (self._played_whole(settings, region, self._cut_on_the_grid(region, settings, lead_into, cut),
                                           coming, play, feel) if found is None else found).notes
            return self.performance(t, region, chain, human, lead_into).notes

        return arrangement.sounding_notes(self.song, track, perform_for)

    def all_sounding_notes(self):
        """{track id: notes} for every instrument track of the song (for playback and export)."""
        return {t.id: self.sounding_notes(t) for t in self.song.tracks if not t.is_audio}

    # ------------------------------------------------------------------
    # trimming and looping regions (every kind)
    # ------------------------------------------------------------------
    def region_loops(self, track_id, index):
        return self._region(track_id, index)[1].loops      # a plain message when there is no such region

    def set_region_loops(self, track_id, index, loops):
        """How many times a region plays in a row (1 = once); 0 loops it until the next region."""
        loops = int(loops)
        if not 0 <= loops <= 999:
            raise ValueError("A region can play from 1 to 999 times (0 loops it until the next region)")
        self._need_regions(track_id, [index])
        from .session import TooLong

        end_bar_before = self.song.end_bar()     # (_new_length_words: a higher count past the end)
        stops = self._loop_stops([self.regions_of(track_id)[index]])    # (a longer song: loops to its end play on)
        try:
            with self.edit("loop region"):
                region = self.regions_of(track_id)[index]
                if self.song.track_by_id(track_id).is_audio and region.loops != loops:
                    region.to_todays_rules()           # (a recording changed by hand: today's rules)
                region.loops = loops
        except TooLong:
            raise ValueError("A song can be at most {} bars long, so this region can play at most {}.".format(
                MAX_BARS, self._count_words(self._most_loops(track_id, index), "time"))) from None
        words = self.describe_region_item(track_id, index, number=False)
        longer = self._new_length_words(end_bar_before)
        if longer:
            words += ". " + longer
        self.announce(self._and_loops(words, self._loop_words(stops)))      # (its words, the new length, the loops)

    def _most_loops(self, track_id, index):
        """How many times a region can play in a row before its repeats would reach past bar MAX_BARS."""
        track, region = self._region(track_id, index)
        tl = self.song.timeline
        if track.is_audio:
            seconds = tl.tick_to_seconds(region.end_tick(tl)) - tl.tick_to_seconds(region.tick)
            room = tl.tick_to_seconds(self.song.max_tick()) - tl.tick_to_seconds(region.tick)
            return max(1, int(room / seconds + 1e-9)) if seconds > 0 else 1
        return max(1, (self.song.max_tick() - region.start) // max(1, region.length))

    def trim_region(self, track_id, index, start_tick, end_tick, speak=True, merge_key=None):
        """Change where a region starts and ends; its music stays where it is in the song.

        On an instrument track, notes outside the new span are removed (Control+Z brings them back); a
        rhythm player fills whatever length it has. A recording is trimmed: its start moves into the
        recording (or back out, up to where it really begins), and its end shortens or lengthens it.
        merge_key: presses of one nudge key in a row (session_nudge.py) are one undo step. Afterwards loop_words says
        where each loop the trim made stop somewhere else now plays to (_loop_words), for a caller that speaks for
        it, after the song's new length when the trim made it longer ("The song is now 18 bars long. Pad now loops
        to bar 19", without a full stop at the end)."""
        track = self._need_regions(track_id, [index])
        start_tick, end_tick = int(start_tick), int(end_tick)
        if end_tick <= start_tick:
            raise ValueError("A region must end after it starts")
        if start_tick < 0:
            raise ValueError("A region cannot start before the beginning of the song")
        tl = self.song.timeline
        self.loop_words = ""
        end_bar_before = self.song.end_bar()     # (_new_length_words: an end moved past the end)
        loops = self._loop_stops([self.regions_of(track_id)[index]])
        if track.is_audio:
            region = track.regions[index]
            start_frame = int(round((tl.tick_to_seconds(start_tick) - tl.tick_to_seconds(region.tick)) * AUDIO_RATE))
            new_offset = region.offset + start_frame
            if new_offset < 0:
                raise ValueError("The recording begins at {}; a region cannot start before its recording".format(
                    self.describe_position(int(round(tl.seconds_to_tick(
                        tl.tick_to_seconds(region.tick) - region.offset / float(AUDIO_RATE)))))))
            frames = int(round((tl.tick_to_seconds(end_tick) - tl.tick_to_seconds(start_tick)) * AUDIO_RATE))
            available = region.take.frames - new_offset
            if available <= 0:
                raise ValueError("That would trim away the whole recording")
            with self.edit("trim recording", merge=merge_key is not None, merge_key=merge_key):
                target = self.song.track_by_id(track_id).regions[index]
                was = (target.offset, target.length, target.tick)
                target.offset = new_offset
                target.length = 0 if frames >= available else max(1, frames)
                target.tick = start_tick
                if (target.offset, target.length, target.tick) != was:
                    target.to_todays_rules()           # (trimmed by hand: today's rules, song.RECORDING_RULES)
                self.song.track_by_id(track_id).sort_regions()
                new_index = next(i for i, r in enumerate(self.song.track_by_id(track_id).regions) if r is target)
        else:
            others = [r for i, r in enumerate(track.note_regions) if i != index]
            if any(r.start < end_tick and r.end > start_tick for r in others):
                raise ValueError("That would overlap the next or previous region. Shorten that one first, or move "
                                 "this one.")
            with self.edit("trim region", merge=merge_key is not None, merge_key=merge_key):
                target_track = self.song.track_by_id(track_id)
                region = target_track.note_regions[index]
                old_start, old_end = region.start, region.end
                if not region.player:
                    target_track.notes = [n for n in target_track.notes
                                          if not (old_start <= n.tick < old_end and not start_tick <= n.tick < end_tick)]
                region.start, region.end = start_tick, end_tick
                if region.player and start_tick != old_start:     # (the notes that stay keep their feel: keep_feel)
                    region.player = players.keep_feel(region.player, old_start, start_tick, 0)
                target_track.note_regions.sort(key=lambda r: r.start)
                new_index = next(i for i, r in enumerate(target_track.note_regions) if r is region)
        # (the region after a loop, its start moved later, lets the loop play on: said here, or by the caller);
        # an end moved past the end of the song makes it longer: its new length comes first, and for a caller the
        # words end without a full stop, as they are put after its own words or before more
        longer = self._new_length_words(end_bar_before)
        self.loop_words = self._and_loops(longer, self._loop_words(loops)).rstrip(".")
        # (for loop_words_again: where the song ended and the loops stopped before the trim and after it)
        self._trim_marks = (end_bar_before, loops, self.song.end_bar(),
                            self._loop_stops([self.regions_of(track_id)[new_index]]))
        if speak:
            self.announce(self._and_loops("Trimmed. {}".format(self.describe_region_item(track_id, new_index,
                                                                                        number=False)),
                                          self.loop_words))
        return new_index

    def loop_words_again(self):
        """The last trim's loop_words again, once more edits are to be said with them in one sentence (Region settings:
        a trim and a new loop count with one OK, the trim's words first). Each loop is named once, where it finally
        plays to, and the song's new length once (the sixth review of 26 Oct 2026; the sentence named a loop twice,
        where the trim left it and where the loop count moved it): a loop that has moved on since the trim is left
        out, as the later words name it, and so is the new length when the song has grown again since."""
        end_before, before, end_after, after = getattr(self, "_trim_marks", (0, [], 0, []))
        now = {id(region): stop for _track, region, stop in self._loop_stops()}
        moved_on = {id(region) for _track, region, stop in after if now.get(id(region), stop) != stop}
        longer = self._new_length_words(end_before) if self.song.end_bar() == end_after else ""
        loops = self._loop_words([entry for entry in before if id(entry[1]) not in moved_on])
        return self._and_loops(longer, loops).rstrip(".")
