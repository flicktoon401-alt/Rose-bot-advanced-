# Aegis

Telegram moderation, engagement and analytics with aiogram 3, FastAPI, React, Recharts and Supabase. One process owns polling, HTTP, scheduled work and the statistics buffer. Run **one instance and one worker** per token.

## Deploy on Render

1. **Telegram.** Open @BotFather, run `/newbot`, choose a name and username, then save the token privately. Enable group invitations with `/setjoingroups`. Use `/setprivacy` → Disable, then remove and re-add the bot if it was already present. Commands and both description fields are set on startup. For a manual initial menu use `/setcommands` with the following lines.

   ```
   start - Open your console
   help - Browse modules
   panel - Manage groups
   rules - Read the rules
   report - Contact moderators
   rank - View your level
   ```

   Find your numeric ID from a Telegram Desktop JSON account export (personal information → user_id). Keep control of this account. It has access to every group.
2. **Supabase.** Create a project, preferably near Singapore. In the SQL Editor run all of [supabase_setup.sql](supabase_setup.sql) as the project owner. It can be run again on this schema. Use a dedicated project. Keep the Data API enabled for public schema, with RLS enabled and no public policies. Copy the project URL and the backend secret key (or legacy service_role key) from project settings. Never put this key into Vite, a browser, or a chat message.
3. **Render.** Put the contents of this directory at the root of a private Git repository. In Render select New → Blueprint, connect that repository and apply [render.yaml](render.yaml). Supply the values described in [.env.example](.env.example). The default panel URL comes from Render’s RENDER_EXTERNAL_URL. Set PANEL_URL only to override it with your custom HTTPS origin. Render generates JWT_SECRET and supplies PORT. Add GEMINI_API_KEY separately only if you intend to use Gemini. Do not scale the service horizontally. Check `/health` for both bot and db set to true.
4. **Group.** Add the bot as an administrator of a supergroup. Grant delete messages, restrict members, invite users, pin messages and promote administrators. Grant the rights you want it to delegate. Each admin should start the bot privately so reports and verification messages can reach them. Telegram supplies future updates. It does not allow bots to enumerate past messages or all existing members.
5. **Login.** Use @BotFather's `/setdomain` to associate the bot with the exact Render hostname, without scheme or path. Open the HTTPS site and sign in with Telegram. The configured origin must match the browser origin. Sessions expire after 12 hours. The group selector checks Telegram administrators with a 60-second cache. Changes force a fresh check. The bot operator has global access. Group creators can assign roles in Settings. Internally assigned roles can manage through the bot, but the website additionally requires Telegram administrator status.

The free service can sleep after about 15 minutes without incoming HTTP traffic. Outbound Telegram polling does not reliably prevent sleep. A sleeping instance cannot process updates, captchas or timers until woken. An external uptime monitor can request the public /health endpoint at intervals if permitted by the provider. This uses free hours and cannot guarantee availability. Use an always-on service for time-critical enforcement. Render's disk is disposable.

## Yuki Pro and leaderboard

Open **Super Admin → Plans** at `/owner#plans` in a browser to create, price, reorder or archive passes. Set a duration, reporting features and independent prices for each payment method. Changes take effect on save without a redeploy. See [payment setup](PAYMENTS.md) for the billing SQL and Mini App checkout. Telegram requires Stars for digital services. If Stars is blank, configured UPI and Binance Pay prices also appear in the Mini App, which risks bot suspension. New installations start with a draft plan. Public rankings are available at `/leaderboard`. Users can find their alias on the Ranks page. The owner can monitor orders at `/owner#payments` in a web browser.

## Telegram Mini App

In a private chat with Yuki, use **Open Yuki** beside the message field, send `/dashboard`, or request a new `/start` message and tap **Open Yuki Mini App**. Previously sent messages keep their original buttons. Telegram only supports these inline Mini App buttons in private bot chats. The bot registers its default menu button at startup. The Mini App is hosted at `/app` on the same HTTPS service. Keep PANEL_URL set to the origin, without a path. There is no extra hosting step or new secret.

Everyone can open the Mini App. Members see their own recorded activity for active groups, a command guide, and an option to add Yuki. The bot must be present and receive messages for activity to appear. Stats refresh after the next database flush. Group controls require verified admin access. From the admin screen, tap a metric to change the chart and choose 7, 14, or 30 days. The separate owner dashboard remains at `/owner`.

The API checks signed Telegram launch data and allows five minutes to start a session. Mini App requests use an in-memory session that expires after twelve hours and does not depend on third-party cookies. If a launch expires, close and reopen Yuki from Telegram. Opening the plain `/app` URL in a browser does not supply Telegram launch data. The existing browser console at `/` still uses the Login Widget. Some Telegram clients limit file downloads inside their WebView. The browser console also supports CSV and backup downloads.

## Yuki Super Admin

Set OWNER_ID to the numeric ID returned by sending /id to Yuki privately. After Render finishes deploying, send /owner in the same private chat or open /owner on the panel domain. Sign in with that Telegram account. The owner also gets a Super Admin button on /start and a shortcut from the group console. Group creators and other administrators do not receive bot-wide privileges. Use /?console=groups to return to the group console.

The overview counts recorded users across groups and shows UTC activity for connected groups. The directory lists one membership per group and has a separate view for private chats. Check the group title before applying a member action. The audit log accepts exact action names, source, target ID and group filters. System & security can revoke your other web sessions.

Global broadcasts target either all connected groups or everyone who has messaged the bot privately. Review the audience and preview before confirming. Schedules use browser local time. Cancel future jobs from delivery reports before they become due. Delivery runs in batches of 50, with progress saved after each batch. A restart during delivery can repeat part of the last batch. Telegram can reject delivery if permissions change or users block the bot.

## Local development

Use Python 3.11+ and Node 22.16+. From this directory run

```sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
cd frontend && npm ci && npm run build && cd ..
python -m bot.main
```

Fill .env before starting. Use a test bot, a separate Supabase project and a trusted HTTPS reverse proxy for local Telegram login. Set PANEL_URL and BotFather's domain accordingly. The application serves the production build on PORT. See /api/docs while logged in as the operator. PUBLIC_DOCS=true exposes only documentation and the schema. All group routes still enforce authentication.

## Operator guide

- Send /start in private for Yuki’s welcome menu. Use /setup for permissions, /dashboard for the web panel, or /help and /commands to browse topics. Try `/help tmute` for an example of a single command. In private use /panel to pick a group, edit settings and launch actions. /connect followed by a negative chat ID connects directly. /cancel clears a pending prompt. For group actions reply to a message or give a numeric user ID. A known @username can also resolve after the next flush.
- Examples include `/warn 123 repeated ads`, `/tmute 123 2h cooling off`, `/warnlimit 4`, `/warnmode tban`, `/promote 123 Support`, `/role 123 moderator`, `/purge 100 125`. Timed restrictions are 31 seconds to 365 days. Durations use s, m, h, d or w. Silent actions suppress confirmation and remove the command. Telegram may still show service events.
- Try `/lock invitelink`, `/block free*coins warn`, `/allow example.org`, `/flood 6 10` or `/flood 5 0` for consecutive messages. Set count to zero to disable. /raid 15m and /raid off control manual protection. Set raid_threshold to 10 and raid_window to 60 for automatic intervention on the eleventh join. /captcha accepts off, button, math or image. New members can be required to accept rules and answer an introduction question by DM. Their answer is posted in the group.
- Use `/set key value` for settings. Hours are 0–23 in the configured IANA timezone. Durations in settings are seconds. Night mode and busy periods wrap past midnight. Equal endpoints mean all day. Busy-hour slow mode is enforced by deleting excess messages because Telegram's Bot API cannot configure the native slow-mode switch.
- /setwelcome, /setgoodbye, /setrules, /save and /filter accept basic Telegram-style Markdown (*bold*, _italic_, inline code, strikethrough and links). Use `[Read more](buttonurl://https://example.org)` for a button and `%%%` between random variants. Fillings include {first}, {last}, {username}, {mention}, {chatname}, {id}, {count}, {rules}. For example `/filter hello|hi Welcome, {first}!` or reply to a photo with `/save guide Read this`. Recall with #guide. For media use a Telegram file ID belonging to this bot. Captions have Telegram's 1,024-character limit. Set custom emoji IDs in bot/config.py where your bot is eligible.
- Use `/faq Knowledge text`, enable ai_faq and mention the bot or reply to it. AI settings are opt-in. Enabling them sends user text and, for FAQ, the reference to Google. Disclose this to your community. Review confidence thresholds carefully. AI deletion reversal reposts a copy under the bot account. Telegram does not restore original authorship, message IDs or previous replies. Review any separate escalation resulting from a warning.
- `/newfed Network` creates and joins a federation. Other group owners can use /joinfed with its UUID. Use `/fedadmin 123`, `/fban 123 scam | https://example.org/proof`, /unfban, /fedexport and /fedimport. Supply JSON as a document with an import command caption. Leaving a federation does not undo Telegram bans.
- `/giveaway 2d 100 Book voucher`, `/invite spring`, `/remind 1h Meeting`, `/schedule 2027-08-04T09:00 1d Daily update`. Use once for a single post. The bot interprets naive dates in the group timezone. The website uses the browser timezone. Repeats use fixed elapsed intervals. Daily or weekly leaderboards post in the 09:00 local hour (Monday for weekly). +rep as a reply gives one point, once per UTC day. A campaign conversion is a member who sent a message after joining and still has member status.
- Analytics use UTC buckets. The all-groups view sums group counts, so a person active in two groups can count twice. The Global user count is deduplicated. Messages and XP are batched every minute with idempotent retries. An abrupt shutdown can lose unflushed activity. Flood windows and cooldowns restart with the process. Scheduled sends may repeat if interrupted between Telegram delivery and database acknowledgment.
- Settings backups include configuration, command state, locks, lists, notes and filters. They exclude member data, role grants, AI knowledge and histories. Restore replaces those sections atomically. Use Supabase backups for disaster recovery. A group reset deletes its records, including logs, and creates a new reset audit entry. Review Telegram restrictions separately before resetting.

## Verification

Run the test suites from the project root. No Telegram, Supabase or Gemini secret is needed for these checks.

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
ruff check bot api tests
npm ci --prefix tests
npm test --prefix tests
npm ci --prefix frontend
npm run build --prefix frontend
```

The Python suite uses mocked Telegram and Supabase transports. The database suite uses an isolated PGlite PostgreSQL instance, installs the SQL twice, checks public role denial and exercises the RPCs. The UI snapshots in the delivery chat use synthetic data.

Before enabling enforcement on an established group, use a private test supergroup with a second account. Check sign-in, removal of admin privileges, one warning cycle, verification, timer expiry, post delivery, broadcast reports and a restart. Confirm the moderation log records the expected actor and source. Verify /health stays green for several polling cycles. Log channel setup requires a destination you administer where the bot can post. Use /id privately to confirm your Telegram ID once the bot is running.
