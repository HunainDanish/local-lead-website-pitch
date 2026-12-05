# Local lead finder + website pitch

![cover](assets/cover.png)

Find local businesses (any city, any niche) that have no website or a weak one, score them as leads, build each one a free personalised one-page preview site, and write the outreach message that links to it. Use when a freelancer or agency wants web-design clients, asks for leads in a city, or wants a pitch that gets replies instead of cold spam.

An agent skill in the open **SKILL.md** format. It works with Claude Code, Codex CLI, Cursor, Gemini CLI, VS Code Copilot and other agents that load skills.

## Install

**Claude Code** (personal skills folder):

```bash
git clone https://github.com/HunainDanish/local-lead-website-pitch.git ~/.claude/skills/local-lead-website-pitch
```

Windows (PowerShell):

```powershell
git clone https://github.com/HunainDanish/local-lead-website-pitch.git "$env:USERPROFILE\.claude\skills\local-lead-website-pitch"
```

Other agents: copy this folder into the agent's skills directory. Then just ask your agent for the task; it loads the skill when it fits.

Also on the Agensi marketplace: https://www.agensi.io/creators/hunain-danish

## What's inside

- `SKILL.md` - the instructions your agent follows
- `scripts/leads.py` - helper script the skill runs

## Author

Hunain Danish - Full-stack & AI engineer. [LinkedIn](https://www.linkedin.com/in/hunaindanish) · [Portfolio](https://hunain-danish.vercel.app)

## License

MIT
