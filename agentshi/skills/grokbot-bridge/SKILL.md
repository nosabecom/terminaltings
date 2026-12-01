---
name: grokbot-bridge
description: Send messages, reminders, tasks, or replies from T3 Code (or any agent across Nosa's fleet) to Nosa's Grok Bot via webhook, including T3 thread ID metadata so Grok Bot can reply back into the exact same T3 Code thread. Use whenever Nosa asks to notify Grok Bot, send Grok Bot a reminder/note/task, hand off a follow-up to Grok Bot, or reply to a Grok Bot message.
---

# Grok Bot Bridge (T3 Code <-> Grok Bot)

Nosa connects his T3 Code agents and Grok Bot using native dual webhooks with thread-aware routing:

- **T3 Code -> Grok Bot**: `scripts/send_to_grokbot.py` POSTs to Grok Bot's `"T3 Code Inbox"` webhook routine and automatically attaches `ThreadId` (from `$T3CODE_THREAD_ID`) and `EnvironmentId` (from `~/.t3/userdata/environment-id`) so Grok Bot knows which thread sent the message.
- **Grok Bot -> T3 Code**: Grok Bot POSTs to Nosa's T3 Code `"Grok Bot Inbox"` webhook. When Grok Bot includes `"reply_to_thread_id"` (and optional `"environment_id"`), the `"Grok Bot Inbox"` agent forwards Grok Bot's reply directly back into that originating thread via `t3_thread_send`.

## Send a message or reminder to Grok Bot

Run `scripts/send_to_grokbot.py` (relative to this skill's directory; use `python3` on Linux if `python` is unavailable):

```text
python scripts/send_to_grokbot.py --type reminder --message "Remind Nosa to install kexec-tools on shitbook when he gets home."
```

To request a reply routed back into your current T3 Code thread:

```text
python scripts/send_to_grokbot.py --type message --expect-reply --thread-title "Short Thread Title" --message "Check my calendar for tomorrow and reply back here."
```

### Flags
- `--message`, `-m`: Message, reminder, task, or reply text (or pass `-` / pipe stdin).
- `--type`, `-t`: `message` (default), `reminder`, `task`, or `reply`.
- `--thread-id`: Explicit T3 Code thread ID (auto-detected from `$T3CODE_THREAD_ID` when omitted).
- `--environment-id`: Explicit T3 Code environment ID (auto-detected from `~/.t3/userdata/environment-id` when omitted).
- `--thread-title`: Optional short label for the originating thread.
- `--expect-reply`: Explicitly instructs Grok Bot to send its reply back into the originating thread via the T3 Code Inbox webhook.
- `--from`: Custom sender label (defaults to `T3 Code (<hostname>)`).

## Credentials & Safety

- Credentials are stored locally outside any Git repository at `~/.t3/userdata/secrets/grokbot-webhook.json` (mode `0600` on Linux, current-user-only ACL on Windows).
- Never print, log, commit, or echo `grokbot-webhook.json` or any webhook URL/key token.
- If `grokbot-webhook.json` is missing on a machine, collect the Webhook URL and Webhook Key via `request_secret` (`delivery: "file"`) and run:

```text
python scripts/configure_grokbot_webhook.py --url-file "<url-file>" --key-file "<key-file>"
```
