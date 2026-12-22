# Profile-Wrap (Claude Code plugin)

Profile-Wrap helps you plan, write, check and ship LinkedIn posts from Claude Code.
Every claim in a draft must trace to a fact you supplied, a deterministic gate checks the caption before anything
can be queued, Arabic and English are both first-class, and a local review board is the only place a draft becomes
"Allowed". Posting uses the official LinkedIn API through a developer app that you own. On Windows it can also work
in your own open browser: read a LinkedIn page, and like, comment, reply or post after you approve that one action.
LinkedIn's terms restrict automated actions and it may limit your account, so read
https://github.com/NJ-Burrito/Profile-Wrap/blob/main/docs/TERMS-AND-RISK.md or turn it off with
`profile-wrap config set browser.enabled false`. Every connection invite stays a human click.

Profile-Wrap is an independent open-source project. It is not affiliated with, endorsed by or sponsored by LinkedIn.

## What is in this plugin

| Part | Names |
|---|---|
| Skills | `pw-setup`, `pw-plan`, `pw-write`, `pw-visuals`, `pw-ship`, `pw-browser` |
| Slash commands | `/profile-wrap:setup`, `:week`, `:board`, `:post`, `:pause`, `:doctor` |
| Session hook | `SessionStart`: runs `profile-wrap update check --hook`, which says so in the session when a newer release exists (optional, silent otherwise or when the tool is not installed) |
| MCP server | `profile-wrap`, launched with `uvx` from the v0.8.1 GitHub release wheels (needs `uv`) |

The skills and commands drive the `profile-wrap` command line tool, which does the real work on your machine.

## Install

1. Install the tool: `uv tool install profile_wrap` (Python 3.11 or newer).
2. In Claude Code: `/plugin marketplace add NJ-Burrito/Profile-Wrap`, then `/plugin install profile-wrap@profile-wrap`.
3. Run `/profile-wrap:setup demo` for a no-account tour, then `/profile-wrap:doctor` to check your machine.

## Privacy

- Your workspace (drafts, facts, ledger) stays in a folder on your computer.
- Profile-Wrap has no server and no telemetry. It sends data only to LinkedIn when you post or approve
  an action, and to the AI provider you choose. A LinkedIn page read in your browser goes to your assistant.
- API keys live in your operating system keychain, never in files, logs or the ledger.
- Once an hour at most, the session hook and the tools make one anonymous read of GitHub's public releases list to see
  whether a newer version exists. Nothing is updated unless you choose; turn it off with
  `profile-wrap config set updates.check false` or `PROFILE_WRAP_NO_UPDATE_CHECK=1`.
- The plugin reads no messages and never collects LinkedIn passwords.

Full policy: https://github.com/NJ-Burrito/Profile-Wrap/blob/main/docs/PRIVACY.md

## Licence

MIT, see `LICENSE`. Source and issues: https://github.com/NJ-Burrito/Profile-Wrap
