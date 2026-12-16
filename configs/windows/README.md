# Windows Fleet Box Configuration Guide

Standard setup guide for Windows machines in Nosa's fleet (such as `newera`
and `godseye`, or any new Windows desktop/laptop joining the fleet).

For Godseye's machine-specific startup inventory, Sunshine Tailnet web gateway,
and rollback backup paths, see [GODSEYE.md](GODSEYE.md). For the Linux
counterpart, see [configs/linux/README.md](../linux/README.md), and for the
live SSH mesh inventory see [agentshi/FLEET.md](../../agentshi/FLEET.md).

---

## 1. Base Host, Architecture & Storage Hygiene

### Standard conventions
- **Never place Git repositories inside OneDrive, Google Drive, Dropbox, or any
  cloud-sync folder.** Keep `terminaltings` and project repos in local paths
  such as `C:\Users\<user>\codenshit\terminaltings`,
  `C:\Users\<user>\source\terminaltings`, or `C:\codenshit\terminaltings`.
- **Watch CPU architecture:** fleet Windows boxes span both **x64** (e.g.,
  `godseye`, NVIDIA RTX 4060) and **ARM64** (e.g., `newera`). Use `winget` or
  architecture-matched installers for Python, Node, PowerShell, and drivers.
- **Secrets / keyring:** Windows Credential Manager (DPAPI) works out of the
  box for Git Credential Manager, Python `keyring`, and CLI tools—unlike
  headless Linux, no extra Secret Service daemon is needed.

---

## 2. Always-Awake & Headless Laptop Power Setup

For any Windows laptop or always-on host that stays reachable with the lid
closed (like `godseye`), run [Set-AlwaysAwake.ps1](Set-AlwaysAwake.ps1) in an
**elevated** PowerShell window:

```powershell
powershell.exe -ExecutionPolicy Bypass -File .\configs\windows\Set-AlwaysAwake.ps1
```

What it configures on both AC and battery for the active power plan:
- Exports a `.pow` backup first under
  `C:\ProgramData\TerminalThings\PowerBackups`.
- Disables automatic sleep, hibernation, hybrid sleep, and the hidden
  unattended sleep timeout.
- Sets lid-close action to **do nothing**.

> Keep unattended laptops plugged in with clear vents and airflow. If you
> switch Windows power plans later, re-run `Set-AlwaysAwake.ps1` on the new
> plan.

---

## 3. Tailscale & OpenSSH Server Mesh

### Tailscale
1. Install Tailscale (`winget install Tailscale.Tailscale`) and confirm the
   `Tailscale` service is set to **Automatic** with **unattended mode**
   enabled so it reconnects at boot before desktop sign-in.
2. **Tailscale Serve convention:** bind local services (like T3 Code or an
   Apollo web gateway) to `127.0.0.1` and expose them inside the tailnet via
   persistent `tailscale serve` routes. Leave Funnel off unless a service is
   explicitly meant to be public.

### OpenSSH Server, `ssh-agent` & fleet mesh
1. Install Windows OpenSSH Server and set both `sshd` and `ssh-agent` to
   **Automatic** startup with restart recovery.
2. Set **PowerShell 7 (`pwsh.exe`)** as the default OpenSSH shell:
   ```powershell
   New-ItemProperty -Path 'HKLM:\SOFTWARE\OpenSSH' -Name DefaultShell `
     -Value 'C:\Program Files\PowerShell\7\pwsh.exe' -PropertyType String -Force
   ```
   *(Adjust the path if `pwsh.exe` is installed per-user, e.g. under
   `AppData\Local\Programs\PowerShell\current\pwsh.exe`.)*
3. **Authorized keys for Administrator accounts:** Windows OpenSSH reads
   `C:\ProgramData\ssh\administrators_authorized_keys` (not
   `~/.ssh/authorized_keys`) for accounts in the local `Administrators` group.
   Its ACL **must** allow only `SYSTEM` and `Administrators` (no inheritance or
   other principals).
4. **Join `NOSA SSH MESH`:**
   - Generate or load a dedicated `ed25519` keypair for the host, back up the
     private key in the 1Password **Private** vault (never commit private keys),
     and add encrypted keys to the Windows `ssh-agent` if needed.
   - Register the host's public key, Tailscale IP, host key, and vault item ID
     in [configs/ssh/fleet.json](../ssh/fleet.json), update
     [configs/ssh/authorized_keys](../ssh/authorized_keys) and
     [configs/ssh/known_hosts](../ssh/known_hosts), and merge the
     `BEGIN NOSA SSH MESH` / `END NOSA SSH MESH` block into `~/.ssh/config`.

---

## 4. 1Password Desktop & Windows Session-0 Caveat

- Install **1Password** desktop and the **1Password CLI**
  (`winget install AgileBits.1Password.CLI`) and enable CLI integration in
  1Password desktop settings.
- **Newera** is the fleet's primary verified 1Password desktop access point.
- **Session-0 caveat:** headless T3 Code tasks and background services run in
  Windows **Session 0**, while the 1Password desktop app runs in interactive
  **Session 1**. Even when 1Password is unlocked, background processes cannot
  always talk directly to it—which is why the `sudo-access-1password` skill
  includes `Invoke-DesktopSudo.ps1` on Newera to run a temporary interactive
  task when a Linux host ever needs a sudo password.

---

## 5. Headless T3 Code Startup

### Preferred: native T3 Code boot service
1. Install T3 Code (`t3`) and link the host once interactively:
   ```powershell
   t3 connect
   ```
2. Install T3 Code's native headless Windows scheduled task:
   ```powershell
   t3 service install
   ```
   This registers a headless scheduled task (for example, `t3code-godseye-nosa`
   running `conhost.exe --headless ... t3.exe __service-launcher` with logs in
   `~/.t3/userdata/logs/boot-service.log`) that brings T3 Code back on boot
   without requiring an interactive terminal window.
3. Expose T3 Code privately on the tailnet via `tailscale serve` (see
   [GODSEYE.md](GODSEYE.md) for an example HTTPS port 8443 setup when port 443
   is shared with a streaming web gateway).

### Fallback / NPX launcher scripts
If a host needs the older NPX nightly scheduled-task wrapper instead of native
`t3 service install`, use [Start-T3Code.ps1](Start-T3Code.ps1) and
[Install-T3CodeStartup.ps1](Install-T3CodeStartup.ps1) (run elevated as the
linked user; uses S4U, waits for Tailscale, and locks down `~/.t3/startup`
logs).

---

## 6. Desktop Streaming & Automation Stack (Windows)

Because Windows fleet hosts have a real desktop (and often a discrete GPU),
configure the desktop/streaming layer alongside CLI tooling:

- **Apollo (remote desktop & game/GPU streaming with built-in virtual displays):**
  - Use **Apollo** (instead of upstream Sunshine) on Windows fleet boxes: it
    includes a built-in virtual display driver so lid-closed / screen-off
    streaming works natively without a separate virtual display driver or HDMI
    dummy plug.
  - Set its Windows service to **Automatic** boot with restart recovery
    (5 s / 15 s / 60 s).
  - Expose its web UI only over Tailscale Serve (never open it to the public
    internet); see [GodseyeWebProxy.go](GodseyeWebProxy.go) and
    [GODSEYE.md](GODSEYE.md) for Godseye's earlier Sunshine `/sunshine` gateway
    pattern.
- **RustDesk (standard unattended remote desktop):**
  - Install RustDesk (`C:\Program Files\RustDesk\rustdesk.exe`) and confirm the
    `RustDesk` (`RustDesk Service`) Windows service is **Running** and set to
    **Automatic** boot so it is reachable even before desktop sign-in.
  - Configure unattended access (permanent password + direct IP access over
    Tailscale where desired) and store the RustDesk ID/password in 1Password
    outside Git.
- **Browser automation (`Helium` + OpenCode Browse):**
  - Install **Helium** with the OpenCode Browse extension configured for the
    `browse` MCP server in T3 Code.
  - *Windows quirk:* if Helium isn't visible or refuses to connect, it is often
    already running in the background—kill the background Helium process and
    reopen it.
- **Native desktop automation (`Cua` / `cua-driver`):**
  - Install/configure `cua-driver` for native desktop control (prefer
    `delivery_mode: "background"` so automation doesn't steal cursor or window
    focus).
- **GPU hosts (e.g., Godseye RTX 4060):**
  - Keep NVIDIA drivers current and verify CUDA/GPU visibility with
    `nvidia-smi`.

---

## 7. Terminal Setup, Dev Tooling & AI Agents

### Terminal & shell stack
Install the standard Windows terminal suite:
- **PowerShell 7 (`pwsh`)** + **Windows Terminal**
- **PSMux** (`winget install marlocarlo.psmux`, configured by
  [configs/.psmux.conf](../.psmux.conf))
- **Oh My Posh** (theme at [configs/terminal.omp.json](../terminal.omp.json))
- **PowerToys** (for `Microsoft.WinGet.CommandNotFound`)
- **Scoop** — install `btop4win` via Scoop (the shared profile aliases
  `btop4win` to `btop.exe` to avoid WinGet's broken theme/config path handling)
- **CLI utilities:** `git`, `gh` (GitHub CLI), `ripgrep` (`rg`), `jq`

The shared PowerShell profile at
[configs/powershell/profile.ps1](../powershell/profile.ps1) automatically:
1. Refreshes both `Machine` and `User` `PATH` variables so long-running SSH and
   PSMux panes pick up newly installed tools.
2. Loads `Microsoft.WinGet.CommandNotFound` and `PSReadLine` ListView
   predictions.
3. Initializes Oh My Posh with `configs/terminal.omp.json`.
4. Sources optional per-machine untracked settings from
   `~/.config/terminal/powershell/local.ps1`.

### Package managers & language runtimes
- **`winget`** (default Windows app installer) + **Scoop** (for `btop4win` and
  portable CLI tools).
- **Node.js + `pnpm`:** install Node via **`nvm4w`** (`C:\nvm4w\nodejs`) and
  enable **`pnpm`** (fleet default JS/TS package manager).
- **Python 3 + `uv`:** install Python 3 and **`uv`** for fast isolated Python
  environments and scripts.

### AI agent stack
Install the fleet AI agent CLIs and providers **before** (or before re-running)
`scripts/install.py` so every agent picks up the shared `AGENTS.md` and skills:
- **T3 Code** (`t3` + native boot task)
- **Antigravity** (`agy` CLI + T3 Code Antigravity provider)
- **Claude Code** (`claude`)
- **Codex CLI** (`codex`)
- **OpenCode** (`opencode`)
- **Gemini CLI** (`gemini`, if used standalone alongside Antigravity)

---

## 8. `terminaltings` Bootstrap & Per-Machine Secrets

1. Clone `terminaltings` outside OneDrive/sync folders and run the installer
   (re-run it after every `git pull`):
   ```powershell
   python scripts/install.py
   ```
   This backs up replaced files under `~/.terminaltings-backups/<timestamp>`,
   writes `~/.agents/deployments/terminaltings.json`, and installs:
   - Global `AGENTS.md` / `CLAUDE.md` and shared skills (`sudo-access-1password`,
     `grokbot-bridge`) across `~/.agents`, `~/.codex`, `~/.claude`, `~/.gemini`,
     `~/.config/opencode`, and every `~/.t3/userdata/providers/antigravity/*`
     home.
   - Global Git defaults (`~/.gitconfig` `[include]`, preserving local
     credentials and signing keys).
   - `~/.psmux.conf` and small OneDrive-safe PowerShell profile loaders in
     `Documents\PowerShell` and `Documents\WindowsPowerShell` that locate the
     checkout under `$HOME`.
   *(Note: `install.py` does not prune skills that were later deleted from the
   repo; remove obsolete skill folders manually if a skill is retired.)*
2. **Per-machine secrets (stay outside Git):**
   - `grokbot-bridge`: configure `~/.t3/userdata/secrets/grokbot-webhook.json`
     (user-only ACL) using `configure_grokbot_webhook.py` from the
     `grokbot-bridge` skill.
   - Sign in to `gh auth login`, agent CLIs, and 1Password desktop.

---

## 9. New-Box Verification Checklist & Machine Records

Run these checks in PowerShell 7 on the new host (and test `ssh <newhost>` from
another fleet box):

```powershell
# 1. Core services
Get-Service sshd, ssh-agent, Tailscale, *Apollo*, *Sunshine*, RustDesk -ErrorAction SilentlyContinue |
  Select-Object Name, Status, StartType | Format-Table -AutoSize

# 2. T3 Code scheduled task & Tailscale Serve
Get-ScheduledTask | Where-Object { $_.TaskName -match 't3|T3|Godseye|Apollo|Sunshine' } |
  Select-Object TaskName, State | Format-Table -AutoSize
tailscale status --self
tailscale serve status

# 3. Core dev tools, terminal tools, and AI agent CLIs
Get-Command pwsh, git, gh, node, pnpm, python, uv, oh-my-posh, psmux, rg, op, t3, claude, codex, opencode, agy -ErrorAction SilentlyContinue |
  Select-Object Name, Source | Format-Table -AutoSize

# 4. Shared Git defaults & terminaltings deployment manifest
git config --global --includes init.defaultBranch
Get-Content -LiteralPath (Join-Path $HOME '.agents\deployments\terminaltings.json')
```

### Files in `configs/windows/`

| File | Purpose |
| --- | --- |
| [README.md](README.md) | This general Windows fleet box configuration guide. |
| [GODSEYE.md](GODSEYE.md) | Godseye's full startup inventory, Sunshine/T3 Tailscale routes, T3 update steps, and rollback backup locations. |
| [Set-AlwaysAwake.ps1](Set-AlwaysAwake.ps1) | Elevated reusable power-plan script (backs up active `.pow`, disables sleep/hibernation/unattended sleep, lid-close = do nothing). |
| [Start-T3Code.ps1](Start-T3Code.ps1) | Fallback headless NPX T3 Code launcher wrapper. |
| [Install-T3CodeStartup.ps1](Install-T3CodeStartup.ps1) | Fallback elevated installer for the S4U T3 Code scheduled task. |
| [GodseyeWebProxy.go](GodseyeWebProxy.go) | Loopback Tailscale web gateway for Godseye (`/sunshine` proxy and `/t3` redirect). |
