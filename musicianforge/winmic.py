"""What Windows does to the microphone before Musician Forge hears it (0.9.1): read only.

Windows keeps each sound device's settings in the registry, under MMDevices. For every working
microphone this reads its name and whether Windows' audio enhancements (noise suppression, echo
cancelling and the like, provided by the sound driver) are turned off. Nothing is ever changed:
Russell's rule is that Musician Forge only reads Windows settings and says in words how to change
them. Musician Forge asks for the raw microphone sound anyway (see audio.py), which skips these
enhancements on devices that support it.

Standard library only, so Diagnose can use it before anything is installed.
"""

CAPTURE_KEY = r"SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Capture"
DEVICE_DESCRIPTION = "{a45c254e-df1c-4efd-8020-67d146a850e0},2"   # "Microphone"
ADAPTER_NAME = "{b3f8fa53-0004-438e-9003-51a46e139bfc},6"         # "Realtek(R) Audio"
DISABLE_SYSFX = "{1da5d803-d492-4edd-8c23-e0c0ffee7f0e},5"        # 1: audio enhancements are off
DEVICE_STATE_ACTIVE = 1
# 0.9.15: what kind of microphone it is (PKEY_AudioEndpoint_JackSubType: the sound driver's own word for it)
JACK_SUBTYPE = "{1da5d803-d492-4edd-8c23-e0c0ffee7f0e},8"
# KSNODETYPE_MICROPHONE_ARRAY and KSNODETYPE_PROCESSING_MICROPHONE_ARRAY (ksmedia.h): the tiny microphones built into
# a laptop's lid or a tablet's edge, which Windows combines into one
ARRAY_SUBTYPES = ("{dff21be5-f70f-11d0-b917-00a0c9223196}", "{dff21be6-f70f-11d0-b917-00a0c9223196}")

# Built-in microphones (0.9.15; Russell, 16 Nov 2026: "sometimes people do not have external microphones. So there
# needs to be a way where the program can recognize that it's using the built-in microphone"). The words below are a
# fallback for when Windows' own description cannot be read; Windows' description decides when it can.
BUILT_IN_WORDS = ("microphone array", "mic array", "internal mic", "built-in", "builtin", "built in mic",
                  "integrated", "digital microphone", "smart sound", "laptop mic", "onboard mic")
EXTERNAL_WORDS = ("usb", "bluetooth", "hands-free", "handsfree", "headset", "headphone", "airpods", " buds",
                  "external", "line in", "line-in", "stereo mix", "wave link", "virtual", "cable output",
                  "voicemeeter", "iphone", "android", "webcam", "camera", "yeti", "scarlett", "focusrite",
                  "interface", "xlr")


def _value(winreg, key, name):
    try:
        value, _kind = winreg.QueryValueEx(key, name)
        return value
    except OSError:
        return None


def _subkeys(winreg, key):
    index = 0
    while True:
        try:
            yield winreg.EnumKey(key, index)
        except OSError:
            return
        index += 1


def _as_number(value):
    """Registry values come as numbers, or as bytes for some property types."""
    if isinstance(value, int):
        return value
    if isinstance(value, (bytes, bytearray)) and value:
        return int.from_bytes(bytes(value[:4]).ljust(4, b"\0"), "little")
    return None


def microphones(winreg=None):
    """[{"name": ..., "enhancements": "off" | "on" | "the driver's default"}] for every working microphone.
    An empty list when this is not Windows or nothing can be read."""
    if winreg is None:
        try:
            import winreg  # noqa: PLC0415 - only on Windows
        except ImportError:
            return []
    found = []
    try:
        root = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, CAPTURE_KEY)
    except OSError:
        return []
    with root:
        for guid in list(_subkeys(winreg, root)):
            try:
                device = winreg.OpenKey(root, guid)
            except OSError:
                continue
            with device:
                if _as_number(_value(winreg, device, "DeviceState")) != DEVICE_STATE_ACTIVE:
                    continue
                name, setting = guid, None
                subtype, bus = None, None
                try:
                    with winreg.OpenKey(device, "Properties") as props:
                        description = _value(winreg, props, DEVICE_DESCRIPTION)
                        adapter = _value(winreg, props, ADAPTER_NAME)
                        if isinstance(description, str) and description:
                            name = description + (" ({})".format(adapter) if isinstance(adapter, str) and adapter
                                                  else "")
                        raw_subtype = _value(winreg, props, JACK_SUBTYPE)
                        if isinstance(raw_subtype, str):
                            subtype = raw_subtype.strip().lower()
                        bus = _bus(_strings(winreg, props))
                except OSError:
                    pass
                try:
                    with winreg.OpenKey(device, "FxProperties") as fx:
                        setting = _as_number(_value(winreg, fx, DISABLE_SYSFX))
                except OSError:
                    setting = None
                if setting is None:
                    state = "the driver's default"
                else:
                    state = "off" if setting else "on"
                found.append({"name": name, "enhancements": state,
                              "built_in": built_in(name, array=subtype in ARRAY_SUBTYPES if subtype else None,
                                                   bus=bus)})
    found.sort(key=lambda m: m["name"].lower())
    return found


def _strings(winreg, key):
    """Every text value of a registry key (the device's paths are among them)."""
    values, index = [], 0
    enum = getattr(winreg, "EnumValue", None)
    if enum is None:
        return values
    while True:
        try:
            _name, value, _kind = enum(key, index)
        except (OSError, TypeError, ValueError):
            return values
        if isinstance(value, str):
            values.append(value)
        index += 1


def _bus(values):
    """"usb" or "bluetooth" when one of a device's paths says it is connected that way, else None."""
    for value in values:
        text = value.upper()
        if "BTHENUM" in text or "BTHHFENUM" in text or "BTHLE" in text or "\\BTH" in text:
            return "bluetooth"
        if ".USB\\" in text or text.startswith("USB\\") or "\\USB#" in text or "\\?\\USB" in text:
            return "usb"
    return None


def built_in(name, array=None, bus=None):
    """Whether a microphone is the computer's own (built into the laptop, tablet or monitor).

    array: Windows says it is a microphone array (True), another kind (False), or it could not be read (None).
    bus: "usb" or "bluetooth" when it is connected that way, else None. A name that says integrated, internal or
    built-in decides first (a laptop's own webcam is often connected inside by USB); then a USB or Bluetooth
    connection means a microphone of its own; then Windows' microphone array; then the words of the name."""
    text = " {} ".format(str(name or "").lower())
    if any(word in text for word in ("integrated", "internal mic", "built-in", "builtin", "built in mic")):
        return True
    if bus in ("usb", "bluetooth"):
        return False
    if array is not None:
        return bool(array) and not any(word in text for word in EXTERNAL_WORDS)
    if any(word in text for word in EXTERNAL_WORDS):
        return False
    return any(word in text for word in BUILT_IN_WORDS)


def looks_built_in(device_name, found=None):
    """Whether the microphone a program sees by this name (sounddevice's, which can be cut short to 31 letters by the
    older MME driver) is a built-in one: Windows' own description when one of its microphones has that name, else
    the words of the name. found: microphones() (read now when None)."""
    if not device_name:
        return False
    if found is None:
        found = microphones()
    wanted = str(device_name).strip().lower()
    for mic in found:
        name = str(mic.get("name", "")).lower()
        if name == wanted or (len(wanted) >= 24 and name.startswith(wanted)):
            return bool(mic.get("built_in"))
    return built_in(device_name)


HOW_TO_TURN_OFF = ("To turn them off: Windows Settings, System, Sound, choose the microphone under Input, then set "
                   "Audio enhancements to Off. On Windows 10: the Sound Control Panel, Recording, the microphone's "
                   "Properties, the Advanced or Enhancements tab, then Disable all enhancements.")


def describe(mic):
    """One sentence about one microphone (0.9.15: a built-in one says so)."""
    name = mic["name"] + (" (the computer's built-in microphone)" if mic.get("built_in") else "")
    if mic["enhancements"] == "off":
        return "{}: Windows audio enhancements are off.".format(name)
    if mic["enhancements"] == "on":
        return ("{}: Windows audio enhancements are on (noise reduction can remove background sound and held "
                "notes).".format(name))
    return ("{}: Windows audio enhancements are as the sound driver sets them (often on: noise reduction can "
            "remove background sound and held notes).".format(name))
