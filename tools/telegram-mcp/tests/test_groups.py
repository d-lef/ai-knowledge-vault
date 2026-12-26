"""group_create, group_rename and group_members against a fake Telegram (docs/design.md §5.21).

Run with the project's virtualenv: python tests/test_groups.py
"""

import asyncio
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("MCP_DATA_DIR", tempfile.mkdtemp())

from telethon import errors, functions, types  # noqa: E402

import tg  # noqa: E402

T0 = datetime(2026, 11, 29, 15, 0, tzinfo=timezone.utc)
ME = types.User(id=7, first_name="Me", is_self=True)
MOM = types.User(id=11, first_name="Mom")
ALEX = types.User(id=12, first_name="Alex", username="alex_r")
CHANNEL = types.Channel(id=40, title="News", photo=types.ChatPhotoEmpty(), date=T0,
                        broadcast=True, megagroup=False)
PEOPLE = {"me": ME, "11": MOM, "@alex_r": ALEX, "news": CHANNEL}


def chat(cid=55, title="Trip"):
    return types.Chat(id=cid, title=title, photo=types.ChatPhotoEmpty(),
                      participants_count=3, date=T0, version=1)


class FakeTelegram:
    def __init__(self, missing=(), refuse_add=()):
        self.calls, self.missing, self.refuse_add = [], set(missing), set(refuse_add)

    async def __call__(self, req):
        self.calls.append(req)
        if isinstance(req, functions.messages.CreateChatRequest):
            ups = types.Updates(updates=[], users=list(req.users), chats=[chat(title=req.title)],
                                date=T0, seq=0)
            return types.messages.InvitedUsers(
                updates=ups,
                missing_invitees=[types.MissingInvitee(user_id=u) for u in self.missing])
        if isinstance(req, functions.messages.AddChatUserRequest):
            if req.user_id.id in self.refuse_add:
                raise errors.UserPrivacyRestrictedError(request=None)
        if isinstance(req, functions.messages.ExportChatInviteRequest):
            return types.ChatInviteExported(link="https://t.me/+abc", admin_id=7, date=T0)
        return None

    async def send_message(self, entity, text):
        self.calls.append(("send", entity.id, text))

    async def kick_participant(self, entity, user):
        self.calls.append(("kick", entity.id, user.id))


def wire(fake, group=None):
    async def client():
        return fake

    async def resolve(raw):
        if group is not None and raw == "Trip":
            return group
        return PEOPLE[str(raw)]

    tg.client, tg._resolve = client, resolve


async def refused(call, want):
    try:
        await call
    except tg.ToolError as e:
        assert want in str(e), e
    else:
        raise AssertionError(f"expected a refusal: {want}")


async def test_create_returns_the_id_and_skips_the_user():
    fake = FakeTelegram()
    wire(fake)
    out = await tg.group_create("Trip 2027", ["11", "@alex_r", "me"])
    req = fake.calls[0]
    assert isinstance(req, functions.messages.CreateChatRequest), req
    assert [u.id for u in req.users] == [11, 12] and req.title == "Trip 2027", req
    assert "id -55" in out and "@alex_r" in out and "“Mom”" in out, out
    assert "Not added" not in out, out


async def test_create_names_who_privacy_kept_out():
    fake = FakeTelegram(missing={11})
    wire(fake)
    out = await tg.group_create("Trip", ["11", "@alex_r"])
    assert "Not added" in out and "“Mom”" in out.split("Not added")[1], out


async def test_create_returns_the_link_for_who_privacy_kept_out():
    fake = FakeTelegram(missing={11})
    wire(fake)
    out = await tg.group_create("Trip", ["11", "@alex_r"])
    assert "https://t.me/+abc" in out and "group_invite" in out, out
    assert not any(isinstance(c, tuple) and c[0] == "send" for c in fake.calls), fake.calls


async def test_create_sends_the_link_when_asked():
    fake = FakeTelegram(missing={11})
    wire(fake)
    out = await tg.group_create("Trip", ["11", "@alex_r"], invite_text="Hi, our trip chat:")
    assert ("send", 11, "Hi, our trip chat:\nhttps://t.me/+abc") in fake.calls, fake.calls
    assert not any(isinstance(c, tuple) and c[0] == "send" and c[1] == 12 for c in fake.calls), fake.calls
    assert "was sent to “Mom”" in out, out


async def test_members_sends_the_link_to_the_refused_only():
    fake = FakeTelegram(refuse_add={12})
    wire(fake, chat())
    out = await tg.group_members("Trip", add=["11", "@alex_r"], invite_text="Join us:")
    assert ("send", 12, "Join us:\nhttps://t.me/+abc") in fake.calls, fake.calls
    assert not any(isinstance(c, tuple) and c[0] == "send" and c[1] == 11 for c in fake.calls), fake.calls
    assert "was sent to @alex_r" in out, out


async def test_invite_link_alone_or_sent():
    fake = FakeTelegram()
    wire(fake, chat())
    out = await tg.group_invite("Trip")
    assert "https://t.me/+abc" in out and not any(isinstance(c, tuple) for c in fake.calls), out
    await refused(tg.group_invite("Trip", send_to=["11"]), "needs `text`")
    out = await tg.group_invite("Trip", send_to=["11"], text="Hi:")
    assert ("send", 11, "Hi:\nhttps://t.me/+abc") in fake.calls, fake.calls


async def test_create_refuses_a_channel_or_nobody():
    wire(FakeTelegram())
    await refused(tg.group_create("Trip", ["news"]), "not a person")
    await refused(tg.group_create("Trip", ["me"]), "at least one member")
    await refused(tg.group_create("  ", ["11"]), "needs a title")


async def test_rename_basic_group():
    fake = FakeTelegram()
    wire(fake, chat())
    out = await tg.group_rename("Trip", "USA 2027")
    req = fake.calls[0]
    assert isinstance(req, functions.messages.EditChatTitleRequest) and req.chat_id == 55, req
    assert "USA 2027" in out, out


async def test_members_add_and_remove():
    fake = FakeTelegram(refuse_add={12})
    wire(fake, chat())
    out = await tg.group_members("Trip", add=["11", "@alex_r"], remove=["11"])
    assert isinstance(fake.calls[0], functions.messages.AddChatUserRequest), fake.calls
    assert ("kick", 55, 11) in fake.calls, fake.calls
    assert "added “Mom”" in out and "removed “Mom”" in out, out
    assert "Not done: @alex_r (privacy" in out, out


async def test_members_refuses_a_channel():
    wire(FakeTelegram(), CHANNEL)
    PEOPLE["Trip"] = CHANNEL
    try:
        await refused(tg.group_members("Trip", add=["11"]), "not a group")
    finally:
        del PEOPLE["Trip"]


async def test_photo_and_about():
    import tempfile as _t
    fake = FakeTelegram()

    async def upload_file(path):
        fake.calls.append(("upload", Path(path).name))
        return types.InputFile(id=1, parts=1, name=Path(path).name, md5_checksum="")
    fake.upload_file = upload_file
    wire(fake, chat())
    pic = Path(_t.mkdtemp()) / "avatar.jpg"
    pic.write_bytes(b"x")
    real = tg._local_file

    async def local(ref):
        return pic if ref == "avatar.jpg" else await real(ref)
    tg._local_file = local
    try:
        out = await tg.group_photo("Trip", "avatar.jpg")
        assert ("upload", "avatar.jpg") in fake.calls, fake.calls
        req = fake.calls[-1]
        assert isinstance(req, functions.messages.EditChatPhotoRequest) and req.chat_id == 55, req
        assert "New photo" in out, out
        doc = pic.with_name("notes.pdf")
        doc.write_bytes(b"x")
        tg._local_file = lambda ref: _done(doc)
        await refused(tg.group_photo("Trip", "notes.pdf"), "is a picture")
    finally:
        tg._local_file = real
    out = await tg.group_about("Trip", "Plans for the trip")
    assert isinstance(fake.calls[-1], functions.messages.EditChatAboutRequest), fake.calls[-1]
    assert "set." in out, out
    await refused(tg.group_about("Trip", "x" * 256), "at most 255")


async def _done(v):
    return v


async def main():
    tests = [v for k, v in globals().items() if k.startswith("test_")]
    fails = 0
    for t in tests:
        try:
            await t()
            print("PASS", t.__name__)
        except Exception as e:  # noqa: BLE001
            fails += 1
            print("FAIL", t.__name__, repr(e))
    print(f"\n{len(tests) - fails} passed, {fails} failed")
    sys.exit(1 if fails else 0)


asyncio.run(main())
