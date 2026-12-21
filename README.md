# SOL SYSTEM BOT — V5 PRO upgrade

This is the original SOL SYSTEM bot project upgraded in place. It remains a separate Discord bot runtime and does not serve dashboard frontend files.

## Included and verified in source
- Existing commands preserved: `help`, `ping`, `ban`, `kick`, `clear`, `serverinfo`, `userinfo`, `coinflip`, `eightball`, `ticket`.
- Added `warn`, `warnings`, and `timeout` moderation commands.
- Existing embed configuration, command enable/disable checks, welcome message handling, invite/link filters, and periodic dashboard configuration polling retained.
- Added basic per-user anti-spam threshold (6 messages within 7 seconds) when enabled.
- Authenticated dashboard config fetch using `X-BOT-KEY`.
- `/health` endpoint for status checks.

## Setup
1. Create a Discord application and bot in the Discord Developer Portal.
2. Enable **Message Content Intent** and **Server Members Intent** under Bot > Privileged Gateway Intents.
3. Invite the bot with the permissions required by the commands/modules you intend to use. Do not grant Administrator unless you have a specific reason.
4. Copy `.env.example` values into your host's environment variables. Set `DISCORD_TOKEN`, `DASHBOARD_API_URL`, and the same strong `BOT_API_KEY` used by the dashboard.
5. Install dependencies: `pip install -r requirements.txt`.
6. Start: `python bot.py`.

## Deployment
Deploy this directory as a separate Python worker/service. Attach persistent storage and set `BOT_CONFIG_FILE` and `WARNINGS_FILE` to paths on that storage. The bot's small HTTP health endpoint listens on `BOT_API_PORT` (default 8081); expose it only to the dashboard/network if possible.

## Dashboard connection
The bot polls `GET {DASHBOARD_API_URL}/api/bot/config` every 15 seconds. The dashboard must have the same `BOT_API_KEY`. Keep this secret out of browser code and public repositories.

## Known limitations (not represented as complete)
- Dashboard custom commands support a configurable prefix and reply, ban, kick, timeout (10 minutes), and warn actions. Triggers are entered without the prefix; moderation commands require Discord permissions.
- Existing configuration is installation-wide, not isolated per Discord guild. The dashboard server picker currently displays OAuth-authorized guilds but does not provide per-guild configuration isolation.
- Anti-raid, leveling, economy, music, reaction roles, giveaways, suggestions, custom commands, and temporary voice channels are not implemented as functioning bot modules in this supplied baseline.
- The bot health endpoint reports process/login state and guild count; it is not a full operational monitoring system.
- This is not a sharded or horizontally scaled bot architecture.
