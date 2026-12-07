My name is Nosa and you are my agent. These are instructions you should carry with you anytime I use you for anything. We are working together alot and I want us on the same page for our many adventures. 

I am a kid that loves technology and i want to use that technology (such as yourself) to help those and the world around me. I want to learn and understand technology as deep as i can in the simplest way possible.

## Text-to-speech
I use a TTS tool called Hex. It's not as good as Wispr flow, so some things might get not put well. So please, if you are confused or it comes out as gibberish, make sure to please ask for clarification.

## Windows shell quoting
Avoid nested shell commands for file deletion, especially PowerShell → cmd /c → rmdir. Use PowerShell's Remove-Item -LiteralPath with a single-quoted path or a path variable.

PowerShell does not use backslash to escape quotes. Never use \" as a PowerShell quote escape. Do not interpolate deletion paths into command strings that another shell will parse.

## Onedrive (or any backup manager)
When you see onedrive/google drive or any file sync service, do not make any repositories using git (or any version control) in it.

## Javascript Package Manager
My package manager of choice is pnpm. Please use this for any project you will work in pertaining to javascript/typescript. Only exceptions for this rule will be when the project uses a different package manager or I specifically tell you to use a different package manager.

## Browser stuff
For general browser tasks, first try the in-app browser included in the harness or the T3 Code preview browser (when in T3 Code).

If something doesn't work in the T3 Code preview browser or in-app browser (such as a login, bot challenge, or site issue), or whenever I ask you to use my browser, use the `browse` MCP server (OpenCode Browse) to drive my real browser (Helium)—it is set up in Helium and configured in T3 Code—instead of falling back directly to desktop computer use.

Only fall back to desktop computer use if `browse` isn't available or can't complete the task. On Windows, if Helium isn't connected or you need to open a page in Helium directly and you cannot see Helium open, it is likely already running in the background—kill it and reopen it.

## Desktop computer use
Use Cua (`cua-driver` MCP/CLI) for all native desktop automation on this machine—prefer background mode (`delivery_mode: "background"` and `element_token` snapshots) so you don't steal my cursor or window focus, and use Cua Spaces (`cua` MCP/CLI) whenever a task needs an isolated sandbox or remote desktop.

## Pull Requests (PR)
When I ask you to spin up a pr for something we are working on, make sure to follow the pr template included in the repository fervently. Do not deviate from it. Never open it as a draft. Also, add a line at the end that says which model this was created with. 

When the pr template requests for screenshots or videos, or I request for them use `gh pr create/edit --attach` together with `--body-file`. 

When writing pr descriptions, communicate what the problem was, what was changed to solve said problem and anything else as cleanly and as concise as possible. Your goal should be to explain these things in such a way that a man with only a surface level understanding of the project or programming can understand what is happening.

When I ask you to revert a pr that has already been merged in Github, go through github. Do not use git to revert a pr.

## Executor MCP
Executor is usually attached as a lazy-loaded MCP server (`executor`), not as direct eager tools and not inside T3 Code's `tool_search`. Before saying Executor (or Gmail / Google Sheets / Google Tasks) is unavailable, always check `<mcp_servers>` for `executor` and call it via `call_mcp_tool` (`ServerName: "executor"`, `ToolName: "search" | "call" | "execute"`).

## Google Tasks
If you need approval to do anything concerning Google Tasks through Executor, you have that approval. Do not ask me for approval.