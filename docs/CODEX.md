# Profile-Wrap with OpenAI Codex

Profile-Wrap is independent and not affiliated with LinkedIn or OpenAI. The Codex plugin carries the same six
capabilities as the Claude Code plugin: `pw-setup`, `pw-plan`, `pw-write`, `pw-visuals`, `pw-ship`, `pw-browser` (set up, plan
the week, write with gates, visuals, ship with Allow). The skills are portable Agent Skills (`SKILL.md` with
`name` and `description`) that call the `profile-wrap` command line. The plugin has no hooks, which keeps it
eligible for OpenAI's public plugin directory.

## 1. Install the command line

```
uv tool install https://github.com/NJ-Burrito/Profile-Wrap/releases/download/v0.8.2/profile_wrap-0.8.2-py3-none-any.whl
profile-wrap --version
```

## 2. Add the skills

Pick one.

**As a plugin (any folder):**

```
codex plugin marketplace add NJ-Burrito/Profile-Wrap     # or a local path to a checkout
codex plugin add profile-wrap-codex@profile-wrap
```

Codex reads `.agents/plugins/marketplace.json` at the repository root, which points at
`plugins/profile-wrap-codex/`.

**As repository skills:** open Codex inside a checkout. It scans `.agents/skills/` from the current folder up to
the repository root, so the six skills are found with no install. Copy `.agents/skills/` to
`~/.agents/skills/` to have them in every project.

Skills with the same name do not merge, so use one route at a time.

## 3. Optional: the read-only MCP server

`profile-wrap-mcp` (facts lookup, caption gate check, board status, calendar) has no posting tool; posting stays
in the CLI. Add it to `~/.codex/config.toml`, or to `.codex/config.toml` in a trusted project:

```toml
[mcp_servers.profile-wrap]
command = "uvx"
args = ["--from", "https://github.com/NJ-Burrito/Profile-Wrap/releases/download/v0.8.2/profile_wrap_mcp-0.8.2-py3-none-any.whl", "--with", "https://github.com/NJ-Burrito/Profile-Wrap/releases/download/v0.8.2/profile_wrap-0.8.2-py3-none-any.whl", "profile-wrap-mcp"]
startup_timeout_sec = 30
tool_timeout_sec = 60
```

Or add it from the command line: `codex mcp add profile-wrap -- uvx --from https://github.com/NJ-Burrito/Profile-Wrap/releases/download/v0.8.2/profile_wrap_mcp-0.8.2-py3-none-any.whl --with https://github.com/NJ-Burrito/Profile-Wrap/releases/download/v0.8.2/profile_wrap-0.8.2-py3-none-any.whl profile-wrap-mcp`. It installs from the GitHub release; pin the version.
The server is a local stdio process, so it is not part of the plugin that goes to a public directory.

## 4. AGENTS.md section for your workspace

Paste this into the `AGENTS.md` of the folder where you run `profile-wrap init`:

```markdown
## Profile-Wrap rules

- Use the `pw-setup`, `pw-plan`, `pw-write`, `pw-visuals`, `pw-ship` and `pw-browser` skills for content work.
- LinkedIn only through the official API, or through `profile-wrap browser` in the user's own open browser. Never log in
  to LinkedIn, open another browser on it, read or send messages, follow, connect, edit the profile or hide automation.
- Never pass `--approved` to `profile-wrap browser` unless the user just said yes to that exact action.
- Build drafts, never queue them. Only the user pressing Allow on `profile-wrap board` queues a draft.
- Never run `profile-wrap post --now`, `due`, `auth` or `config ack` on your own; show the command instead.
- Numbers come from `research/facts.md` and carry a verified source. Do not invent one.
- Run `profile-wrap gate <slug>` before calling a draft ready. Say "not verified" where nothing checked it.
```

## 5. Differences from the Claude Code plugin

- No slash commands, no hooks, no bundled council agents: the council seats in `pw-write` are review passes you run
  from the seat files in the repository's `agents/` folder.
- Questions are asked in plain chat; the setup interview resumes from `config/profile-wrap.json`.
- The skill folders carry their own copy of the compliance reference. Paths like `docs/GATES.md` refer to the
  Profile-Wrap repository.

## 6. Validate

```
npx skills-ref validate .agents/skills/pw-write        # each skill
codex plugin marketplace add <path-to-checkout>
codex plugin list                                      # shows profile-wrap-codex@profile-wrap
```

`tests/unit/codex/` checks the same rules offline.
