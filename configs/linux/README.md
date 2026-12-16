# Linux Fleet Box Configuration Guide

Standard setup guide for headless Linux machines in Nosa's fleet (such as
`shitbook` and `ewaste`, or any new Linux host joining the fleet).

Commands below use Ubuntu/Debian (`apt`) as concrete examples because existing
fleet Linux boxes run Ubuntu LTS, while the underlying architecture
(`systemd`, `logind`, OpenSSH, Tailscale, `gnome-keyring`, `terminaltings`) is
distro-agnostic—substitute your distro's package manager (`dnf`, `pacman`,
etc.) where needed.

See [agentshi/FLEET.md](../../agentshi/FLEET.md) for the live fleet inventory
and SSH mesh records, and [configs/windows/README.md](../windows/README.md) for
the Windows counterpart.

---

## 1. Base Host, Account, Power & Memory Hygiene

### Standard conventions
- **Account:** `nosa` with home `/home/nosa`.
- **Repo location:** `/home/nosa/.config/terminaltings` (never inside OneDrive,
  Google Drive, Dropbox, or any file-sync folder).
- **Keep base packages patched:** enable automatic security updates where
  supported (on Ubuntu/Debian, `unattended-upgrades`).

### Always-awake & lid-closed behavior (laptops)
Headless laptops (like `shitbook` and `ewaste`) should stay online when the lid
is closed. Prefer a drop-in file under `/etc/systemd/logind.conf.d/` so OS
upgrades do not overwrite `/etc/systemd/logind.conf`:

```bash
sudo mkdir -p /etc/systemd/logind.conf.d
sudo tee /etc/systemd/logind.conf.d/99-always-awake.conf >/dev/null <<'EOF'
[Login]
HandleLidSwitch=ignore
HandleLidSwitchExternalPower=ignore
HandleLidSwitchDocked=ignore
IdleAction=ignore
EOF
sudo systemctl restart systemd-logind
```

Keep unattended laptops plugged in with clear vents and airflow. Preventing
sleep does not protect against battery drain or power loss.

### Swap / zram & OOM resilience (high priority)
AI agents, builds, and background services can spike memory—especially on
lower-RAM hosts (for example, `ewaste` has ~6.7 GiB RAM and `shitbook` has
~14 GiB RAM, and both carry a 4 GiB `/swap.img`).

- Ensure at least **4 GiB of swap** (swapfile or `zram-generator` / `zram`) is
  active so temporary spikes degrade gracefully instead of triggering the OOM
  killer.
- Check current memory and swap:
  ```bash
  free -h
  swapon --show
  ```
- Keep OOM protection on critical user services like `t3code.service` (see
  Section 5).

---

## 2. Networking, Tailscale, SSH Mesh & Firewall

### Tailscale
1. Install Tailscale and join the tailnet so `tailscaled.service` starts
   automatically at boot:
   ```bash
   sudo systemctl enable --now tailscaled
   sudo tailscale up
   ```
2. **Tailscale Serve convention:** bind local web apps and T3 Code to loopback
   (`127.0.0.1`) and expose them inside the tailnet via persistent
   `tailscale serve` routes—never `0.0.0.0` unless explicitly required.
   ```bash
   # Example: expose local T3 Code on HTTPS 443 (tailnet only)
   tailscale serve --bg http://127.0.0.1:3773
   tailscale serve status
   ```
   Leave Tailscale **Funnel off** by default; only enable Funnel on a specific
   port when a service is intentionally public.

### OpenSSH server & fleet mesh
1. Ensure OpenSSH server is installed and enabled at boot (`ssh.socket` or
   `sshd.service`).
2. Enforce strict permissions on `/home/nosa/.ssh`:
   ```bash
   chmod 700 ~/.ssh
   chmod 600 ~/.ssh/authorized_keys
   ```
3. Harden `/etc/ssh/sshd_config.d/99-fleet.conf` (key-only auth, no root
   password login) and **always validate with `sudo sshd -t`** while keeping an
   active SSH session open before reloading `ssh`:
   ```text
   PasswordAuthentication no
   KbdInteractiveAuthentication no
   PubkeyAuthentication yes
   PermitRootLogin no
   ```
4. **Join `NOSA SSH MESH`:**
   - Generate a dedicated `ed25519` keypair for the new host and back up the
     private key in the 1Password **Private** vault (never commit private keys
     to Git).
   - Add the host's public key, Tailscale IP, host key, and vault item metadata
     to [configs/ssh/fleet.json](../ssh/fleet.json), update
     [configs/ssh/authorized_keys](../ssh/authorized_keys) and
     [configs/ssh/known_hosts](../ssh/known_hosts), and merge the
     `BEGIN NOSA SSH MESH` / `END NOSA SSH MESH` block into `~/.ssh/config`.

### Optional firewall hardening (UFW)
If you enable `ufw`, **allow Tailscale and SSH before enabling** so you never
lock yourself out:

```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow in on tailscale0
# Optional: keep LAN SSH reachable if you administer locally
# sudo ufw allow 22/tcp
sudo ufw enable
sudo ufw status verbose
```

---

## 3. Sudo & 1Password Conventions

- Fleet Linux accounts (`nosa`) use **`NOPASSWD` sudo** for authorized local
  and remote administration. Preserve this policy rather than weakening or
  rewriting sudoers ad hoc.
- **Gotcha:** probe passwordless sudo with `sudo -n -- true`, **not**
  `sudo -n -v` (which can prompt for a password even when `sudo -n -- true`
  succeeds).
- Store the machine's backup sudo password in the 1Password **Private** vault
  as a concealed `password` field in an item named `<host> sudo passwd` (empty
  note body), then register its field reference in
  [agentshi/skills/sudo-access-1password/references/hosts.json](../../agentshi/skills/sudo-access-1password/references/hosts.json).
- When a password is ever required, the `sudo-access-1password` skill retrieves
  only that concealed field via **Newera** (the verified 1Password desktop
  access point) and pipes it over stdin—never print passwords, put them in
  `argv`/env vars, or write them to disk.

---

## 4. Headless Keyring / Secret Service (`org.freedesktop.secrets`)

### Why this is needed
Windows (Credential Manager) and macOS (Keychain) provide a built-in OS vault
to every program. On Linux, tools like the Google Colab CLI, Python `keyring`,
`libsecret`/`secret-tool`, VS Code, and `git-credential-libsecret` talk to the
**Secret Service D-Bus API (`org.freedesktop.secrets`)**, which is normally
unlocked by a graphical desktop login. Over SSH or in background `systemd` / T3
Code sessions there is no GUI login, so those tools hang waiting on a password
dialog or fail with `NoKeyringError`.

### Comparing the three headless options

| Option | How it works | Pros | Trade-offs |
| --- | --- | --- | --- |
| **`gnome-keyring` (headless unlock)** *(fleet default)* | Runs `gnome-keyring-daemon` as a lingering `systemd --user` service exposing `org.freedesktop.secrets` over D-Bus, with a `0600` default keyring initialized unlocked. | **Universal compatibility.** Every app speaking standard Linux Secret Service (Colab CLI, Python `keyring`, `secret-tool`, Electron/VS Code, Git) works out of the box. | No separate passphrase at rest—security relies on Linux `0600` file permissions, SSH key-only auth, and optional disk encryption (LUKS), matching `~/.ssh/` private keys. |
| **`pass` (GPG-backed store)** | Stores each secret as a GPG-encrypted file under `~/.password-store/`. Needs a bridge (e.g., `pass-secret-service`) to speak D-Bus Secret Service. | Strong encryption at rest; clean file-per-secret model; great for `docker-credential-pass`. | Extra D-Bus plumbing, and the same headless catch-22: either the GPG key is passwordless/cached, or you must unlock it manually after every reboot. |
| **File-backed keyring** (`keyrings.alt` / tool-local files) | Skips D-Bus and daemons; Python `keyring` reads/writes `~/.local/share/python_keyring/`. | Zero daemon setup. | **Python-only** (non-Python apps still break); encrypted files still can't unlock unattended after reboot, while plaintext files give the same security posture as headless `gnome-keyring` with worse compatibility. |

### Fleet default setup: headless `gnome-keyring`
Verified on `shitbook`:

1. **Install packages** (Ubuntu/Debian example; install `gnome-keyring` and
   `libsecret` tools on other distros):
   ```bash
   sudo apt update && sudo apt install -y gnome-keyring libsecret-tools dbus-user-session
   ```
2. **Enable lingering** (required so the user D-Bus and keyring daemon start at
   boot without a GUI login):
   ```bash
   sudo loginctl enable-linger nosa
   ```
3. **Create a persistent, headless default keyring** (`0700`/`0600`) so tools
   never block on an interactive unlock prompt:
   ```bash
   mkdir -p ~/.local/share/keyrings
   chmod 700 ~/.local/share/keyrings
   printf 'login\n' > ~/.local/share/keyrings/default
   chmod 600 ~/.local/share/keyrings/default
   ```
   Initialize `~/.local/share/keyrings/login.keyring` as an unlocked (empty
   password) keyring if one does not already exist (with `chmod 600`), then
   ensure `gnome-keyring-daemon.service` starts under `default.target` (the
   stock unit only targets `graphical-session-pre.target`, which never runs on
   a headless server):
   ```bash
   mkdir -p ~/.config/systemd/user/default.target.wants
   ln -sf /usr/lib/systemd/user/gnome-keyring-daemon.service \
     ~/.config/systemd/user/default.target.wants/gnome-keyring-daemon.service
   systemctl --user daemon-reload
   systemctl --user enable --now gnome-keyring-daemon.socket gnome-keyring-daemon.service
   ```
   *(If your distro places the unit in `/usr/share/systemd/user/` or
   `/etc/systemd/user/`, point the symlink there instead.)*
4. **Ensure `DBUS_SESSION_BUS_ADDRESS` is set** in SSH/non-interactive shells
   if your distro doesn't export it automatically via PAM:
   ```bash
   export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
   export DBUS_SESSION_BUS_ADDRESS="${DBUS_SESSION_BUS_ADDRESS:-unix:path=${XDG_RUNTIME_DIR}/bus}"
   ```
5. **Verify persistence across a daemon restart:**
   ```bash
   printf 'ok-test' | secret-tool store --label="fleet-smoke" service fleet-smoke user nosa
   systemctl --user restart gnome-keyring-daemon.service
   secret-tool lookup service fleet-smoke user nosa   # should print: ok-test
   secret-tool clear service fleet-smoke user nosa
   ```

---

## 5. Systemd User Services, T3 Code & Headless Desktop

### User lingering (required)
Always enable lingering so user services start on boot and keep running after
SSH disconnects:

```bash
sudo loginctl enable-linger nosa
loginctl show-user nosa -p Linger   # expect: Linger=yes
```

Inspect user services and logs with:

```bash
systemctl --user list-unit-files --type=service --state=enabled
systemctl --user status t3code.service
journalctl --user -u t3code.service -n 100 --no-pager
```

### T3 Code headless boot service
1. Install T3 Code (`t3`, typically in `~/.local/bin/t3`) and link the
   environment once interactively:
   ```bash
   t3 connect
   ```
2. Install and enable T3's native Linux user service:
   ```bash
   t3 service install
   systemctl --user enable --now t3code.service
   ```
3. Verify the unit (e.g., `~/.config/systemd/user/t3code.service`) runs
   `t3 __service-launcher` with `Restart=always`, logs to
   `~/.t3/userdata/logs/boot-service.log`, and includes OOM protection so heavy
   agent builds do not kill the T3 server (`OOMPolicy=continue`,
   `MemoryLow=1536M`, `ManagedOOMPreference=avoid`).
4. Expose T3 Code privately on the tailnet with `tailscale serve` (Section 2).

### Optional headless virtual X11 desktop (`Xvfb` + `openbox`)
Both `shitbook` and `ewaste` run a lightweight virtual display (`DISPLAY=:99`)
so headless browser / GUI agent workflows work cleanly without a physical
screen. Install `xvfb` and `openbox`, then add two user units under
`~/.config/systemd/user/`:

`agent-desktop-xvfb.service`:
```ini
[Unit]
Description=Virtual X11 display (:99) for agent-desktop

[Service]
Type=simple
ExecStart=/usr/bin/Xvfb :99 -screen 0 1920x1080x24 -ac -nolisten tcp
Restart=always
RestartSec=2

[Install]
WantedBy=default.target
```

`agent-desktop-wm.service`:
```ini
[Unit]
Description=Openbox window manager on :99 for agent-desktop
After=agent-desktop-xvfb.service
Requires=agent-desktop-xvfb.service

[Service]
Type=simple
Environment=DISPLAY=:99
ExecStartPre=/bin/sh -c 'for i in $(seq 1 30); do [ -S /tmp/.X11-unix/X99 ] && exit 0; sleep 0.2; done; exit 1'
ExecStart=/usr/bin/openbox
Restart=always
RestartSec=2

[Install]
WantedBy=default.target
```

Enable both:
```bash
systemctl --user daemon-reload
systemctl --user enable --now agent-desktop-xvfb.service agent-desktop-wm.service
```

---

## 6. Terminal Setup, Dev Tooling & AI Agents

### Core CLI & terminal stack
Install the standard shell and CLI utilities:
- **Shell & multiplexer:** `tmux` (configured by
  [configs/.tmux.conf](../.tmux.conf)), `ble.sh` (configured by
  [configs/.blerc](../.blerc)), and **Oh My Posh** (theme at
  [configs/terminal.omp.json](../terminal.omp.json)).
- **Utilities:** `git`, `gh` (GitHub CLI), `curl`, `jq`, `ripgrep` (`rg`),
  `btop`, and build essentials (`build-essential` / compiler toolchain when
  building native packages).

### Critical `~/.bashrc` load order (high priority)
Two subtle Linux shell bugs break SSH automation and terminal prompts if
ordered wrong:

1. **Non-interactive SSH `PATH`:** Ubuntu's default `~/.bashrc` exits early for
   non-interactive shells (`case $- in *i*) ;; *) return;; esac`). Put
   `$HOME/.local/bin` **above** that guard so `ssh host <cmd>` finds `t3`,
   `uv`, `claude`, `codex`, and `agy`:
   ```bash
   # Above the interactive-only guard:
   case ":$PATH:" in
     *":$HOME/.local/bin:"*) ;;
     *) export PATH="$HOME/.local/bin:$PATH" ;;
   esac
   ```
2. **`ble.sh` + Oh My Posh ordering:** inside the interactive section of
   `~/.bashrc`, load `ble.sh` early with `--noattach`, initialize `nvm`,
   `pnpm`, and `oh-my-posh`, and call `ble-attach` **last**:
   ```bash
   # Early in interactive ~/.bashrc:
   [[ $- == *i* ]] && [ -f /usr/share/blesh/ble.sh ] && source -- /usr/share/blesh/ble.sh --noattach

   # ... nvm, pnpm, aliases, completions ...

   # Prompt (using terminaltings theme):
   if command -v oh-my-posh >/dev/null 2>&1 && \
      [ -f "$HOME/.config/terminaltings/configs/terminal.omp.json" ]; then
     eval "$(oh-my-posh init bash --config "$HOME/.config/terminaltings/configs/terminal.omp.json")"
   fi

   # Must be the final line of ~/.bashrc:
   [[ ${BLE_VERSION-} ]] && ble-attach
   ```

### Language runtimes
- **Node.js + `pnpm`:** install Node via `nvm` (or a system Node LTS) and
  enable **`pnpm`** (fleet default JS/TS package manager).
- **Python + `uv`:** install system `python3` and `uv` (`~/.local/bin/uv`) for
  fast isolated Python environments and tools.

### AI agent stack
Install every agent CLI you use on the box **before** (or right before
re-running) `scripts/install.py` so their config directories exist and receive
the shared `AGENTS.md` and skills:
- **T3 Code** (`t3`) + `t3 connect` + `t3code.service`
- **Antigravity** (`agy` CLI + T3 Code Antigravity provider)
- **Claude Code** (`claude`)
- **Codex CLI** (`codex`)
- **OpenCode** (`opencode`)
- **Gemini CLI** (`gemini`, if used standalone alongside Antigravity)

---

## 7. `terminaltings` Bootstrap & Per-Machine Secrets

1. Clone `terminaltings` outside any sync directory:
   ```bash
   git clone <terminaltings-repo-url> ~/.config/terminaltings
   ```
2. Run the cross-platform installer (and re-run it after every `git pull`):
   ```bash
   python3 ~/.config/terminaltings/scripts/install.py
   ```
   This backs up overwritten files to `~/.terminaltings-backups/<timestamp>`,
   writes a deployment manifest to `~/.agents/deployments/terminaltings.json`,
   and installs:
   - Global `AGENTS.md` / `CLAUDE.md` and shared skills (`sudo-access-1password`,
     `grokbot-bridge`) into `~/.agents`, `~/.codex`, `~/.claude`, `~/.gemini`,
     `~/.config/opencode`, and every `~/.t3/userdata/providers/antigravity/*`
     home.
   - Global Git defaults (`~/.gitconfig` `[include]` preserving local
     credentials and signing keys).
   - `~/.blerc`, `~/.tmux.conf`, and Oh My Posh path updates in `~/.bashrc`.
   *(Note: `install.py` does not prune skills that were later deleted from the
   repo; remove obsolete skill directories manually if a skill is retired.)*
3. **Per-machine secrets (stay outside Git):**
   - `grokbot-bridge`: configure `~/.t3/userdata/secrets/grokbot-webhook.json`
     (`chmod 600`) using `configure_grokbot_webhook.py` from the
     `grokbot-bridge` skill.
   - Sign in to `gh auth login`, agent CLIs, and any keyring-backed CLI tools
     (e.g., `colab whoami`).

---

## 8. New-Box Verification Checklist & Recovery

Run these checks from both the new Linux host and another fleet host (like
`newera` or `godseye`) before calling the box ready:

```bash
# 1. Power, swap, and lingering
grep -E '^(HandleLidSwitch|IdleAction)' /etc/systemd/logind.conf /etc/systemd/logind.conf.d/* 2>/dev/null
free -h && swapon --show
loginctl show-user nosa -p Linger

# 2. Sudo policy (never use sudo -n -v as the probe)
sudo -n -- true && echo "NOPASSWD OK"

# 3. Non-interactive SSH PATH & core tools (run from another fleet host)
ssh <newhost> 'which git gh tmux node pnpm python3 uv t3 claude codex opencode agy'

# 4. Headless keyring persistence across daemon restart
printf 'ok' | secret-tool store --label="check" service fleet-check user nosa
systemctl --user restart gnome-keyring-daemon.service
secret-tool lookup service fleet-check user nosa
secret-tool clear service fleet-check user nosa

# 5. Systemd user services & Tailscale Serve
systemctl --user is-active t3code.service gnome-keyring-daemon.service
tailscale status --self
tailscale serve status

# 6. terminaltings deployment manifest
cat ~/.agents/deployments/terminaltings.json
```

### Recovery & rollback notes
- **`terminaltings` edits:** prior versions of every file replaced by
  `install.py` are saved under `~/.terminaltings-backups/<timestamp>/`.
- **SSH changes:** keep `.pre-mesh-<timestamp>` backups beside modified SSH
  files and always test `sudo sshd -t` before restarting SSH.
- **Private keys & sudo password:** stored in the 1Password **Private** vault;
  never store them in `terminaltings`.
