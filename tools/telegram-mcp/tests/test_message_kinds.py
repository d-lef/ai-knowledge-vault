"""Every kind of message reads as something (docs/design.md §5.19): calls with direction
and how they ended, stickers with their emoji, round videos, GIFs, locations,
polls, and service messages with a short label. None comes back empty.

Run with the project's virtualenv: python tests/test_message_kinds.py
"""

import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("MCP_DATA_DIR", tempfile.mkdtemp())

from telethon import types  # noqa: E402

import tg  # noqa: E402

PEER = types.PeerUser(1)
T0 = datetime(2026, 11, 23, 15, 47, tzinfo=timezone.utc)


def service(i, action, out=False):
    return types.MessageService(id=i, peer_id=PEER, date=T0, action=action, out=out)


def media(i, m, out=False):
    return types.Message(id=i, peer_id=PEER, date=T0, message="", media=m, out=out)


def doc(*attributes, mime="application/octet-stream"):
    return types.MessageMediaDocument(document=types.Document(
        id=1, access_hash=0, file_reference=b"", date=T0, mime_type=mime, size=1000,
        dc_id=1, attributes=list(attributes)))


def body(m) -> str:
    return tg._fmt(m).split("\n", 1)[1].strip()


def call(duration=None, reason=None, video=False):
    return types.MessageActionPhoneCall(call_id=1, video=video, reason=reason, duration=duration)


cases = [
    (service(1, call(192, types.PhoneCallDiscardReasonHangup()), out=True),
     "[call: outgoing, 3m 12s]"),
    (service(2, call(None, types.PhoneCallDiscardReasonMissed()), out=True),
     "[call: outgoing, not answered]"),
    (service(3, call(None, types.PhoneCallDiscardReasonMissed())),
     "[call: incoming, missed]"),
    (service(4, call(None, types.PhoneCallDiscardReasonBusy()), out=True),
     "[call: outgoing, declined]"),
    (service(5, call(45, types.PhoneCallDiscardReasonHangup(), video=True)),
     "[video call: incoming, 45s]"),
    (service(6, types.MessageActionPinMessage()), "[service: pinned a message]"),
    (service(7, types.MessageActionChatEditTitle(title="Family")),
     "[service: renamed the chat to “Family”]"),
    (service(8, types.MessageActionScreenshotTaken()), "[service: took a screenshot]"),
    (media(9, doc(types.DocumentAttributeSticker(alt="😂", stickerset=types.InputStickerSetEmpty()),
                  types.DocumentAttributeImageSize(w=512, h=512), mime="image/webp")),
     "[sticker 😂]"),
    (media(10, doc(types.DocumentAttributeVideo(duration=12, w=384, h=384, round_message=True),
                   mime="video/mp4")),
     "[round video, 12s]"),
    (media(11, doc(types.DocumentAttributeAnimated(),
                   types.DocumentAttributeVideo(duration=3, w=320, h=240), mime="video/mp4")),
     "[GIF]"),
    (media(12, types.MessageMediaGeo(geo=types.GeoPoint(long=37.6, lat=55.75, access_hash=0))),
     "[location: 55.75000, 37.60000]"),
    (media(13, types.MessageMediaDice(value=4, emoticon="🎲")), "[dice 🎲: 4]"),
    (media(14, types.MessageMediaContact(phone_number="+0000", first_name="Ann", last_name="",
                                         vcard="", user_id=0)),
     "[contact: Ann, +0000]"),
]

for m, want in cases:
    got = body(m)
    assert got == want, f"#{m.id}: expected {want!r}, got {got!r}"

# A service kind with no label of its own still says what it is.
odd = service(20, types.MessageActionSecureValuesSent(types=[]))
assert body(odd) == "[service: SecureValuesSent]", body(odd)

print(f"message kinds: {len(cases) + 1} cases ok")
