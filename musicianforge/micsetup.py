"""Built-in microphones and Musician Forge's own microphone level (0.9.15).

Russell, 16 Nov 2026: "On Windows computers, sometimes people do not have external microphones. So there needs to be a
way where the program can recognize that it's using the built-in microphone, and the microphone needs to be adjusted
so where the user can actually record their vocals." His answers, one at a time:
1. Musician Forge's own level, up to 30 dB louder, with a button that sets it while you sing; Windows settings are not
   touched (Musician Forge still only reads them).
2. A built-in microphone starts with Windows' processing on (raw sound off): on a built-in microphone array the raw
   sound also skips the step that combines and boosts its tiny microphones. Every other microphone stays raw. Audio
   settings' Raw microphone sound check box changes it for the kind of microphone chosen (settings "raw_built_in" for
   built-in ones, "raw_microphone" for the rest).
3. The first time someone records with a built-in microphone whose level was never set, Musician Forge says so once,
   and where the level is set; then it records as normal.

The level is remembered for each microphone ("microphone_levels": [["host api|name", decibels]]), named by the
device itself, so "Windows default" keeps the level of whichever microphone it is. A safety limiter right after the
level (audio.AudioInput) keeps a boosted microphone from passing full scale.

0.9.16 (Russell, 2 Dec 2026): answer 2 is taken back. "For vocals or any instruments, it cannot use Windows processing
at all... the microphone always uses raw sound." With Windows' processing on, a built-in microphone's held notes were
cut by its noise reduction, and pitch correction sounded choppy on what was left. Every microphone, built in or not,
is now always asked for raw sound; the Raw microphone sound check box and the settings "raw_built_in" and
"raw_microphone" are gone (a settings file that still has them is read as before and they are ignored). The level
above is what makes a quiet built-in microphone loud enough. When raw sound cannot be had, Musician Forge still
records and says so, once for each microphone each time it runs: no_raw_words below (his answer: "Record and say so").
"""

import math

from . import winmic
from .settings import MICROPHONE_LEVEL_RANGE

TARGET_DB = -10.0             # Set the microphone level aims the loudest singing here (room above it for a big note)
LEVEL_TEST_SECONDS = 5        # how long Set the microphone level listens
HEARD_NOTHING = 1e-4          # quieter than this (-80 dB) is no sound at all: no level is suggested from it
DEFAULT_NAME = "Windows default"


def key(host_api, name):
    """The name a microphone's level is remembered under."""
    return "{}|{}".format(host_api or "", name or DEFAULT_NAME)


def resolve_name(host_api, device_name):
    """The microphone's own name: device_name, or for "" the name of the one Windows uses by default ("" when it
    cannot be known: no sound library, no microphone)."""
    if device_name:
        return device_name
    try:
        from . import audio

        index = audio.find_input(host_api, "")
        if index is None:
            return ""
        return str(audio._sd().query_devices(index)["name"])
    except Exception:  # noqa: BLE001 - no sounddevice, or no microphone: the name is not known
        return ""


def is_built_in(host_api, device_name, resolve=None, look=None):
    """Whether the chosen microphone ("" for the Windows default) is the computer's own."""
    resolve = resolve or resolve_name
    look = look or winmic.looks_built_in
    name = resolve(host_api, device_name)
    if not name:
        return False
    try:
        return bool(look(name))
    except Exception:  # noqa: BLE001 - Windows' settings could not be read: the name alone decides
        return winmic.built_in(name)


def saved_level(settings, mic_key):
    """The microphone level remembered for a microphone, in decibels, or None when it was never set."""
    for name, db in settings["microphone_levels"]:
        if name == mic_key:
            return int(db)
    return None


def remember_level(settings, mic_key, db):
    """Remember a microphone's level (kept within MICROPHONE_LEVEL_RANGE; the newest first, at most 20)."""
    low, high = MICROPHONE_LEVEL_RANGE
    db = max(low, min(high, int(round(db))))
    pairs = [[name, value] for name, value in settings["microphone_levels"] if name != mic_key]
    settings["microphone_levels"] = [[mic_key, db]] + pairs[:19]
    return db


NO_RAW_DRIVER = ("Raw sound is not available with the {} audio driver, so Windows may be processing this microphone's "
                 "sound, and its noise reduction can cut held notes. For raw sound, choose Windows WASAPI as the "
                 "audio driver in Options, Audio settings.")
NO_RAW_DEVICE = ("This microphone could not give raw sound, so Windows may be processing its sound, and its noise "
                 "reduction can cut held notes. To turn that off: Windows Settings, System, Sound, the microphone "
                 "under Input, then set Audio enhancements to Off.")


def driver_gives_raw(host_api):
    """Whether an audio driver can be asked for raw sound at all: only WASAPI can."""
    return "WASAPI" in str(host_api or "")


def no_raw_words(mic):
    """What to say when the microphone that was just opened records without raw sound (0.9.16), or "" when it was
    asked for raw sound (or says nothing about it: an older stand-in)."""
    missing = getattr(mic, "raw_missing", "")
    if not missing:
        return ""
    if missing == "driver":
        api = str(getattr(mic, "raw_missing_api", "") or "chosen").replace("Windows ", "")
        return NO_RAW_DRIVER.format(api)
    return NO_RAW_DEVICE


def suggested_level(loudest):
    """The level (decibels, within MICROPHONE_LEVEL_RANGE) that puts singing whose loudest moment was `loudest`
    (0 to 1, heard with the level at 0) at TARGET_DB; None when nothing was heard."""
    if loudest is None or loudest < HEARD_NOTHING:
        return None
    low, high = MICROPHONE_LEVEL_RANGE
    wanted = TARGET_DB - 20.0 * math.log10(loudest)
    return int(max(low, min(high, math.floor(wanted + 0.5))))


def level_words(loudest, db):
    """What Set the microphone level says when it has listened."""
    low, high = MICROPHONE_LEVEL_RANGE
    if db is None:
        return ("Nothing was heard from the microphone. Check that it is chosen above, and that Windows lets desktop "
                "apps use the microphone, then try again.")
    heard = 20.0 * math.log10(max(loudest, 1e-9))
    after = heard + db
    words = "Microphone level set to {} dB: the loudest sound was {:.0f} dB, and now reaches about {:.0f} dB.".format(
        db, heard, min(after, 0.0))
    if db >= high and after < TARGET_DB - 6:
        words += (" That is the most Musician Forge can add, and it is still quiet: sing closer to the computer, or "
                  "turn the microphone up in Windows sound settings as well.")
    elif db <= low and heard > -3:
        words += " It is already loud: move back a little if it sounds distorted."
    return words + " Press OK to keep it."


def configure_input(mic, settings, host_api=None, device_name=None, built_in=None):
    """Point the microphone (audio.AudioInput) at a device with everything this module decides: whether it is built
    in, and its level (every microphone is asked for raw sound, 0.9.16). host_api and device_name default to the
    saved ones. Returns whether it is built in."""
    audio_settings = settings["audio"]
    host_api = audio_settings["host_api"] if host_api is None else host_api
    device_name = audio_settings["input_device"] if device_name is None else device_name
    if built_in is None:
        built_in = is_built_in(host_api, device_name)
    name = resolve_name(host_api, device_name)
    db = saved_level(settings, key(host_api, name)) or 0
    configure(mic, host_api, device_name, audio_settings["block_frames"], True, db, built_in)
    return built_in


def configure(mic, host_api, device_name, block_frames, raw=None, gain_db=None, built_in=None):
    """mic.configure with the level and kind (0.9.15), or without them for a microphone that has neither (an older
    stand-in, say)."""
    try:
        mic.configure(host_api, device_name, block_frames, raw, gain_db=gain_db, built_in=built_in)
    except TypeError:
        mic.configure(host_api, device_name, block_frames, raw)
