#!/usr/bin/env python3
"""Save Nosa's Grok Bot webhook URL and Bearer key locally with user-only permissions."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import urlparse


def t3_home() -> Path:
    env_home = os.environ.get("T3CODE_HOME", "").strip()
    if env_home:
        return Path(env_home).expanduser()
    return Path.home() / ".t3"


def restrict_permissions(path: Path) -> None:
    if os.name == "nt":
        ps = (
            f"$p = '{str(path).replace(chr(39), chr(39) * 2)}'; "
            "$acl = Get-Acl -LiteralPath $p; "
            "$acl.SetAccessRuleProtection($true, $false); "
            "$id = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name; "
            "$rule = New-Object System.Security.AccessControl.FileSystemAccessRule($id, 'FullControl', 'Allow'); "
            "$acl.SetAccessRule($rule); "
            "Set-Acl -LiteralPath $p -AclObject $acl"
        )
        subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps],
            check=True,
            capture_output=True,
            text=True,
        )
    else:
        os.chmod(path, 0o600)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Save Grok Bot webhook URL and key from files into ~/.t3/userdata/secrets/grokbot-webhook.json."
    )
    parser.add_argument("--url-file", required=True, help="Path to file containing the webhook URL.")
    parser.add_argument("--key-file", required=True, help="Path to file containing the webhook Bearer key.")
    args = parser.parse_args()

    url = Path(args.url_file).read_text(encoding="utf-8-sig").strip()
    key = Path(args.key_file).read_text(encoding="utf-8-sig").strip()

    match = re.match(r"^(?:authorization:\s*)?bearer\s+(.+)$", key, flags=re.IGNORECASE)
    if match:
        key = match.group(1).strip()

    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise SystemExit("Webhook URL must be a valid http:// or https:// URL.")
    if not key:
        raise SystemExit("Webhook key cannot be empty.")

    secret_dir = t3_home() / "userdata" / "secrets"
    secret_dir.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        os.chmod(secret_dir, 0o700)

    config_path = secret_dir / "grokbot-webhook.json"
    payload = {
        "url": url,
        "key": key,
        "updatedAt": datetime.now(timezone.utc).isoformat(),
    }
    config_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    restrict_permissions(config_path)

    print(
        f"Saved Grok Bot webhook config to {config_path} "
        f"(host={parsed.hostname}, keyLength={len(key)})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
