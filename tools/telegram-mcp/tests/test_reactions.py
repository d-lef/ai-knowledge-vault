"""Reactions against a fake Telegram: shown under messages with the account's
own marked, and react respecting the chat's allowed set, replacing and
removing, read back (docs/design.md §5.18).

Run with the project's virtualenv: python tests/test_reactions.py
"""

import asyncio
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("MCP_DATA_DIR", tempfile.mkdtemp())

from telethon import functions, types  # noqa: E402

import tg  # noqa: E402

T0 = datetime(2026, 11, 21, 23, 0, tzinfo=timezone.utc)
GROUP = types.Channel(id=5, title="Group", photo=types.ChatPhotoEmpty(), date=T0,
                      megagroup=True)
PERSON = types.User(id=1, first_name="Someone")


def counted(*pairs, recent=None):
    """pairs: (emoji, count, mine)"""
    return types.MessageReactions(
        results=[types.ReactionCount(types.ReactionEmoji(e), n, 0 if mine else None)
                 for e, n, mine in pairs],
        recent_reactions=recent)


def msg(i, peer, reactions=None):
    return types.Message(id=i, peer_id=peer, date=T0, message="hi", reactions=reactions)


def test_shown_in_a_group():
    m = msg(1, types.PeerChannel(5), counted(("👍", 3, True), ("🔥", 1, False)))
    assert "reactions: 👍 3 (ME), 🔥 1" in tg._fmt(m), tg._fmt(m)


def test_shown_in_a_private_chat():
    recent = [types.MessagePeerReaction(types.PeerUser(1), T0, types.ReactionEmoji("❤"))]
    m = msg(1, types.PeerUser(1), counted(("❤", 1, False), ("👍", 1, True), recent=recent))
    assert "reactions: ❤ 1 (THEM), 👍 1 (ME)" in tg._fmt(m), tg._fmt(m)
    assert "reactions" not in tg._fmt(msg(2, types.PeerUser(1)))
    # Only the account reacted; Telegram lists that reaction among the recent ones too.
    mine = [types.MessagePeerReaction(types.PeerUser(7), T0, types.ReactionEmoji("👌"))]
    m = msg(3, types.PeerUser(1), counted(("👌", 1, True), recent=mine))
    assert tg._fmt(m).endswith("reactions: 👌 1 (ME)"), tg._fmt(m)


class FakeTelegram:
    def __init__(self, setting=None, standard=("👍", "❤", "🔥")):
        self.setting, self.standard = setting, standard
        self.mine, self.sent = None, []

    async def __call__(self, req):
        if isinstance(req, functions.channels.GetFullChannelRequest):
            return SimpleNamespace(full_chat=SimpleNamespace(available_reactions=self.setting))
        if isinstance(req, functions.messages.GetAvailableReactionsRequest):
            return SimpleNamespace(reactions=[SimpleNamespace(reaction=e, inactive=False,
                                                              premium=False)
                                              for e in self.standard])
        if isinstance(req, functions.messages.SendReactionRequest):
            self.sent.append([r.emoticon for r in req.reaction])
            self.mine = req.reaction[0].emoticon if req.reaction else None
            return True
        raise AssertionError(type(req).__name__)

    async def get_messages(self, entity, ids):
        r = counted((self.mine, 1, True)) if self.mine else None
        return msg(ids, types.PeerChannel(5), r)


def wire(fake, entity=GROUP):
    async def client():
        return fake

    async def resolve(raw):
        return entity

    tg.client, tg._resolve = client, resolve


async def refused(call, want):
    try:
        await call
    except tg.ToolError as e:
        assert want in str(e), e
    else:
        raise AssertionError(f"expected a refusal: {want}")


async def test_react_replace_and_remove():
    fake = FakeTelegram(types.ChatReactionsAll())
    wire(fake)
    assert "Reacted 👍 to #7" in await tg.react("x", 7, "👍")
    assert "Reacted ❤ to #7" in await tg.react("x", 7, "❤️")     # with the variation selector
    assert "Removed" in await tg.react("x", 7)
    assert fake.sent == [["👍"], ["❤"], []], fake.sent


async def test_limited_chat_lists_allowed():
    fake = FakeTelegram(types.ChatReactionsSome([types.ReactionEmoji("👍"),
                                                 types.ReactionEmoji("👎")]))
    wire(fake)
    await refused(tg.react("x", 7, "🔥"), "Allowed: 👍 👎")
    wire(FakeTelegram(types.ChatReactionsNone()))
    await refused(tg.react("x", 7, "👍"), "does not allow reactions")
    assert not fake.sent


async def test_private_chat_uses_standard_list():
    fake = FakeTelegram()
    wire(fake, PERSON)
    await refused(tg.react("x", 7, "🦄"), "Allowed: 👍 ❤ 🔥")
    assert "Everyone" in await tg.react("x", 7, "🔥")


async def main():
    tests = [v for k, v in globals().items() if k.startswith("test_")]
    for t in tests:
        r = t()
        if asyncio.iscoroutine(r):
            await r
        print("ok", t.__name__)
    print(f"{len(tests)} passed")


if __name__ == "__main__":
    asyncio.run(main())
