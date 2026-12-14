---
name: dot-bridge
description: Send events, messages, reminders, tasks, or replies from T3 Code (or any agent across Nosa's fleet) to Nosa's Dot (ChatGPT) via webhook, including T3 thread ID and environment ID metadata so Dot can read or reply back into the exact same T3 Code thread via T3 MCP. Use whenever Nosa asks to notify Dot, send a T3 event to Dot, send Dot a reminder/note/task, hand off a follow-up to Dot, or reply to a Dot message.
---

# Dot Bridge (T3 Code <-> Dot)

Nosa connects his T3 Code agents and Dot using a webhook for outbound T3 -> Dot events and Dot's native T3 Code MCP tools for Dot -> T3 replies:

- **T3 Code -> Dot**: `scripts/send_to_dot.py` POSTs to Dot's `"T3 Code Inbox"` webhook routine and automatically attaches `ThreadId` (from `$T3CODE_THREAD_ID`) and `EnvironmentId` (from `~/.t3/userdata/environment-id`) so Dot knows which thread sent the event.
- **Dot -> T3 Code**: Because Dot already has access to Nosa's T3 Code MCP server, Dot can read the thread with `t3_thread_read` and reply directly back into that exact thread using `t3_thread_send` with `threadId` and `environmentId`.

## Send an event, message, or reminder to Dot

Run `scripts/send_to_dot.py` (relative to this skill's directory; use `python3` on Linux if `python` is unavailable):

```text
python scripts/send_to_dot.py --type event --message "All 3 dental intake forms are submitted and confirmed."
```

To request a reply routed back into your current T3 Code thread:

```text
python scripts/send_to_dot.py --type message --expect-reply --thread-title "Short Thread Title" --message "Check my calendar for tomorrow and reply back here."
```

### Flags
- `--message`, `-m`: Event, message, reminder, task, or reply text (or pass `-` / pipe stdin).
- `--type`, `-t`: `message` (default), `event`, `reminder`, `task`, or `reply`.
- `--thread-id`: Explicit T3 Code thread ID (auto-detected from `$T3CODE_THREAD_ID` when omitted).
- `--environment-id`: Explicit T3 Code environment ID (auto-detected from `~/.t3/userdata/environment-id` when omitted).
- `--thread-title`: Optional short label for the originating thread.
- `--expect-reply`: Explicitly instructs Dot to send its reply back into the originating thread via `t3_thread_send`.
- `--from`: Custom sender label (defaults to `T3 Code (<hostname>)`).
- `--dry-run`: Print the payload shape and target host (never secrets) without sending an HTTP request.

## Credentials & Safety

- Credentials are stored locally outside any Git repository at `~/.t3/userdata/secrets/dot-webhook.json` (mode `0600` on Linux, current-user-only ACL on Windows).
- Never print, log, commit, or echo `dot-webhook.json` or any webhook URL/key token.
- If `dot-webhook.json` is missing on a machine, collect the Webhook URL (and optional Webhook Key / Bearer token) via `request_secret` (`delivery: "file"`) and run:

```text
python scripts/configure_dot_webhook.py --url-file "<url-file>" --key-file "<key-file>"
```

If Dot's webhook uses a URL-only token (no separate key), omit `--key-file`. You can also customize `--auth-header`, `--auth-prefix`, or `--payload-field` (defaults: `Authorization`, `Bearer `, and `context`).
