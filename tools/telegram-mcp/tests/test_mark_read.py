"""mark_read against a fake Telegram: everything or up to a message, each topic
by its own marker, and a by-hand unread mark cleared (docs/design.md §5.15).

Run with the project's virtualenv: python tests/test_mark_read.py
"""

import asyncio
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("MCP_DATA_DIR", tempfile.mkdtemp())

from telethon import functions, types  # noqa: E402

import tg  # noqa: E402

PEER = types.PeerUser(1)


class FakeTelegram:
    def __init__(self, top, read_up_to, unread_mark=False):
        self.top, self.read, self.mark = top, read_up_to, unread_mark
        self.acks, self.unmarked = [], False

    def dialog(self):
        return types.Dialog(peer=PEER, top_message=self.top, read_inbox_max_id=self.read,
                            read_outbox_max_id=0, unread_count=self.top - self.read,
                            unread_mentions_count=0, unread_reactions_count=0,
                            notify_settings=types.PeerNotifySettings(), unread_mark=self.mark)

    async def __call__(self, req):
        if isinstance(req, functions.messages.GetPeerDialogsRequest):
            return SimpleNamespace(dialogs=[self.dialog()])
        if isinstance(req, functions.messages.ReadDiscussionRequest):
            self.acks.append((req.read_max_id, req.msg_id))
            return True
        if isinstance(req, functions.messages.MarkDialogUnreadRequest):
            self.mark, self.unmarked = req.unread, True
            return True
        raise AssertionError(type(req).__name__)

    async def get_input_entity(self, entity):
        return types.InputPeerUser(1, 0)

    async def send_read_acknowledge(self, entity, max_id=None, **_):
        self.acks.append((max_id, None))
        self.read = max_id or self.top


def wire(fake, topics=()):
    async def client():
        return fake

    async def resolve(raw):
        return types.User(id=1, first_name="Someone")

    async def tops(c, entity):
        return list(topics)

    tg.client, tg._resolve, tg._topics = client, resolve, tops


async def test_everything():
    fake = FakeTelegram(top=15, read_up_to=12)
    wire(fake)
    out = await tg.mark_read("x")
    assert fake.acks == [(None, None)] and "3 unread before, 0 now." in out, out


async def test_up_to():
    fake = FakeTelegram(top=15, read_up_to=10)
    wire(fake)
    out = await tg.mark_read("x", up_to=13)
    assert fake.acks == [(13, None)], fake.acks
    assert "up to #13" in out and "5 unread before, 2 now." in out, out


async def test_clears_by_hand_mark():
    fake = FakeTelegram(top=12, read_up_to=12, unread_mark=True)
    wire(fake)
    await tg.mark_read("x")
    assert fake.unmarked and fake.mark is False


async def test_each_topic_by_its_own_marker():
    topics = [SimpleNamespace(id=1, title="General", top_message=40, read_inbox_max_id=38,
                              unread_count=2),
              SimpleNamespace(id=20, title="Sale", top_message=30, read_inbox_max_id=30,
                              unread_count=0)]
    fake = FakeTelegram(top=40, read_up_to=0)
    wire(fake, topics)
    await tg.mark_read("x")
    assert fake.acks == [(40, 1)], fake.acks
    fake.acks.clear()
    await tg.mark_read("x", topic="Sale")
    assert fake.acks == [(30, 20)], fake.acks


async def main():
    tests = [v for k, v in globals().items() if k.startswith("test_")]
    for t in tests:
        await t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")


if __name__ == "__main__":
    asyncio.run(main())
