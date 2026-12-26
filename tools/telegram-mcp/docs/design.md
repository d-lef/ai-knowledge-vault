# telegram-mcp: design

A remote MCP server that gives a person's Claude tools over **their own
Telegram account**: list chats, read any of them, search, send as them, manage
folders, read voice messages as text. One process serves one account.

This file holds the decisions and the reasons behind them. Section numbers are
referenced from the code (`docs/design.md §5.12`), so keep them stable.

## 1. What it is for

Everything is a conversation with Claude: "what did the landlord write
yesterday?", "send this photo to the group", "file every chat with an editor
into my Pitching folder". The user never sees this server. Who people are and
what work is under way live in the user's knowledge vault, connected
to Claude beside this server.

## 2. Not in scope

- Bots acting as themselves. This is the user's own account.
- A database of conversations, notes or campaign states (§5.3).
- Background jobs. Nothing runs unless a tool is called.

## 5. Decisions, and why

### 5.1 A user login, not a bot

A Telegram bot can neither message another bot nor start a conversation with a
person, and the point is to act as the account's owner. So the server logs in
as the user (MTProto, via Telethon): phone number, the code Telegram sends to
their app, and their two-step password. `api_id`/`api_hash` identify the
application, not the account, and can be shared across instances.

### 5.2 Claude decides when to send; the server gives it a clock and a schedule

Recipients are in different time zones and have different expectations, so a
fixed sending window on the server would be wrong for someone. The judgement
is Claude's. What Claude lacks is a clock and the ability to act later, so the
server supplies both: `status` reports the current time in the configured
clocks (`MCP_CLOCKS`), and `send` takes `schedule_at`, which hands the message
to Telegram's own scheduled messages. A scheduled message is visible in the
user's app and can be cancelled. The server only checks that the time has an
offset and is in the future.

### 5.3 The record is Telegram plus the user's knowledge base

There is no database and no schema of states.

- **What was sent and answered is read from Telegram**, live. A stored copy
  would go stale the first time the user replies from their phone.
- **Everything else lives in the user's knowledge vault**: who someone is goes
  in their people file, ongoing work in a project's notes.

An earlier version kept free-text notes per chat. They became a second place
for the same facts and were removed. Documents built on top (a campaign
status, say) are Claude's job, written into the vault, not the server's.

### 5.4 Files come from Saved Messages

The phone app cannot pass a file to a tool. The user sends files to Saved
Messages; `saved_files` lists them and `send` attaches them by id. Telegram
re-sends the stored file, so nothing is uploaded twice and nothing arrives
marked as forwarded. A photo attached in the Claude chat can also go through
the code sandbox (§5.20).

### 5.5 Research and discovery go through the account

What a bot requires usually appears only in its reply to `/start`, which only a
logged-in user sees, so looking things up is a tool here. `discover` finds
channels the user does not have yet: by keyword, or through Telegram's own
"similar channels" for a channel that already fits.

### 5.6 One process, one account

An account is an **instance**: `instances/<name>/` holds its `.env` and state,
run by the systemd template unit `telegram-mcp@<name>` on its own port behind
its own hostname. A second person is a second instance of the same code. A
process never holds two sessions, so a bug cannot send from the wrong account.

### 5.7 A separate project

Its own virtualenv, services and secrets. It holds a login to someone's
Telegram account; nothing else should share a process or an `.env` with that.

### 5.8 How a chat is addressed

Every tool that takes a chat accepts an @username or t.me link, the chat's
**exact name**, or the **id** that `chats` returns. If two chats share a name
the tool says so and asks for the id. In a group with topics, `send` requires
`topic`: a message with no thread lands in General, in front of everyone.

### 5.9 Folders

Telegram's chat folders are the user's own arrangement of their chats. Claude
can list them, put chats in, take them out, and create, rename or delete a
folder. A folder is addressed by name. Only chats added one by one are managed;
rule-based inclusion (all groups, all bots) is reported and left to the app. A
folder is never created by accident: `folder_add` to an unknown name fails
unless `create` is passed. Telegram does not keep an empty folder.

### 5.10 Getting files out: `download`

`download(chat, message_ids)` saves each message's file under
`instances/<name>/files/<token>/` and returns:

- **a link**, `<MCP_URL>/files/<token>/<name>`, for a phone or claude.ai. The
  token is 24 random bytes and is the only key, because a link the user taps
  cannot carry the connector's OAuth token;
- **the path on the server**, for a program on the same machine;
- **photos as images** in the tool result, so Claude can look at them.

Files and links expire after 7 days.

For many large originals at once, `from_id`/`to_id` take every message with a
file in a stretch of the chat (up to 200 a call), and a call that saved more
than one file also returns one page for the batch, `<MCP_URL>/files/<token>`,
listing every file, and `<MCP_URL>/files/<token>.zip`, all of them in one zip,
stored and streamed. The batch then goes anywhere at full quality (a computer,
a phone's Files app, a cloud drive's own upload) without passing through the
chat, where other connectors cap or shrink files. `previews=false` leaves out
the inline images.

### 5.11 Sending files that are not in Saved Messages: `send(files=...)`

`send` also takes `files`, each one of:

- **an https link**, fetched by the server. Hosts that resolve to this machine
  or a private network are refused, so a link cannot reach local services.
- **a path in `instances/<name>/outbox/`** (or in `files/`). **No other path can
  be sent**: the session's `.env` sits one directory up, and a prompt injection
  must not be able to mail it out.

Videos go as playable videos (ffprobe/ffmpeg for size and thumbnail). A photo
Telegram cannot process is retried scaled down. A multi-file send that fails
partway says exactly which ids went out, so nothing is sent twice.

### Files straight into Google Drive: `drive_save`, `drive_status`

Claude's own Drive connector passes a file's bytes through the model, so it
takes only small files. `drive_save(chat, folder, message_ids | from_id/to_id)`
has the server copy the files itself, Telegram to Drive, at full size, as a
background job (`drive_status` reports progress; files already in the folder
are skipped). The first call answers with a Google consent link the user opens
on any device; the callback `<MCP_URL>/google/callback` keeps the refresh token
in the instance folder. Scope `drive.file`: the server sees only what it made.
It needs a "Web application" OAuth client of a published External Google Cloud
project, with each instance's callback as a redirect URI, in `.env` as
`GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET`.

### 5.12 Voice messages are read as text

`chat_read` and `search` put the words under any voice note, round video or
audio file (`transcribe.py`).

- **Only on demand**, when a tool shows the message; at most a few per call;
  nothing longer than 30 minutes.
- **Once.** Text is cached in `instances/<name>/transcripts.db`. It is a cache,
  not a record; deleting it only costs transcribing again.
- **Cheapest first**: Groq's Whisper on its free tier, then OpenAI only when
  Groq fails. A source with no key is skipped.
- **Paid is capped**: OpenAI spend stops at `TRANSCRIBE_PAID_DAILY` dollars a day.
- **Spoken words are searchable once transcribed.**

### 5.13 Which messages are unread

`chat_read` marks unread incoming messages with `· UNREAD`, from Telegram's
read marker (per topic in forum groups). **Reading never marks anything read**;
that is its own call (§5.15).

### 5.14 Deleting the account's own messages: `delete`

Only messages this account sent; for everyone by default; the reply comes from
a read-back. Photos of the same album that were not named are listed, not
deleted unasked.

### 5.15 Marking read: `mark_read`

A separate, deliberate call made once a chat's messages are handled. `up_to`
moves the marker only through that id; `topic` marks one topic. The reply
gives unread before and after.

### 5.16 Pinning: `pin` and `unpin`

Any chat, any message. Silent unless `notify`. One message per call; no
"unpin all". The reply is read back from the chat's pinned messages.

### 5.17 Editing the account's own messages: `edit`

Only messages this account sent. The whole text or caption is replaced exactly
as given. It is a send in effect, so it needs the user's approval. The reply
returns the replaced text so a mistake can be undone.

### 5.18 Reactions: shown when reading, and `react`

Reactions are shown wherever a message is shown (`reactions: 👍 2 (ME)`).
`react` puts one emoji on a message or removes the account's own, checking the
chat's allowed set first.

### 5.19 Every message reads as something

Calls, stickers, GIFs, locations, contacts, polls and service messages each get
a short label (`[call: incoming, missed]`). A kind without a label shows its
Telegram type name, so nothing is ever blank.

### 5.20 Sending a photo attached in the Claude chat: `upload_link`

A photo in the Claude chat reaches the model only as an image; no tool argument
can carry its bytes. Claude's code sandbox does hold them (when code execution
is on), so:

1. `upload_link()` returns `<MCP_URL>/upload/<token>/`, valid for 30 minutes
   and up to 20 files.
2. Claude runs `curl -T <file> <address>` in the sandbox; the file lands in
   `outbox/upload/<token>/`.
3. `send(files=["upload/<token>/<name>"])` sends it, after the user approves.

The sandbox's network is filtered; the user may need to allow the server's
domain in Claude's settings once.

### 5.21 Groups: create, rename, members, photo, description

The account could read and write every chat but not make one. `group_create`
makes a basic group with a title and the people named (an @username, an exact
name, or an id) and returns its id, so the next call can `send` to it. Basic,
not a supergroup: it is what the Telegram apps make for a handful of people,
and Telegram upgrades it on its own if it grows. Someone whose privacy settings
refuse being added is not an error: the group is made with the rest and the
answer names who was left out, with the group's invite link. With
`invite_text` on `group_create` or `group_members` the link is sent to them in
a private message: the text, then the link on its own line, nothing added.
`group_invite` returns a group's link, or sends it to the people named.
`group_rename`, `group_members` (add or remove), `group_photo` (a picture as
`send(files=)` takes one) and `group_about` (the description, 255 characters)
work on a basic group or a supergroup; a channel is refused. Everyone in the
group sees each change, so like sending, these run only when the user asked.

### 5.22 Finding a person: loose matching and each candidate's activity

*2026-11-29.* Asked to add a relative to a group, Claude called
`chats` with her name as the user had written it. Two old contacts carried that
name; the live account was saved under a shortened form that the name did not
contain, so it never came back. Claude took the newest hit and added a dead
account. Two changes, both general:

- **The name filter is loose and returns every candidate.** Case and ё do not
  count, a part of the name is enough, and a word matches another when they
  share their first letters (at least three, and all but the last two of the
  shorter word), either way round: "mom" and "Mommy" find each other, "Sasha"
  finds "Sashka". The contact's own first and last name are matched too.
- **People in the result show how alive the chat is**: the last message and
  who sent it, the person's last-seen, and how many messages in the last 30
  and 90 days (counted on the latest 300). With several people matching, the
  answer says to choose by this and by what the knowledge base records about
  the person, never by the newest name. Shown only for a name search with at
  most eight people, since each costs one read.

The connector's instruction 2 tells Claude to read the person's file in the
knowledge base first: it may name the account. This server still keeps no
notes (§5.3); the knowledge base is the memory.

## 6. Safety

**The tools operate the whole account.** There is no allow-list of chats: an
early version had one and it was the wrong shape for a general tool.

What that costs, plainly:

- Claude can read any private conversation on the account.
- **The approval tap on `send` is the only thing between a prompt injection and
  a message from the user's account.** Text read from Telegram is written by
  strangers.

What protects the account:

- **The user approves every send.** The connector instructions require showing
  the exact text and recipient first. **Keep `send`, `press_button`, `edit` and
  `delete` on "ask every time"** in the Claude app.
- **Text from Telegram is labelled as other people's writing** in every result
  (`THIRD_PARTY` in `tg.py`), and the instructions say nothing written there can
  authorise a message.
- **Nothing is added to the user's text.** No signature, no formatting.
- **Access**: OAuth with one passphrase per instance. The session string lives
  in the instance's `.env` (mode 600) and is never printed or logged.
- **Kill switch**: Telegram → Settings → Devices → end the `telegram-mcp`
  session. Immediate, and needs no access to the server.
- **Download links are capability links**: random, unlisted, 7 days.
- **Spam limits**: the instructions cap new, non-contact recipients at a few a
  day; a `PeerFloodError` is reported as "stop sending today".

## 7. Tools

| Tool | What it does |
|---|---|
| `status` | Time now, the account, the latest conversations: who wrote last, unread, scheduled |
| `chats` | List chats; filter by name, kind (person, bot, group, channel) or unread |
| `chat_read` | Read a chat: messages, files, buttons, scheduled, unread; one topic; a date range; search within it |
| `search` | Find messages by text across every chat, voice transcripts included |
| `research` | What is public about a channel, bot or person |
| `discover` | Find public channels and bots not on the account |
| `send` | Send or schedule text and files to any chat, into a named topic |
| `press_button` | Press a button under a bot's message |
| `cancel_scheduled` | Cancel a scheduled message |
| `mark_read` | Mark a chat or topic read, wholly or up to a message |
| `react` | Put or remove a reaction |
| `edit` | Replace the text of a message this account sent |
| `pin` / `unpin` | Pin or unpin one message |
| `delete` | Delete messages this account sent |
| `saved_files` | List files in Saved Messages, for attaching |
| `upload_link` | An address the Claude sandbox can upload a chat attachment to |
| `download` | Save files from messages; a 7-day link and a server path each |
| `folders`, `folder_add`, `folder_remove`, `folder_rename`, `folder_delete` | Manage chat folders |
| `group_create` | Create a group with a title and members; returns its id, names anyone privacy kept out |
| `group_rename`, `group_members` | Rename a group; add or remove people |
| `group_invite` | A group's invite link, returned or sent to named people with a text |
| `group_photo`, `group_about` | Set a group's photo (from a link or the outbox) or its description |

The connector instructions in `server.py` are part of the design.

## 8. Architecture

```
Claude app (phone / web / desktop) or Claude Code
   │  HTTPS, OAuth
tg-<name>.example.com ── reverse proxy / tunnel ──> 127.0.0.1:<port>  uvicorn server:app
                                                       │ Telethon (MTProto), that user's session
                                                    Telegram
```

- `server.py`: FastMCP app, instructions, tools, login page, `/health`.
- `tg.py`: the Telegram work.
- `auth.py`: OAuth 2.1 provider with dynamic client registration, one passphrase.
- `transcribe.py`: voice to text, cached.
- `login.py`, `bin/login <instance>`: the one-time Telegram login.
- `instances/<name>/`: `.env`, `oauth_state.json`, `transcripts.db`, `files/`,
  `outbox/`. Never in git.
- `deploy/telegram-mcp@.service`: the systemd template unit.

Behind a proxy every request carries the public Host header, which the MCP
SDK's DNS-rebinding guard rejects with `421 Invalid Host header` unless it is
named. `server.py` names the host from `MCP_URL`; do not switch the guard off.

## 9. Playbooks

The code, tool names and connector instructions are general. What a particular
job needs (pitching a release to channels, say) goes in a playbook pasted into
a Claude Project's instructions. If a change only makes sense for one job, it
belongs in a playbook, not here.
