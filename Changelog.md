# Musician Forge release notes

## 0.9.16 (3 December 2026, in testing)

To install this version: if 0.9.15 or any earlier version is on your computer, remove it first (run Remove Musician
Forge in its folder; your projects in Documents, Musician Forge Songs, are kept), then follow the steps under
Installing this version in 0.9.14, below, with this version's zip file.

After installing, if you record with the computer's own microphone: open Options, Audio settings and press Set the
microphone level again, because raw sound is quieter than the sound 0.9.15 recorded. If you measured the recording
delay with a built-in microphone in 0.9.15, measure it again as well (Options, Measure the recording delay).

### New features and improvements

- Every microphone always records raw sound, without Windows' noise reduction or other processing, for voices and
  for instruments. In 0.9.15 a built-in microphone was recorded with Windows' processing on. The Raw microphone sound
  check box is gone from Audio settings: nothing turns raw sound off. "This microphone" says that it records raw
  sound.
- Raw sound from a built-in microphone can be quiet. Set the microphone level, in Audio settings, makes it loud
  enough, with Musician Forge's own Microphone level (up to 30 dB louder).
- When raw sound cannot be had, Musician Forge still records and says so, once for each microphone each time it
  runs: before the take, and in the microphone test. That happens with the DirectSound and MME audio drivers (choose
  Windows WASAPI for raw sound) and with a sound card that refuses it (the words say how to turn Windows' Audio
  enhancements off). "This microphone" says so too when DirectSound or MME is chosen.
- Pitch correction keeps a held note on one note. A note is chosen from the steady pitch around each moment, and
  kept until you have clearly moved to another, so a vibrato is still heard, on one note.
- Pitch correction carries on across the consonants of the words you sing, instead of starting again at every
  syllable.
- Recordings in songs made with earlier versions get the smoother pitch correction too, the next time the song is
  opened. Notes sung with a pause between them, that stay clear of the halfway point between two notes of the key,
  sound exactly as before.

### Bug fixes

- A built-in microphone lost held notes, and pitch correction sounded choppy on its recordings: since 0.9.15 it was
  recorded with Windows' noise reduction on.
- Pitch correction changed its mind between two notes many times a second when a note was sung between them (a
  third of a semitone sharp of B in C major, say, with a vibrato): it pulled to one, then the other.
- One missed pitch reading inside a note (a breath, or a dip in level) sent the note back to where it was sung, to
  slide into tune again.
- After every consonant the correction started again from the pitch as sung, so with a slow Speed each syllable slid
  into tune.
- A take whose file could not be written (a full disk, or a OneDrive folder that was not there for a moment) was lost
  without a word. It is now kept with Musician Forge's own files until you save the project, and Musician Forge says
  so; when nothing can take the file, it says that the take is lost, and why.

## 0.9.15 (17 November 2026, in testing)

To install this version: if 0.9.14 or any earlier version is on your computer, remove it first (run Remove Musician
Forge in its folder; your projects in Documents, Musician Forge Songs, are kept), then follow the steps under
Installing this version in 0.9.14, below, with this version's zip file.

### New features and improvements

- Recording with the computer's built-in microphone. Musician Forge now recognizes a laptop's or tablet's own
  microphone (Windows says whether a microphone is built in, or connected by USB or Bluetooth), and Options, Audio
  settings says so under "This microphone".
- Musician Forge's own Microphone level, in Audio settings: up to 30 dB louder, remembered for each microphone.
  "Set the microphone level" listens for five seconds while you sing, then sets the level so your loudest singing
  reaches about -10 dB. A safety limiter keeps a boosted microphone from distorting. Windows settings are not
  changed.
- A built-in microphone starts with Windows' own processing on (Raw microphone sound off for it), which makes a
  built-in microphone louder and clearer for singing. Every other microphone keeps raw sound, as before; the check box
  changes it for the kind of microphone chosen.
- The first time you record with a built-in microphone whose level has never been set, Musician Forge says so once,
  and where the level is set, then records as normal.
- A safety limiter on playback and exports keeps the mix from distorting when several instruments play loud
  together: it turns down only the loud moments, smoothly, and leaves a quieter mix exactly as it was. It can be
  turned off in Audio settings. When it had to turn the mix down by more than about 3 dB, Musician Forge says so
  after Stop and after an export, with how much and the loudest tracks to turn down.
- New projects start their tracks at volume 70 instead of 80, so three or four instruments playing held chords
  stay under full volume. Projects saved before keep 80 for the tracks you add to them.
- Metal and hard rock drummers start at Intensity 100 in every region you make. Changing a region's style to metal
  or hard rock sets Intensity 100 too ("Intensity 100"); changing it to another style puts it back to 60 if you had
  not changed it yourself ("Intensity back to 60"). As in every style, the hi-hat opens from Intensity 70 when its
  How open the hi-hat is says by intensity. Older regions keep their Intensity.
- A kit piece's window, and the part's window of the bass, keys, synth and guitar players, no longer has a
  Complexity of its own: the region's Complexity decides how busy the player is, and each piece's Pattern says what
  it plays. A piece given its own Complexity in an older version keeps playing that way, its window says so, and
  "Play this piece as the style does" puts it back.
- New patterns: the swing pattern on the Hi-hat, and the ride bell on the "and" of every beat.
- Mute, Solo, Volume and Pan for the selected track are right after the Tracks list, one Tab away, and follow the
  track you are on. They left Track settings and the Track group. M, S and the bracket keys in the Tracks list still
  work, and moving a slider several times in a row is one undo step.
- Region settings holds a region's settings in one window: its name, Mute, Move the whole region, the trim, the
  loop, and for notes Transpose and "Quantize the notes"; for a recording, its take and gain. Every change in it is
  one undo step. Enter on a recording opens it too. Single notes are still edited in the event list.
- The Edit group keeps Undo, Redo, Select, Select or unselect, Select all, Cut, Copy, Paste, Duplicate and Delete.
  Go to bar is in the Transport group, and Quantize in Region settings (Control+Q and Control+G still work). The
  Region group keeps Open region, Split, Join, Region settings, Reforge and New rhythm player region (M and F2 in the
  Regions list still mute and rename).

### Bug fixes

- Three or more instruments playing together could distort: the mix was cut off flat at full volume.
- A built-in microphone could record too quietly to use: raw sound skipped the step that makes a built-in microphone
  array loud, and Musician Forge had no level of its own. The microphone test and the warning after a very quiet
  recording now point to Set the microphone level.

## 0.9.14 (13 November 2026, in testing)

Important for testers: the installer of 0.9.13 and earlier could fail without a word. If any earlier version of
Musician Forge is on your computer, remove it and install this version afresh, with the steps under Installing this
version, below.

### New features and improvements

- The installer is heard from its first words. A screen reader reads only what is written after it has started
  listening to a new window, so Install or Update Musician Forge now waits two seconds before it says "Installing
  Musician Forge. This takes a few minutes. Please wait."
- A problem opens in Notepad. When the installer cannot go on, it says why and what to do, and the same message
  opens in Notepad, where it stays, can be read line by line and copied into an email. The message is also kept in
  the logs folder, as installer_message.txt.
- The window's title says how things stand: "Musician Forge installer: looking for Python", "installing, please
  wait", "finished, Musician Forge is ready", or "not installed, the reason is in this window and in Notepad".
- Only Enter closes the windows of Install or Update Musician Forge, Start Musician Forge and Remove Musician Forge,
  so they can be read with the arrow keys or a screen reader's review keys first. Start Musician Forge and Remove
  Musician Forge wait two seconds before their first words too.
- No long silence: the installer says "Looking for Python on this computer.", and a step that takes a while says
  every half minute that it is still working, with the time so far.
- A clearer message when the installer is started from inside the zip file, or when only that one file was
  downloaded: it gives the steps to extract the zip file, and the folder it was started from.
- When Windows' Smart App Control blocks a part Musician Forge needs, the installer says so in plain words.
- The install log says which Pythons were found on the computer, and why one could not be used.

### Bug fixes

- The installer's message could go unread: it was written in the first instant, before a screen reader was
  listening, so only the window's name, "Musician Forge installer", was read.
- The installer's window closed at the first key, an arrow key pressed to read it too, and its message was gone.
  The same happened in Start Musician Forge and Remove Musician Forge.
- The search for Python could wait for ever, without a word, when a Python on the computer stopped to ask a
  question: every program the installer runs now reads no keys.
- The packages step was silent for one to three minutes.
- A letter the installer's window cannot show can no longer stop the install.

### Installing this version

1. If an earlier version is on your computer: close Musician Forge, run Remove Musician Forge in the old Musician
   Forge folder (your projects in Documents, Musician Forge Songs, are kept), then delete the old folder and the old
   zip file. An older Remove window may say only its name: press Y to remove, Y to keep your settings, then any key.
2. On Musician Forge's GitHub page, choose Code, then Download ZIP.
3. In File Explorer, select the zip file in your Downloads folder. Do not press Enter on it.
4. Press Alt+Enter for its Properties. If there is an Unblock check box, check it and press Enter on OK.
5. Press Shift+F10, choose Extract All, and press Enter on Extract.
6. Open the Musician-Forge-DAW-main folder inside the folder Windows made.
7. Select Install or Update Musician Forge and press Enter. If Windows asks whether to run it, choose Run.
8. Listen to the steps, up to "Musician Forge is installed and ready." Press Enter to close the window.
9. Run Start Musician Forge.

If the installer stops, it says why, and its message opens in Notepad. The Guide for Testers has more, under
Installing.

## 0.9.13 (11 November 2026, in testing)

### New features and improvements

- The Toms take the hand that keeps time. On the rock, hard rock, metal, jazz, funk and pop drummers, turning the
  Toms on turns off whichever keeps time: the Hi-hat, the Ride, or the crash or china in a groove that keeps time on
  it ("Toms on, hi-hat off"). Turning the Toms off brings it back ("Toms off, hi-hat on"), and turning it on again
  turns the Toms off ("Hi-hat on, toms off"), as the Ride and the Hi-hat take turns. The Toms keep the hand through
  a change of variation or style, and tom hits set by hand in the Step pattern take no turn. Each is one undo step.
- Complexity makes eight more grooves busier (new and changed regions): metal's thrash, half-time breakdown and
  blast beat, hard rock's variations 3 and 5, rock's variation 6, funk's linear groove and jazz's variation 4. Above
  45 each adds notes of its own, more of them the higher Complexity goes, and the notes added this way stay once
  they have come in. The breakdown keeps its half-time feel: at 100 it plays about twelve kicks and four snares a
  bar where it played five and one, the snare on three still the loudest, with nothing on two or four.
- The drummer's fills are built the ways drummers build them (rock, hard rock, metal, funk and pop; new and changed
  regions). A fill moves between the snare and the toms: the snare first and then down the toms, two strokes on the
  snare and two on a tom, a snare accent leading a tom, or the two in turn. Others use both hands together on the
  snare and a tom with the kick between, or the hands and the feet in turn.
- Flams in fills: on the snare with the kick after each one, and now and then on the first stroke of another fill,
  most often in metal and hard rock.
- Stop breaks: the groove stops, its kick too, for a few big hits with silence between them. Both hands land on the
  snare and the floor tom with the kick; the last beat is a flam on the snare and then the kick, or both hands
  again; and the crash lands on the next bar. A stop break is three times as likely in the last bar of a section or
  of the region.
- A cymbal kept going in a fill: one hand plays the snare on the beats while the other keeps the china (where the
  groove has one, else the crash) on the offbeats with the kick. In a groove that keeps time on the crash or china,
  the free hand does the same in half of the flam and both-hands fills.
- Bigger fills use the snare and the toms: from Fill complexity 75 no fill is the toms alone, and below it only a
  short one can be.
- A fill that plays the kick itself (a stop break, the hands and the feet in turn, flams, both hands together, a
  cymbal kept going) takes the groove's own kick out from where it starts, so the fill's kick is the one you hear.
- Install or Update works with Python from the Microsoft Store (64-bit 3.12, 3.13 or 3.14). The Store's Python hides
  every new file under AppData in a folder only it can see, so with it Musician Forge keeps its own files (its
  Python environment and packages, the instrument engine, the sounds and its settings) in the MusicianForge folder
  of your user folder, C:\Users\your name\MusicianForge, and says so. Start Musician Forge and Remove Musician
  Forge find that folder by themselves, and a note in it, about_this_folder.txt, says what it is. python.org's
  Python is still used first when a computer has both, and an install made with it stays where it was. When an
  install changes from one Python to the other, your settings come along.
- The Toms' line says "in fills only" whenever they are off and still play in the fills ("Toms: off, in fills only,
  the hi-hat keeps time").

### Bug fixes

- Fixes the hi-hat playing on top of the toms when the Toms were turned on.
- Fixes the Hi-hat reading "on" beside a Crash pattern of your own that keeps time (a crash on every beat), where
  the drummer, riding the crash, played none of it: choosing such a pattern turns the Hi-hat off, and says so.
- Fixes the Snare's own Complexity at 100 putting a snare as loud as the backbeat on nearly every eighth note, the
  other beats too, so no backbeat was left to hear: the notes it adds come between the beats and softer (new and
  changed regions).
- Fixes a fill losing its own kicks under Follow: at Follow amount 100 the hands and the feet in turn lost their
  feet, and the kick that lands with a fill's last stroke was gone (new and changed regions).
- Fixes Ember's comping and stabs leaving a whole bar with no chord now and then at low Complexity (new and changed
  regions).
- Fixes a region made by a newer version of Musician Forge playing by the oldest rules: it plays by this version's
  newest.
- Fixes the Toms reading "Toms: off" after they were turned on and off again while they still played in every fill,
  and "Toms: off, in fills only, not in fills" with In fills turned off.
- Fixes the Follow summary counting "accents" where it counts the hits a player follows ("3 of the 5 hits it
  follows").

### Older projects

- They play the same notes as before: every rhythm player region keeps the rules it was made under, its fills, its
  grooves at every Complexity and what it follows too, until you change something in it. Toms and a hi-hat that were
  both on in an older region both still play, until you turn one of them on or off.

### New projects

- New and changed rhythm player regions use this version's rules.

## 0.9.12 (10 November 2026, in testing)

### New features and improvements

- The drummer's fills are played as a drummer plays them (new and changed regions). A fill is a rhythm that keeps
  every beat: it comes in on the beat it starts on, and Fill complexity decides how full each beat is (the beat
  alone, eighth notes, three notes, sixteenth notes), fuller towards the end of the fill. Flams come on the beats and
  the eighth notes only, each grace note the same short moment before its stroke at every tempo, and they stay with
  their stroke through swing and the human feel. Thirty-second notes come only as a ruff at the end of a snare roll,
  into the next bar (from Fill complexity 60, up to 140 beats a minute). The hits of a run are evenly loud, a little
  louder on the beats and towards the end, and the kick lands with the fill's last stroke. A drum machine's doubled
  hits are the last steps of its roll, in a row.
- A change of variation or style puts the hi-hat, the ride and the crash cymbals back to what the new groove plays,
  so the cymbal the groove keeps time on always plays, and Musician Forge says what changed ("Hi-hat off, crash
  on"). A Pattern you chose for one of them is kept: it waits where the new groove keeps time on another cymbal
  ("Hi-hat: off, the crash cymbals keep time") and plays again in a groove that keeps time on its own cymbal. A
  cymbal you turned off by hand comes back on with the change. The kick, the snare and the other pieces stay as you
  set them.
- Where the groove keeps time on the crash (metal's thrash and breakdown), the Crash cymbals turned on or off by hand
  take turns with the hi-hat and the ride, as those two do with the crash ("Crash cymbals on, hi-hat off").
- Follow locks to every hit of a sparse riff (new and changed regions): in a bar where the followed part has fewer
  hits than eighth notes, every hit is followed, the syncopated ones too. A busier part is followed on its stronger
  half: a part in sixteenth notes on its eighth notes, a part in eighth notes on its beats.
- A player following a recording that loops follows every repeat (new and changed regions).
- Track to follow offers a track wherever it plays, under a looping region's or a looping recording's repeats too.
- Changing the style says which cymbal keeps time now, as changing the variation does.

### Bug fixes

- Fixes the hi-hat staying on in metal's breakdown and thrash after it had been turned on by hand, or given a Pattern,
  in another variation: the breakdown's china and the thrash's crash were turned off for it. The same for the ride
  or the hi-hat wherever a variation keeps time on another cymbal.
- Fixes a ride turned on and then off again leaving the ride's own variation with no cymbal at all (hard rock
  variation 2, rock variation 3, metal variation 5).
- Fixes a change of style leaving the hi-hat off for a ride that no longer played, so the new style had no cymbal.
- Fixes fills that came in late with the backbeat gone, or skipped a beat in their middle: at a middle Fill
  complexity each sixteenth of a fill was left out by chance, the beat it started on too (new and changed regions).
- Fixes flams on every sixteenth note of a fill, which no drummer can play, and grace notes left far from a stroke
  that swung (new and changed regions).
- Fixes a player following a part in sixteenth notes played at one loudness landing on every single sixteenth, and a
  player following a riff played at one loudness skipping its hits between the beats (new and changed regions).
- Fixes the Crash cymbals turned on by hand in metal's thrash or breakdown reading "on" beside a hi-hat that also
  read "on" and was not heard.

### Older projects

- They play the same notes as before: every rhythm player region keeps the rules it was made under, its fills and
  what it follows too, until you change something in it.

### New projects

- New and changed rhythm player regions use this version's rules.

## 0.9.11 (25 October 2026, in testing)

### New features and improvements

- Reforge while the song plays: the song keeps playing from where it is, and the new performance comes in at once,
  so you can try one performance after another and hear each in place. The playhead no longer jumps back to the
  region's start. When the song is stopped, Reforge plays the region from its start, as before (Play the region
  after Reforge).
- Notes that are sounding keep sounding through a change made while the song plays: a tempo change, a Reforge or any
  edit. A held chord or a long bass note goes on with no new attack and no gap; a note the change takes away stops,
  and a note it brings in starts at once if enough of it is left (a tenth of a second), so there is never a blip.
- When the whole song has played to its end (All sections on), it stops there and stays there: Musician Forge says
  "End of song, stopped" and where the song ends (in a 16-bar song, "Bar 17, beat 1"), and Space, or Record, starts
  again from the start of the song. A project saved there opens there. (In 0.9.10 the playhead went back to the
  start at once.) Playing one region through still puts the playhead back at that region's start.
- Adding a tempo, time signature, key or chord change, or an automation point, where one already is asks first, for
  example "There is already a tempo change at bar 5, beat 1 (90 BPM). Replace it?". Yes replaces it (one Control+Z
  brings it back); No, or Escape, brings the Add window back with what you typed still in it. Editing a change in
  place does not ask.
- Every Yes or No question can now be answered No with Escape. Windows cannot close a box that has only Yes and No
  buttons with Escape, so until now each one had to be answered. (The question about recovering a project after a
  crash still has to be answered, since No throws the recovered project away.)
- Importing a big MIDI file shows a progress window while the file is read ("Reading the MIDI file", with the
  percentage), as exporting does, and Escape cancels it ("Import cancelled"; nothing changes). A small file shows
  no window.
- Region settings: a trim is said as "Trimmed" first, and then the Regions list reads the region's line once.
- Play keeps the focus where it is in the Recordings and Chord strips windows, so Space there plays and stops.
- Changing an EQ preset, or turning an EQ band on or off, while the song plays now blends over a twentieth of a
  second (it was a hundredth), and quick changes one after another wait for each other, so arrowing through the
  presets never clicks.
- Looping regions:
  - Recording over part of a looping region's repeats replaces only the bars you recorded, and the repeats carry on
    after the recording as the loop would have played them.
  - Adding a section inside a looping region's repeats keeps the loop playing on both sides of the new section.
    Deleting or shortening a section inside it keeps the music on each side.
  - What carries on sounds exactly like the loop: it stays a rhythm player region when it plays the same notes, and
    where a bass, keys, synth or guitar would follow other chords there, it is written out as notes that sound like
    the loop (Musician Forge says so).
  - Turn into notes on a looping region writes out every repeat you hear, as one longer region that no longer
    loops.
  - A looping drummer that is followed by a louder drummer builds into it in its last repeat, as a drummer playing
    once does (new and changed regions).
- Drummers (new and changed regions):
  - The hi-hat pedal waits where the hand plays an open hi-hat, as a drummer's foot is up then; until now the foot
    landed with the open hi-hat on two and four in funk and pop and cut it off at once. A step you set by hand stays
    and the other sound gives way.
  - The shaker, tambourine, cowbell, claves, congas and bongos are a second player's: they always play, are never
    left out for the drummer's two hands, and play on through the drummer's fills. Pop's own tambourine, which plays
    now and then on sixteenth notes, is now heard.
  - In metal variations 3 and 4, which keep time on the crash, the Ride takes over from the crash as the Hi-hat
    does: "Ride on with eighth notes, crash off". The crash comes back once neither the Hi-hat nor the Ride keeps
    time.
  - A drummer that follows another track plays its own groove in a bar where that track plays nothing, instead of
    a few scattered kicks.
- Bass, keys, synth and guitar (new and changed regions):
  - A player that follows another track plays its own part in a bar where that track plays nothing, instead of two
    or three scattered notes.
  - In meters counted in threes (3/8, 6/8, 9/8 and 12/8), the passing note into a chord change comes an eighth
    before it instead of a sixteenth; where the bass already plays that eighth, its own note there leads into the
    new chord.
  - An arpeggio or picked note that a chord change cuts gives way to the new chord at once: the arpeggio's note,
    on the new chord, starts right at the change instead of leaving a gap until the next note.
  - A hand-made step "as the style plays it" plays the style's own notes at the step's loudness even when the
    part's Loudness is 0 (it played the player's main sound instead: a full chord on the keys).
- The guitar sound pack check says what is wrong in plain words when a download is not right.
- Control+Z and Control+Y work inside every list window: Effects, Automation and its points, Tempo changes, Time
  signature changes, Key changes, the Event list, Recordings, Sections and the Chord track. The list is read again at
  once, on the item it was on (or the nearest one), and a window whose track the undo took away closes and says so.
- Hit detection on a long recording (a player following an audio track) needs about half the memory it did.
- Changing a reverb's Room size while the song plays, by hand or with a preset, lets the reverb that is ringing ring
  out by itself, while the sound that comes next goes into the new room; it used to stop dead.
- A song can be at most 9999 bars long, as the bar boxes already were. Once it is, Add section and Duplicate
  section say so ("The song is already 9999 bars long, the longest a song can be, so no section can be added."), a
  section that would only partly fit says how many bars are left, and no other edit can make the song longer: a take
  in an Automatic section stops at the end of bar 9999. A MIDI file's notes past bar 9999 are left out, and the
  import says how many.
- A region set to "Loop until the next region (or the end of the song)" stops where the song ended when you add a
  section at the end, duplicate one to the end, or make the last section longer: the new bars start empty, and a
  duplicated section sounds like the one it copies. A section added in the middle of the song still leaves the loop
  playing on both sides of it.
- Drummers (new and changed regions): where the hand opens the hi-hat on every stroke (How open set to fully open,
  Intensity 85 and up, the Hi-hat pattern "open on every beat", and hard rock's Big and driving, Half-time stomp and
  Gallop kicks), a Hi-hat pedal that is on now closes the hi-hat on two and four, so you hear the foot: the hi-hat
  there is closed, and the open hi-hats ring on the other strokes. With a half-open hi-hat the foot keeps holding it
  half open, and the Kit pieces line says so ("Hi-hat pedal: on, the foot waits for the half-open hi-hat").
- The Hi-hat pedal's line in Kit pieces names the beats the foot really plays in the region's meter: "the foot on
  two and four" in 4/4, "the foot on two" in 6/8, "the foot on two and three" in 3/4, and so on. In 3/8 the foot now
  plays on the second and third eighths (new and changed regions); in very short bars, such as 2/8, it rests, and
  the line says so.
- A looping region that the next region cuts partway through a repeat now leads into it from the part you hear: a
  drummer builds in the bars just before a louder drummer, and a bass, keys, synth or guitar leads into the next
  region's chord, as a region ending there would (new and changed regions). A recording, or a region with exactly
  the loop's settings, counts as the loop carrying on, so recording over a loop or splitting it never changes the
  bars before.
- A region set to "Loop until the next region" still follows the next region when you delete, cut, move, nudge or
  trim it, and Musician Forge now says where the loop plays to: "Deleted 1 region. Riff now loops to bar 13". Paste,
  Duplicate, Import audio, Quantize, notes added in the Event list, a recording's own window, Region settings and
  tempo and time signature changes say it too, and the Regions list says exactly where a loop stops ("loops 3 times,
  to bar 5 beat 2").
- Split and Join keep what you hear on a looping region: Split in its first pass leaves the loop carrying on after
  the two parts, Split inside its repeats now works, and Join writes the repeats into the joined region as notes
  ("The loop is written out as notes, so it sounds as it did").
- A looping recording on an audio track keeps playing on both sides of a section you add, delete, move, shorten or
  lengthen, in step, and stops where it stopped ("The looping recording is cut into pieces, so it sounds as it
  did"). With a section added at the end it stops where the song ended, a copied section holds what the loop played
  there, and recording over its repeats keeps the rest of the loop going after the take.
- What carries a loop on now plays with the loop's own feel, so it sounds exactly like the loop, and a rhythm player
  region you move, nudge, trim, paste or duplicate, or whose section you move or duplicate, keeps its exact feel,
  even when the tempo changes later where it came from. Reforge still gives it a new performance and a new feel.
- With the playhead at the song's end, the Add windows for notes, chords, tempo, time signature and key changes and
  automation points, and Go to bar, start at the last bar, where what you add is heard.
- Whenever an edit makes the song longer, Musician Forge says the new length, after the edit's own words: "Pasted 1
  region at Bar 17, beat 1. The song is now 18 bars long." This covers Paste, Import audio, Duplicate, Move, Delete
  and Cut (when a loop then plays on), a recording past an Automatic section, Add note, MIDI import, section edits,
  nudges and trims, a longer loop count, and tempo and time signature changes. A MIDI import that makes a section
  longer says which one grew, instead of saying the sections were kept.
- The Octave choice and the Keyboard menu's Octave items say what the A key plays in the layout you are in: "3 (the
  A key plays the scale's root note)" in the Scale layout, "3 (chords in octave 3, bass notes in octave 2)" in Chord
  strips, and "3 (the Drum layout does not use the octave)" on a drum kit, where Z, X and Control+J say so too. At
  octave -2 in Chord strips the number keys play each chord's lowest note, and the words say so.
- Escape on the start screen quits Musician Forge, as Quit does. A held Escape, Escape with the Windows key or
  another key, and Escape in a window opened from the start screen do not.
- Changing a reverb's Decay, Brightness, Pre-delay or Stereo width by hand or with a preset while sound plays now
  glides over a fiftieth of a second, so it never clicks (Pre-delay fades from the old delay to the new one).
  Automation and exports are unchanged.
- Turning a reverb's Decay, or a delay's Feedback or Echo time, down by hand after the music stops lets what is
  ringing fade away instead of stopping dead.
- Pitch correction on a looping recording follows the song's key in every repeat, not only in its first play (new
  and changed recordings).
- If a guitar pack comes down wrong (the wrong file, the wrong size or damaged), it is removed, Musician Forge says
  so in plain words, and it goes straight on to the other pack: "Now downloading FSBS Electric Guitar Distorted 2."

### Bug fixes

- Fixes a looping player region that the next region cuts short leading back into its own first chord in the last
  repeat you hear, instead of into the region that comes next (new and changed regions).
- Fixes Move region closing its window before it said that the bar does not have the beat you typed: the window now
  stays open with what you typed still in it, as the other windows do.
- Fixes Import MIDI file refusing a MIDI file that holds only a chord track ("has no notes to import"): its chords
  now come into the chord track.
- Fixes making the last section shorter under a looping region: the section grew straight back to hold the whole
  loop. It now stays as long as you set it, and the loop stops at its end.
- Fixes duplicating a section that a looping region plays across: the copy's loop played all its repeats from the
  copy's start and made the song longer. The copy now holds what the loop plays in those bars.
- Fixes playing past the end of the song, or of a region played on its own, by up to a few milliseconds: a note
  starting just after the end blipped, and the metronome clicked once more after the last bar.
- Fixes a held note that could keep sounding until Panic after its track was changed between an instrument and a
  drum kit while the note sounded.
- Fixes recordings on audio tracks clicking when playing stopped, jumped or went round the loop, and when a recording
  was moved, removed, muted or made louder while the song played: they now fade in a thousandth of a second or so,
  as they already did at their own edges. Exports are unchanged.
- Fixes a project with a damaged rhythm player setting not opening at all.
- Fixes a damaged project file that reaches millions of bars freezing Musician Forge as it opened: it is refused as
  damaged, and its backup is offered as usual.
- Fixes a length that ends just before a bar line being said a bar short ("ends at bar 9, 7 bars and 4 beats long"
  for 8 bars).
- Fixes a time signature change making the song longer when a looping region's repeats ran past its end: every
  section keeps its number of bars.
- Fixes the song playing on in silence after the section that was looping was made shorter (in Section settings, or
  by Control+Z) while the playhead was past its new end: it goes round to the section's start.
- Fixes a time signature change moving the playhead into another bar: it stays in its bar, at its place there.
- Fixes a save that Windows refused renaming the song after the file it was not saved in, and saying the refusal as
  "[Errno 13]": it now says in words that the project could not be saved there.
- Fixes Stop after recording past the end of an Automatic section saying "beat 4.999".
- Fixes editing a tempo change that a MIDI import put between beats (bar 2, beat 2.5): the Beat box showed beat 2,
  and changing only the tempo moved the change or refused it. The box now takes decimals.
- Fixes Rename track closing its window when the name was empty: it stays open with what you typed.
- Fixes Control+Z after Delete track (or Control+Y after undoing New track) leaving another track selected: the
  track that comes back is selected.
- Fixes the keyboard's description in the Scale and Chord strips layouts naming the wrong note for the A key.
- Fixes Move region, with the bar and beat left as shown, moving a region that starts between beats onto the beat.
- Fixes deleting a tempo, time signature or key change landing on the change before it: it lands on the next one,
  as every other list does.
- Fixes Speak note names saying a chord strip of your own without its bass note ("A minor" for "A minor with E in
  the bass").
- Fixes the Hi-hat pedal's Step pattern showing an empty bar when the pedal was turned on in rock, metal or a drum
  machine, though it plays the foot on two and four; setting its steps as shown silenced the foot.
- Fixes importing a MIDI file from programs that start a repeated note before ending the one before it: the
  repeated notes came in as short blips.
- Fixes a track you named "Chord track" coming back from Musician Forge's own MIDI file as chords instead of as its
  notes.
- Fixes a failed export (a full disk, or the old file open in another program) leaving a temporary file beside it.
- Fixes a guitar pack download that is the wrong file being downloaded whole, three times, before it was refused: it
  now stops as soon as its size shows it is wrong, and a full disk is said in words.
- Fixes some kinds of damage in a downloaded guitar pack stopping its unpacking with a program error instead of
  saying that the download is damaged.
- Fixes the Windows voice (when no screen reader is running) reading text that starts with "<" as markup.
- Fixes New player region (P) at the song's end saying "Something went wrong" when nothing was empty there: it now
  says "There is no empty stretch at the end of the song. Add a section first."
- Fixes a rhythm player region joined after a note region losing all its music: it comes in as notes, as heard.
- Fixes a looping region's last bars before a section added after it changing (a pad's C chord turned into an F
  chord), and a section added or deleted exactly where a region cuts a loop letting the loop play into the new bars.
- Fixes the note right where the next region cuts a loop still sounding a few milliseconds early (a doubled kick),
  and a loop cut by the song's end ringing on past it (new and changed regions).
- Fixes recording a take exactly where a looping recording had been cut into pieces turning the take into a loop
  that played to the end of the song.
- Fixes pitch correction on a recording trimmed at its start changing key too early, by as much as was trimmed (new
  and changed recordings).
- Fixes a drummer's Step pattern view showing the kick's loudness differently from what is heard after a fill or
  with the Crash off, and setting steps as shown adding notes that were not heard (Latin jazz's snare, metal's disco
  hi-hat, the hi-hat's silent closing notes with eighth swing) (new and changed regions).
- Fixes the Hi-hat pedal's Loudness making the hi-hat build's silent closing notes audible, and a drummer playing
  with three feet when both kicks and the hi-hat foot were set on one step by hand (new and changed regions).
- Fixes a click while playing when a note ends quickly through a distortion or an EQ (Fuzz, Dubstep growl, an EQ
  into a distortion, a low cut or bass boost): they now keep working a quarter of a second after the sound stops, so
  what they still hold fades away instead of being cut off, and nothing comes back at the next note. Exports are
  unchanged by this.
- Fixes automation that turns a reverb's Decay or a delay's Feedback down after the music stops cutting the tail off
  and bringing it back faintly at the next note, while playing and in exports: the tail now rings out with the new
  setting.
- Fixes a reverb's Pre-delay changed while its track was resting leaving a faint early copy of the next note.
- Fixes a guitar pack's news being lost when other words were said within two seconds: it is always said now.
- Fixes a damaged guitar pack download, or one offered at the wrong size, being said as "could not be downloaded".
- Fixes a held Enter or Delete on the start screen's Recent projects list acting more than once.
- Fixes the longer Octave and Layout words being cut off on screen until the window was laid out again.
- Fixes Region settings losing the loop count's words, or saying an out-of-date place, when a trim and a new loop
  count were made with one OK.
- Fixes Undo after changing a player's part or piece setting saying a program name ("Undo part root_only").
- Fixes a damaged setting in a project file that could make a rhythm player region freeze Musician Forge.
- Fixes the Drum layout's words naming a note for the A key, though the octave does not change what it plays, and
  Chord strips at octave -2 naming bass notes in an octave that does not exist.
- Fixes Join making a muted part play, or a part you heard go quiet, when the regions were not all muted or all
  unmuted (the joined region took the first one's setting). Join now changes nothing and says why: "Riff 2 is muted
  and Riff 1 is not. Mute or unmute them so they match, then join."
- Fixes lines said twice: Space on an automation lane and its Turn lane on or off button, OK in an automation
  lane's Add and Edit point windows, OK in the Chord track's Add and Edit windows, OK in Chord strips' Change
  chord window, and the Effects window's Turn on or off button. The line you are on is read once, with its new
  words.
- Fixes an effect's settings, its automation points and the number boxes saying "1 seconds" and
  "1 milliseconds": they say "1 second" and "1 millisecond".
- Fixes a new recording or imported file sounding very slightly different once the project was saved and opened
  again (with pitch correction, at times enough to hear): it now plays exactly as it is saved.
- Fixes adding, deleting, copying or moving a section in the middle of automation putting points with long decimals
  into a lane that keeps whole numbers (a volume of 36.031447): the points it adds keep to the lane's own steps, as
  points set by hand do.
- Fixes Duplicate section, when a recording rang on past the section's end, letting a loop that plays to the end of
  the song play on into the copy's extra bar: it stops where the copy ends.
- Fixes a looping recording cut into pieces by a section edit skipping a sliver of sound where its pieces meet (up
  to a 960th of a beat, a tiny stutter at slow tempos).
- Fixes long songs getting slow: a player region of thousands of bars, or a recording looping through them, is
  worked out many times faster (a 9999-bar bass region in about 2 seconds instead of 40). What they play is
  unchanged.

### Older projects

- They open, play and export exactly as before, with one exception: an export whose automation turns a reverb's
  Decay or a delay's Feedback down after the music stops now lets the tail ring out instead of cutting it (above).
- This version's changes to the players come to a region once you change something in it. The new ways of looping,
  Split, Join and keeping a region's feel apply to edits you make from now on, and a recording keeps its pitch
  correction timing until you edit it.
- A project longer than 9999 bars, which only a damaged file can be, is refused when it opens, and its backup is
  offered.

### New projects

- New and changed rhythm player regions use this version's rules, and new and changed recordings this
  version's pitch correction timing.

## 0.9.10 (25 October 2026, in testing)

### New features and improvements

- A kick under every crash: in every drummer, where the region starts and after every fill, the kick (bass drum)
  lands with the crash cymbal, as a drummer's foot does, even when the Kick piece is turned off (new and changed
  regions). It follows the Crash's When setting (a crash moved to the sections or every few bars brings its kick
  along; Never means none), and a kick you set softly by hand on that beat keeps the loudness you gave it.
- A player following a strummed guitar now hears each strum as one hit, where its first string is, instead of six
  hits a few ticks apart: the bass, keys, synth, pad and the drummer's kick lock to the strum, on the beat (new and
  changed regions).
- When the whole song has played to its end (All sections on), the playhead goes back to the start of the song
  and Musician Forge says so ("End of song, stopped. Bar 1, start of Section 1"), so Space plays it again. Playing
  one region through puts the playhead back at that region's start.
- Changing an EQ preset, or turning an EQ band on or off, while the song plays blends from the old sound to the new
  one over a hundredth of a second instead of jumping.

### Bug fixes

- Fixes the playhead stopping on the very last tick of the song, so that Space played that one tick and said "End of
  song" again, and a project saved there opened at "beat 4.999".
- Fixes Duplicate on a looping region putting the copy inside the region's own repeats, so the region played once
  and the Regions list said it still looped: the copy goes after the repeats.
- Fixes Move region accepting a beat the bar does not have ("bar 1, beat 9" quietly became bar 3): it is refused
  with a message, as a chord change is.
- Fixes adding an automation point at the exact moment of an existing point replacing it without a word: it now
  says "Replaced the point that was there".
- Fixes the pushed pad (synth pad and keys, variation 4) being cut to a sixteenth when the chord track changed to
  that very chord on the last sixteenth of the bar (new and changed regions).
- Fixes hit detection missing most of the hits in a recording that sits off centre (an interface with a DC offset):
  the offset is taken out first.

- Fixes the automation point window closing before it said why a point could not be moved (onto another point, or
  past the lane's limit): the window now stays open with what you typed still in it, like Region settings, so you
  can put the place right.
- Fixes editing a tempo, time signature, key or chord change and moving it onto the bar (and beat) of another one,
  which quietly took that one's place, so a change was lost: the move is refused with a message, and the window
  stays open with what you typed still in it.

### Older projects

- They play the same notes as before; the kick under the crash comes to a region once you change something in it.

### New projects

- New and changed rhythm player regions use this version's rules.

## 0.9.9 (25 October 2026, in testing)

### New features and improvements

- Changing a drummer's style or variation keeps one hand on one cymbal: if the Ride and the Hi-hat would both keep
  time in the new style, the one that kept time before goes on doing it and the other turns off for it ("Hi-hat
  off"), as turning a piece on does. One Control+Z brings back the style as it was.
- A drum piece that is on always plays: turning on a piece the variation's groove has none of (the hi-hat in jazz,
  the snare in house, say) gives it the first of its patterns, eighth notes on the hi-hat, so the jazz Hi-hat turned
  on keeps time and turns the Ride off. The Kit pieces list no longer says "not in this groove"; a piece that is off
  just says "off" (new and changed regions; older projects play as before until you change them).
- Where a metal groove keeps time on the crash (variations 3 and 4), turning the Hi-hat on takes over: the crash's
  groove goes off ("Hi-hat on with eighth notes, crash off"; its line reads "Crash cymbals: off, the hi-hat keeps
  time") and comes back when the Hi-hat is turned off again. The crash where a section starts and after fills stays.
- Every drummer crashes where the region starts and after every fill, jazz and the hand percussion styles too, and
  after fills whatever the Crash's When setting is, unless it is Never. The Crash toggle turns only the groove's own
  crashes on and off (new and changed regions).
- A piece you turn on whose hand-made steps are all silent plays again, a pattern given to a piece that had nothing
  to play gives way to the new groove when you change the style or variation, the pattern given is one your kit has
  the sounds for, and a Pattern that has nothing in it for a piece turns the piece off. The Pattern list no longer
  offers "None in the groove": to take a piece out of the groove, turn it off.
- Two new chord types, minor major seven (mMaj7) and augmented major seven (maj7#5), in the chord windows and the
  chord strips. Chord progressions with sevenths now use the key's own seventh, so harmonic minor, melodic minor,
  Phrygian dominant and Hungarian minor progressions stay in the key (C harmonic minor starts on C minor major
  seven). Working out chords from notes is unchanged.
- A MIDI export with more than one drum track puts each on channel 10 of its own MIDI port, so each keeps its own
  kit, volume, pan and automation.

### Bug fixes

- Fixes older projects (saved before 0.9.8) where the open hi-hat's loudness in Track settings differed from the
  closed hi-hat's: the open hi-hats played at the hi-hat's loudness instead of their own. It is kept now, until you
  change the kit's loudness in Track settings.
- Fixes older projects whose closed and open hi-hats had hand-made steps of different lengths (3 bars and 2 bars,
  say): the open hi-hat drifted out of step after a few bars.
- Fixes older projects with the closed hi-hat turned off but holding hand-made steps: they started to play under an
  open hi-hat that was on.
- Fixes older projects with "foot only" and the closed hi-hat's Pattern set to None: the foot on two and four went
  silent.
- Fixes a project saved by a newer Musician Forge being lost: after opening its backup instead, the second save
  wrote over it in the .bak file. A backup saved by a newer version is never written over now.
- Fixes a take being lost, or going into the next project, when New or Open stopped a recording: the program
  stopped waiting for the take before it arrived.
- Fixes a crash cymbal you turned off yourself coming back on when the Hi-hat was turned off, and a style or
  variation change into a groove that keeps time on the crash leaving the hi-hat and the crash both playing.
- Fixes moving or duplicating a song section before the first chord change: it played the chord where it landed
  instead of its own.
- Fixes chord progressions in Hungarian Minor putting chords with notes outside the key on the chord track.
- Fixes editing an automation point's value moving it onto the point next to it, which was lost; moving a point
  onto another is now refused with a message.
- Fixes effect automation stopping after the sound engine recovered from a glitch.
- Fixes a WAV file with a damaged sample rate using up all the memory or failing with "Something went wrong"; it is
  refused with a plain message.
- Fixes long delay echoes with high feedback being cut off while still heard.
- Fixes the reverb's pre-delay, turned up while playing, bringing back a moment of old audio.
- Fixes an audio export reading the project's live keys for pitch correction while it ran, so a key changed during
  the export, or closing the program, could reach the exported file.

## 0.9.8 (24 October 2026, in testing)

### New features and improvements

- Every drummer's kit has one Hi-hat piece, for the hand: its closed and open sounds together (How open the hi-hat
  is sets which). The separate Open hi-hat piece and its toggle are gone.
- A new Hi-hat pedal piece, for the foot, with its own on and off, which no other piece changes. It plays by itself
  on the jazz, funk and pop drummers (jazz has the foot in its grooves; funk and pop keep a quiet foot on two and
  four) and is off on rock, hard rock, metal and the drum machines until you turn it on. Its Pattern list has the
  foot on two and four, on every beat, and on one and three. In the drum layout, the G key is now called the hi-hat
  pedal (it was the pedal hi-hat).
- On the rock, hard rock, metal, jazz, funk and pop drummers the Ride and the Hi-hat take turns as two plain
  toggles: turning the Ride on (Space, Play this piece, a Pattern or steps) turns the Hi-hat off ("Ride on, hi-hat
  off"), turning the Hi-hat on turns the Ride off ("Hi-hat on, ride off"), and turning the one that took over off
  again brings the other back, so something keeps time ("Ride off, hi-hat on"). A piece you turned off yourself
  stays off. The check box itself changes, and the Kit pieces list says why a piece is off ("Hi-hat: off, the ride
  keeps time"). "Foot only" is gone. Each change is one undo step.
- On those drummers the Ride's window and the Hi-hat's window each have the other's Play check box too, right under
  Play this piece.
- The Hi-hat's Pattern list has three open patterns (open on the and of every beat, on the and of four, on every
  beat), and a variation's hi-hat pattern now brings that variation's open hi-hat with it.
- In the Kit pieces list a piece that is off says why ("Ride: off, the hi-hat keeps time"), not which pattern it
  would play.
- A bass, keys, synth or guitar region that loops leads back into its own first chord at the end of every repeat,
  and only the last repeat leads into the chord that comes after it.
- Projects saved by older versions are brought up to date as they open, one version at a time. Nothing is written
  to the file until you save, and then the file as it was is kept as the .bak. A project saved by a newer Musician
  Forge is not opened: a plain message says to update Musician Forge first, and that the file was not changed.

### Bug fixes

- Fixes a hand-made open hi-hat in a trap drummer's Kit pieces being swallowed by the hi-hat roll on the same steps
  (new and changed regions).
- Fixes a chord change that is not on a sixteenth (beat 1.21, say) making the bass, keys, synth and guitar play a
  blip and then nothing for the rest of the bar: the old chord holds to the next sixteenth and the new one is
  struck there, and a drummer following the chord track kicks there too (new and changed regions).
- Fixes the last bar of a rhythm player region not seeing the chord that comes right after the region: a bass run
  led to the wrong chord, a passing note into it never came, and a pad that pushes the next chord in early pushed
  the old one (new and changed regions).
- Fixes the Kit pieces list working out a piece's new state on its own, so what it said could differ from what
  played: it now reads every piece back after each change.
- Fixes the screen reader being cut off after Back to the pattern, and after Play this piece or a Pattern in a
  piece's window turned the ride or the hi-hat off or back on.
- Fixes editing several rhythm player regions at once putting every change into one undo step: each change is its
  own step again, and still covers every region you chose.
- Fixes a project saved by a newer Musician Forge being lost when you opened its backup instead and saved: the
  newer file is now kept as the backup.
- Fixes Region settings closing when the song refuses a trim (an end that would overlap the next region, say): the
  same window comes back with the bars you typed still in it. A trim that works is read from the Regions list
  once, not said as well.
- Fixes Space (and Select or unselect the track) in Export audio's Tracks to export being said over the list's own
  reading of the track: only the count is added after it, as in the event list.
- Fixes the Mute and Solo check boxes, and the start screen's Open and Remove from list buttons, sending the focus
  on by themselves, unannounced, when they are dimmed under it (Control+Z taking back the only track; Open on a
  recent project whose file has gone): the focus goes to the Tracks list, or to New project, first.
- Fixes a hand-made step for a bass, keys, synth or guitar part (the chord, the root, a power chord) held across a
  chord change going quiet, or ringing the old chord, for the rest of the bar: it is struck again on the new chord
  (new and changed regions).
- Fixes the fills of the bass, keys, synth and guitar: a bass fill is a run that walks up or down the scale into
  the coming chord's root, ending a half step from it (it was a jitter of notes around it); a synth or keys
  arpeggio in sixteenths no longer fills with eighths, leaving a hole; a picked guitar part fills with picked
  notes and a strummed one with fast strums, not with power chords (new and changed regions).
- Fixes a looping rhythm player region that starts before the first chord change not leading back into the key's
  own chord (new and changed regions).
- Fixes Add section, Delete section, Duplicate section and a section's length change putting a chord change into
  the chord track that only repeats the chord already playing ("G major at bar 5, G major at bar 9").
- Fixes a chord change or an automation point accepted at bar 0: the project could not be opened again, or the
  point was dropped without a word. Both are refused with a message.
- Fixes a guitar pack download being installed without checking that the file inside is the expected SoundFont:
  its size and check sum are checked first, and a wrong download is removed and tried again at the next start.

### Older projects

- They play the same notes as before, to the note and to the loudness (checked note for note against 0.9.7 over
  hundreds of drummer regions with every hi-hat setting of before): a region's Closed hi-hat and Open hi-hat
  become its Hi-hat and Hi-hat pedal with the same rhythms (a Closed hi-hat at "foot only" opens as Hi-hat off for
  the ride and the pedal on; an Open hi-hat that played keeps its sound in the Hi-hat, its own loudness included; a
  ride that was off for the hi-hats stays off), and a track's kit-piece loudness for the Closed hi-hat goes to the
  Hi-hat and the pedal both. The one thing not carried over is a Track settings loudness set for the Open hi-hat
  (the Hi-hat's covers its open notes now). Every rhythm player region keeps the rules it was made under until
  you change something in it.
- The Hi-hat pedal does not start playing in an older funk or pop region: only new regions, and regions you change,
  get the quiet foot.

### New projects

- New and changed rhythm player regions use this version's rules, with the musical fixes above.

## 0.9.7 (23 October 2026, in testing)

### New features and improvements

- New track (Control+T, or the New track button) opens a list of the kinds of track: Instrument, Audio, Import file
  and Rhythm player. Enter, a double-click or Choose picks one, and Escape adds nothing. Import file always puts the
  file on a new track, and is now the place to import from: the two Import items left the File menu (Control+Shift+I
  still works). Rhythm player always makes a new track. The separate New audio track and New rhythm player buttons
  are gone from the Track group (Control+U and Control+Shift+R still work).
- A new project starts with no tracks: the New track list opens as soon as the project window shows, so the first
  track is the kind you choose.
- A drummer track's Track settings has a loudness slider for each of the ten kit pieces (kick, snare, ride, hi-hats
  and the rest): 50 as the drummer plays it, 100 the loudest, 0 silent. It is the kit's mix for every region on the
  track, fills included.
- On the rock, hard rock, metal, jazz, funk and pop drummers, the ride and the hi-hats take turns, as one hand keeps
  time on one cymbal: turning the ride on moves the hand from the hi-hats, and the hi-hat's foot pedal keeps playing
  ("Closed hi-hat: foot only"), except on metal and hard rock, where the hi-hats are simply off under the ride. A
  ride with nothing of its own to play takes over the hi-hat's rhythm. Turning a hi-hat on turns the ride off;
  turning one off again brings the other back.
- Setting steps for a kit piece you turned off turns it on.
- The start screen has Open and Remove from list buttons for the Recent projects list.
- The Edit group has Select or unselect and Select all buttons, for the Tracks or Regions list you were in last.
- F2 in the Regions list renames the region; the Track menu item is now Rename track or region.
- Each track's reverb and chorus now follow its volume, pan, fades and effects, so a track turned down is quieter in
  the reverb too.
- When only the Microsoft Store's Python is found, or no suitable Python at all, Install or Update offers to install
  Python 3.14 from python.org for you (press Y), for your Windows user only, with no administrator rights.
- Install or Update uses Python 3.12 to 3.14 (Python 3.15 has no build of the window toolkit yet), says to choose
  Extract All when it is run from inside the zip, and Start says when the last install did not finish.
- What Musician Forge says after you press a button now waits until the screen reader has read the button, and check
  boxes no longer repeat their own state; the shortcuts still say it.
- Messages are also shown on NVDA's braille display.
- The release notes say, for every version, what changed for older projects and what applies to new ones.

### Bug fixes

- Fixes Enter doing nothing in the Kit pieces list of every drummer, and in the tempo, time signature and key
  changes, Event list, Recordings, Sections, Chord track, Effects and Automation lists.
- Fixes the screen reader being cut off right after pressing a button or check box, such as Metronome.
- Fixes messages being lost when a window opens or closes or a list is filled again (opening a project, missing
  recordings, a new project, saving on close, recovery, imports), and double speech in the Event list, Effects,
  Recordings, the Step pattern and Kit pieces.
- Fixes the focus jumping when a button dims itself, Yes and No questions belonging to the wrong window, and errors
  and export results being said and then shown in a box: the box alone says them.
- Fixes a track's volume, pan, fades and effects not reaching the reverb and chorus: a silent track's reverb could
  still be heard.
- Fixes exports starting about a tenth of a second too loud, and a click when an EQ band turned on or off.
- Fixes recordings drifting after the microphone briefly dropped out.
- Fixes a stutter when previewing a guitar pack while playing or choosing a drum kit for the first time.
- Fixes automation not moving when sections are added, deleted, moved, copied or resized.
- Fixes Delete removing the wrong regions after another edit.
- Fixes notes lost or recorded on the wrong track when a track was added, moved or duplicated while recording.
- Fixes a take wiping a whole section's rhythm player and unmuting muted bars: it covers only the bars recorded and
  says when it replaced a rhythm player.
- Fixes the playhead jumping back when recording was stopped during the count-in.
- Fixes undo steps mixing during a looping take, edits that change nothing adding an undo step, and importing audio
  onto a new track taking two undo steps.
- Fixes a stuck note after opening a menu while holding a key, and held Space, R, Enter, Escape and B toggling again
  and again.
- Fixes Status not following the Keyboard menu and losing your reading place when it updates.
- Fixes tracks and regions being read twice when typing their number.
- Fixes Alt+Enter and other modified keys on a list running the plain key's action.
- Fixes F2 in the Regions list renaming the track.
- Fixes edit windows losing what you typed when they reopen after a mistake.
- Fixes F6 from Customize chord strips going to the wrong place, and two quick F6 presses saying an area passed by.
- Fixes Quantize leaving out notes near the end of a bar, especially in odd meters such as 7/8.
- Fixes a loop of three or more rhythm players following one another stopping playback and export.
- Fixes crash recovery offering a project you chose not to save, and copied recordings being lost in a new project.
- Fixes MIDI export losing the exact key of a late key change, letters such as curly apostrophes in names, and
  sharing channels between more than 15 tracks.
- Fixes a damaged project with an impossible number not offering its backup.
- Fixes rhythm player regions in new projects or changed in this version: keys and synth chords missing their third
  or seventh, held chords and long notes ringing through a chord change, voicings changing on every note, wrong jazz
  shells, added notes outside the key, guitar chords missing notes, bass notes below the bass, approach notes leading
  to the wrong chord, figures losing notes in 6/8, 12/8 and 7/8, fills starting off the beat in odd meters, the
  hi-hat build over the ride, closed and open hi-hat together, a region that starts or ends partway through a bar.
- Fixes Ember's rolled chords sounding high notes first, and a player following another hearing every note of a
  rolled chord as a hit.
- Fixes the musical keyboard's arpeggiator drifting off the downbeat in odd meters.
- Fixes the installer picking Python 3.15, 3.10 or 3.11, failing for Windows user names with accented letters, Start
  doing nothing after an unfinished install, and some failures reported as success.
- Fixes the rock, hard rock, metal, jazz, funk and pop drummers keeping the ride and the hi-hats going through a
  fill, which took three hands: from the fill's first note to the end of the bar both hands are on the drums, and the
  kick and the hi-hat's foot keep going. A hi-hat build into a louder region stops where a fill starts too.
- Fixes "1 tracks", and the export's distortion warning not telling apart tracks with the same name.

### Older projects

- They play the same notes as before (rhythm player regions keep their old rules until something in the region is
  changed), except in a drummer's fills, where the ride and the hi-hats now stop for the fill.
- Each track's reverb and chorus now follow its volume, so tracks below full volume sound a little drier than before.
- Their drummer tracks get the kit-piece loudness sliders at 50, so nothing changes until you move one; a region that
  set a piece's own loudness keeps it, shown in that piece's window.
- The ride and the hi-hats take turns when you turn one of them on; nothing changes until you do.
- The project file no longer carries a "features" setting written by test builds; it opens as before.

### New projects

- They start with no tracks, and the New track list opens at once.
- New and changed rhythm player regions use this version's rules, with the musical fixes above.

## 0.9.6 (21 October 2026, in testing)

### New features and improvements

- Fill amount now places fills on a steady count of bars, the same for every rhythm player: from 1, every 8th bar;
  from 40, every 4th bar (50 in an 8-bar section fills bars 4 and 8); from 70, every 2nd bar; 100, every bar.
- Fill complexity sets how big each fill is, from a short pickup to a whole bar; Reforge changes the fills' shapes,
  never where they come.
- The acoustic drummers (rock, hard rock, metal, jazz, funk, pop), the hand percussion, the bass, the keys and the
  guitar play with a human feel: a few milliseconds off the grid, straight or swung, with a pocket of their own, such
  as a rock backbeat sitting a little behind the beat. Each Reforge has its own feel.
- When an acoustic drummer rides the crash (a crash on every beat or in eighth notes), the ride and the hi-hat
  played by hand stop, as a real drummer's one hand moves to the crash.
- The drum machines (dubstep, house, trap) and the synth stay exactly on the grid, as machines play.
- A kit piece the variation's groove doesn't use is now off by itself, so the Kit pieces list says what really plays
  (in a rock groove: the ride, crash, toms and congas say "off"). Choosing a pattern or making steps for it turns it
  on, and turning a piece on or off yourself is kept with the project.
- Off takes a piece out of the groove only: fills always use the whole kit, and the crash where a section starts
  follows its When setting.
- The hi-hat plays sixteenth notes at any tempo again, disco sixteenths included (0.9.5 held a drummer's hi-hat to
  eighth notes above 140 beats a minute). The ride still plays eighth notes above 120.
- The Guide for Testers is now a Markdown file (Guide for Testers.md), like the other documents on GitHub, and every
  test is a numbered step with a heading, saying what to check and what to expect; a screen reader moves from step
  to step by heading.
- The Read Me is now README.md, so GitHub shows it on Musician Forge's page: a heading for each section, the piano
  keys in a table, and links to the Guide for Testers, the Credits, the release notes and the License. The words are
  the same. Help, Quick start guide reads it as plain text, as before.
- The Transport, Track, Edit, Region and Song groups are back as buttons in the main window, as they were in 0.9.4,
  before the Menus group. Their commands left the menus, so nothing is in two places, and their shortcuts work
  everywhere. File and Settings stay in the menus; the Edit menu, now empty, is gone.

### Bug fixes

- Fixes Fill amount being a chance, so fills came in different bars from one performance to the next.
- Fixes rhythm player performances sounding rigid, every note exactly on the grid.
- Fixes an acoustic drummer playing the ride or hi-hat between the hits of a crash it was riding.
- Fixes the Menus group's menus reading each item and its shortcut with no pause: there is a comma between them now.
- Fixes a half-open hi-hat that could, very rarely at fast tempos with the human feel, ring open: the foot that
  closes it could land a moment before it.
- Fixes exporting tracks on their own from a song with one track to a zip file saying "1 WAV files, one for each
  track".
- Fixes the Kit pieces list saying a piece was on when the groove gave it nothing to play.
- Fixes Latin jazz (jazz variation 4), which has no snare, still playing the style's soft snare ghost notes.

### Older projects

- Rhythm player regions made or changed since 0.9.4 place their fills on the steady count of bars, so a fill may come
  in a different bar than before.
- Those regions also play with the human feel, and an acoustic drummer riding the crash stops the ride and the hi-hat
  played by hand.
- In those regions, a kit piece the groove doesn't use is now off, unless a pattern or steps were made for it; a
  piece turned off by hand stays off.
- A drummer's hi-hat in those regions plays sixteenth notes above 140 beats a minute again.
- Rhythm player regions from before 0.9.4 that were never changed still play as they did: on the grid, with their old
  fills.

### New projects

- New rhythm player regions play with the human feel and with fills on a steady count of bars, and only the kit
  pieces their groove uses are on.

## 0.9.5 (21 October 2026, in testing)

### New features and improvements

- Every command now lives in the menus (File, Edit, Region, Track, Transport, Song, Keyboard, Options and Help),
  replacing the separate groups of buttons, for a cleaner and more consistent window. The Menus group's buttons
  still let Tab reach every menu.
- The Keyboard menu includes every musical keyboard setting as a submenu, with the current choice checked: Layout,
  Scale, Octave, Velocity, and the Arpeggiator's pattern, speed and octave range. The Keyboard controls area remains
  for quick changes while playing.
- Reforge picks each new performance at random from a near endless number, so fills, ghost notes, accents and
  voicings come out new every time.
- Reforge says only "Regenerated performance", including when several regions are reforged together.
- Undo and Redo step back and forth through each Reforge, one performance at a time.
- Each drum kit piece plays only its own sounds, in every kit and style; the hi-hat can no longer be moved onto the
  ride or crash.
- Above 120 beats a minute the ride plays eighth notes instead of runs of sixteenth notes, and sixteenth-note ride
  patterns leave its Pattern list.
- Above 140 beats a minute, a live drummer's hi-hat (rock, hard rock, metal, jazz, funk and pop) does the same.
  Drum machine styles keep their fast hi-hats.
- Export audio can fade out at the end of the song, over 5 to 30 seconds (10 to start). It is remembered, and
  tracks exported on their own all get the same fade, so they line up.
- When an export distorts, Musician Forge says where (bars and sections), by how many decibels, which tracks are
  loudest there, and the volume each would need.
- Audio exports say how far they have got, every 10 percent.

### Bug fixes

- Reforge now regenerates the way it was supposed to, instead of counting up through 9,999 numbered performances.
- Fixes a slight pop at the start of audio recordings when the microphone starts.
- Fixes an issue where the explanation in the Chord strips window was too wide for the window.
- Fixes a test that failed only on Windows (the program itself was not affected).
- The Linux testing setup now catches these Windows-only problems before a Windows test run.

### Older projects

- A closed hi-hat that played its rhythm on the ride, the ride bell or the crash plays on the hi-hat again.
- In rhythm player regions made or changed since 0.9.4, the ride plays eighth notes above 120 beats a minute, and a
  live drummer's hi-hat above 140. A sixteenth-note ride pattern already chosen stays, and says "eighth notes above
  120 beats a minute".
- Rhythm player regions from before 0.9.4 that were never changed keep playing as they did.
- Each rhythm player region keeps its performance, so it plays the same until it is reforged.

### New projects

- Everything above applies.

## 0.9.4 (9 October 2026, in testing)

### New features and improvements

- Export tracks on their own: every track you can hear, or only the tracks you choose, each as its own WAV file.
- MIDI export works with other programs: General MIDI instruments, a silent chord track, and the song's tempos, time
  signatures, keys and section markers. MIDI import reads all of these back.
- Rhythm players: Complexity sliders for each kit piece and part, Fill amount and Fill complexity for every player,
  Loudness sliders, softer drums, a Ghost note loudness slider, and more variety on Reforge.
- The hi-hat builds over the last two bars into a louder drummer region.
- Edit several rhythm player regions at once.
- Rhythm players play in every time signature, eighth swing plays in triplets, and Swing feel chooses eighth or
  sixteenth notes.
- Intensity now changes only how hard a player plays; Complexity changes how busy.
- A drummer plays with two hands: no more than two hand sounds at once in the live drummer styles.
- Your own chord strips (Control+Shift+J).
- Time signature changes keep each section's bars, and everything stays in its bar.
- New rhythm player region: P in the Regions list fills an empty part of a section.
- Quantize chooses the region you are on, the selected track or all tracks; Space selects notes in the event list;
  every key of a list inside a window also has a button.
- Nudge and trim regions from the keyboard.
- A project opens where you saved it; Enter opens a recent project; Browse projects; a shorter window title.
- The sound follows headphones plugged in or out.
- The crash-recovery copy is kept up to date a few seconds after every change.
- Duplicating a section puts the copy at the end of the song.
- A Menus group and a Settings group you can Tab to, and an Import file button.
- Go to start and rewinding stay in the section you are in.
- Remove Musician Forge, which never touches your projects.
- Only one Musician Forge runs at a time; windows bigger than the screen scroll; the rhythm player editor fits the
  screen.
- Musician Forge is free software under the MIT License.

### Bug fixes

- Fixes Kit pieces changes not being heard until some other change was made.
- Fixes Ghost note loudness other than 50 making the rhythm player windows say "Something went wrong".
- Fixes the event list moving your selection onto other notes, so Delete could remove notes you had not selected.
- Fixes half-open hi-hats ringing wide open with eighth-note swing.
- Fixes cymbals a kit lacks being silent: they now play on the nearest cymbal the kit has.
- Fixes Close project, then Yes, not always saving.
- Fixes Delete in selection mode deleting only the track you were on; regions now always ask first.
- Fixes a pop when the microphone starts.
- Fixes drum kits listed among other instrument families.
- Fixes Reforge on several regions playing the last region instead of the one in the editor.
- Fixes going silent without a word when switching to headphones failed.
- Fixes a half-made zip file left behind when a track export failed.
- Fixes the help naming Insert (screen readers keep it for themselves) instead of Alt+A.
- Fixes unsaved changes being lost when Windows shuts down or signs out.
- Fixes the distortion warning suggesting the master volume, which exports do not use.
- Fixes "(unsaved changes)" being read in the title every time a window closed.

### Older projects

- Rhythm player regions from earlier versions keep their sound (louder drums, fills only at the ends of phrases)
  until something in the region is changed, Reforge included; then they follow the new rules.
- Intensity now changes only how hard their players play, so they keep their grooves with slightly different details.
- Their rhythm players also play in the song's time signature instead of 4/4 cut short, eighth swing from 30 plays in
  triplets, and live drummers play with two hands.
- A kit piece's old complexity and loudness become the nearest Complexity and Loudness on the new 0 to 100 sliders.
- Each style keeps its own swing feel, so swing sounds as before.
- A cymbal the kit lacks, which was silent, now plays on the nearest cymbal the kit has.
- A song that chose one of the extra copies of a drum kit still plays it.
- They open at the start of the song until they are saved in this version; after that they open where they were
  saved.

### New projects

- New rhythm player regions play by the new rules: softer drums, fills set by Fill amount, a hi-hat build into a
  louder region, and more variety on Reforge.
- Each kit piece and part starts with Complexity and Loudness at 50, as the style plays it.
- Each style starts on its own swing feel.
- The chord strips play the key's chords until you change them.

## 0.9.3 (9 October 2026, in testing)

### New features and improvements

- Run Tests says how far it is and stops a test that is stuck, so the run goes on.
- Check Accessibility measures every window against the screen.
- The project window fits the screen and scrolls, and long notes in every window wrap.
- The public beta: the main branch for users, with the Guide for Testers; testers email Musician Forge's log.

### Bug fixes

- Fixes a take being lost when the window was closed, or a new project opened, while recording.
- Fixes Control+Z during a looping take also taking back the change made before the take.
- Fixes chord strips played legato cutting off shared notes.
- Fixes the event list and region windows changing the wrong note or region when opened during a take.
- Fixes a note struck again before it ended being cut short.
- Fixes an effect staying silent or noisy after something impossible was fed into it.
- Fixes pitch correction on a very short recording stopping later changes from being heard.
- Fixes quantize moving notes past the bar line with grids that do not divide the bar.
- Fixes windows closing on a mistyped number and losing what was typed.
- Fixes moving a tempo, time signature or key change to a beat its bar lacks deleting it.
- Fixes hand-made steps past the 64th being dropped in long bars.
- Fixes opening a damaged project's backup putting the wrong name in Recent projects.
- Fixes saving failing while OneDrive or an antivirus program held the file.
- Fixes settings from a newer version, or edited by hand, stopping Musician Forge from starting.
- Fixes errors nothing else caught being silent.
- Fixes stray asterisks in What's new being read as "star".
- Fixes the Windows voice speaking over itself without a screen reader.

### Older projects

- They open and play as before, with the bug fixes above.
- A project with damaged rhythm player settings plays them as an ordinary region instead of stopping the song.

### New projects

- Everything above applies.

## 0.9.2 (9 October 2026, in testing)

### New features and improvements

- Every rhythm player style has its own variations, each a different groove or part, described in words.
- Reforge keeps the variation and plays a new performance of the same groove.
- Kit pieces: every piece of the drum kit, and the part of the other players, has settings of its own: pattern,
  complexity, loudness and its own extras.
- Step pattern: an accessible step sequencer for any piece.
- A warning before changing the variation resets your hand-made steps.
- A rebuilt, heavier Forge Dubstep Kit.

### Bug fixes

- Fixes a song made only of rhythm players saying there was nothing to export.
- Fixes a damaged project file leaving a project stuck.
- Fixes the Step pattern not starting from what is heard, and editing a part's step changing the whole part.

### Older projects

- Rhythm player regions open on variation 1, which is each style as it was, and keep their old variation number as
  their performance, so they sound exactly the same.
- A project that uses the Forge Dubstep Kit plays the rebuilt kit.

### New projects

- They are saved in a newer file format, so they open in 0.9.2 and later.
- A new rhythm player region starts on variation 1 of its style.

## 0.9.1 (9 October 2026, in testing)

### New features and improvements

- F6 and Shift+F6 jump from area to area in the project window.
- The track and region you are on end with "selected" in their lists.
- Import audio files of every common kind (WAV, MP3, M4A, AAC, FLAC, Ogg, Opus, AIFF, Apple Lossless, Windows Media
  Audio), and MIDI files.
- Low-latency hearing yourself (Windows 10 and later).
- Raw microphone sound, without Windows' noise reduction.
- The measured recording delay is remembered for each output and microphone.
- Clearer pitch correction.

### Bug fixes

- Fixes a take seeming lost when recording past the end of a looping section.
- Fixes hearing yourself staying behind after a hiccup.
- Fixes Run Tests' guitar pack stage printing a harmless warning.

### Older projects

- They open and play exactly as before.

### New projects

- Everything above applies.

## 0.9.0 (8 October 2026, in testing)

### New features and improvements

- The program is now called Musician Forge (it was Melody Forge); your songs and settings move with it.
- Automation: volume, pan and effect settings can change over time, and Write automation records them as the song
  plays.
- A project can have up to 100 tracks.
- Run Tests checks the sound engine step by step, and runs each test file on its own.
- Every menu item has its own underlined letter.

### Bug fixes

- Fixes Musician Forge closing on Windows as soon as it played: Install or Update now installs FluidSynth 2.5.7,
  and Musician Forge refuses the builds that crash.
- Fixes changing a track's volume, pan or effects while playing cutting off notes.
- Fixes a stutter when a guitar pack was chosen while the song played.
- Fixes swing leaving the notes between the swung ones in place, which roughened drum fills.
- Fixes Region settings trimming a region that was not changed.
- Fixes Install or Update showing an old report when its self check was ended by Windows.
- Fixes Run Tests' guitar pack stage staying silent until it ended.

### Older projects

- The first Install or Update moves the Melody Forge Songs and MelodyForge folders, with everything in them, to their
  new names, and keeps the recent projects list.
- Project files still end in .mforge, so every project opens as before.
- Swung rhythm player regions now move the notes between the swung ones too, so their fills sound cleaner.

### New projects

- They are saved in a newer file format, so they open in 0.9.0 and later.
- They can have up to 100 tracks.

## 0.8.0 (8 October 2026, in testing)

### New features and improvements

- Five rhythm players: Anvil (drums), Bellows (bass), Ember (keys), Spark (synth) and Hammer (guitar).
- Eleven drummer styles, and two new kits of Musician Forge's own: Forge House and Forge Trap.
- A rhythm player editor: style, patch, intensity, complexity, fills, swing and Follow.
- Reforge, Follow (lock to another track, even a recording) and Turn into notes.
- The chord track: the song's chords, which rhythm players play.
- Two distorted electric guitar packs.
- Trim and loop regions (Region settings).

### Bug fixes

- No bug fixes in this version.

### Older projects

- They open and play as before, with an empty chord track.

### New projects

- Everything above applies.

## 0.7.0 (8 October 2026, in testing)

### New features and improvements

- Effects on every track: EQ, compressor, distortion (with a bit crusher), delay and reverb, plus pitch correction
  on audio tracks, with 36 presets.
- Measure the recording delay, so recordings land on the beat.
- Separate timing adjustments for the musical keyboard and the microphone.
- Each track's sound is processed on its own.

### Bug fixes

- No bug fixes in this version.

### Older projects

- They open with no effects on their tracks, and their volume and pan sound the same as before.

### New projects

- Everything above applies.

## 0.6.0 (7 October 2026, in testing)

### New features and improvements

- Regions on every track, listed after Tracks, with cut, copy, paste, duplicate, split, join, mute, rename and
  move.
- Selection mode (Shift+F8): cut, copy, paste, duplicate, delete, mute and solo work on everything selected.
- Whole tracks can be cut, copied, pasted and duplicated.
- The help recommends wired headphones.

### Bug fixes

- No bug fixes in this version.

### Older projects

- Each track gets one region for each section that has notes.

### New projects

- Recording makes a region that covers exactly what was recorded.

## 0.5.1 (7 October 2026, in testing)

### New features and improvements

- M4A export (AAC), about a tenth of the size of WAV, good for sharing and Apple devices.
- The install self check tests M4A export.

### Bug fixes

- No bug fixes in this version.

### Older projects

- They open and play exactly as before.

### New projects

- Everything above applies.

## 0.5.0 (7 October 2026, in testing)

### New features and improvements

- Audio tracks: record your voice or any instrument, with takes, punch-in and a recordings list.
- Import WAV files.
- Choose and test the microphone in Audio settings.
- A folder for each project, with its recordings and exports.
- Musician Forge's own Save project as and Open project windows.
- Let the sound ring out after the end of an export.
- Move up and Move down buttons for tracks.

### Bug fixes

- Fixes the keyboard controls' labels being shifted by one, so screen readers named the boxes wrongly.

### Older projects

- A project saved as a file on its own keeps working where it is; its recordings and exports go into Recordings and
  Exports folders beside it.

### New projects

- Each project is saved in a folder of its own, with a Recordings folder and an Exports folder.

## 0.4.0 (7 October 2026, in testing)

### New features and improvements

- The Forge Dubstep Kit: drum sounds made inside Musician Forge, with no outside samples.
- The Forge 808 Sub bass.
- The drum layout speaks the kit's own sound names.

### Bug fixes

- No bug fixes in this version.

### Older projects

- They open and play exactly as before.

### New projects

- Everything above applies.

## 0.3.0 (7 October 2026, in testing)

### New features and improvements

- A start screen to choose a project, and Close project.
- Show keyboard controls: layout, scale, octave, velocity and the arpeggiator, all reachable with Tab.
- The Chord strips layout and a scale choice for the keyboard.
- The arpeggiator.
- An Edit group and a Help group.

### Bug fixes

- Fixes R and Enter starting a recording or jumping to the start while typing in a list or box.
- Fixes key names that did not match their key signatures (E flat minor showed 6 sharps).
- Fixes deleted or moved projects staying in Recent projects.

### Older projects

- They open and play exactly as before.

### New projects

- Everything above applies.

## 0.2.1 (7 October 2026)

### New features and improvements

- After every save or export, Musician Forge says which folder it went into.
- Every save, open, export and recovery is written to the log.

### Bug fixes

- Fixes an export going into the wrong folder: Save As and exports always start in the project's folder or in
  Musician Forge Songs.
- Fixes the tests creating folders in the real Documents folder.

### Older projects

- They open and play exactly as before.

### New projects

- Everything above applies.

## 0.2 (7 October 2026)

### New features and improvements

- Buttons in named groups.
- Song sections that loop, with All sections to play the whole song, and recording that layers each pass.
- Rewind and Forward say when you reach a section's edge.
- Quiet recording: nothing is spoken when recording or playback starts.

### Bug fixes

- No bug fixes in this version.

### Older projects

- A song from 0.1 opens as one section, long enough for all its notes.

### New projects

- A new project starts as one 8-bar section.

## 0.1 (7 October 2026)

### New features and improvements

- The first working version: musical typing on the computer keyboard (piano, scale and drum layouts), FluidSynth
  with GeneralUser GS, tempo, time signature and key changes, the event list, quantize, WAV and MIDI export,
  autosave and crash recovery, and support for NVDA, JAWS and Narrator.

### Bug fixes

- None: the first version.

### Older projects

- None: this is the first version.

### New projects

- Everything above applies.
