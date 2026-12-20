# Yuki Pro and public ranks

## Enable purchases

1. Run `supabase_setup.sql` in the SQL Editor of the existing Yuki Supabase project. The script is repeatable. Existing installations can also run just the block from `-- Yuki Pro.` through `notify pgrst` in a transaction. This adds an order ledger with RLS and service-only functions. No consumer access to Supabase is needed.
2. Open `/owner#plans` in a web browser. Sign in with the Telegram account matching `OWNER_ID`. You can save drafts before applying the billing SQL. The owner can preview Pro reports without paying.
3. Add the desired merchant credentials under Render → Environment and redeploy once. Keep secrets out of Git. Check the setup indicators at `/owner#payments`. They check for settings only. Confirm merchant eligibility, currency support, fees and minimum amounts directly with the provider.
4. Edit the draft or choose **New plan**. Enter a unique name, description, duration (1–3,650 days) and report history (8–365 days). Choose whether to include CSV exports and group reports. Only admins of a group can view its reports.
5. Enter a price for each method you want to offer. Enter INR in rupees, such as `99.50` for ₹99.50. Enter USDT and USD separately with up to two decimal places. Stars must be whole numbers. Leave a method blank to disable it. Choose **Active → Save and activate** to publish. The public shop shows prices and buttons for configured web methods. If none are ready, the plan shows a notice and checkout stays closed.
6. Test with a separate Telegram account and provider test mode where available. Check both the provider dashboard and `/owner#payments`. Access should start only after confirmation. Never grant access from screenshots, redirects or client callbacks.

## Web shop and Telegram

**Platform risk.** [Telegram’s developer terms, section 6.2](https://telegram.org/tos/bot-developers#6-2-digital-goods-and-services) require Stars for digital goods and services inside Telegram. Offering third-party payments for Premium in the Mini App conflicts with those terms and can result in restrictions or termination. Set a Stars price on each digital plan for native Telegram billing.

The signed Mini App uses the plan’s Stars price when set. Otherwise the plan card shows UPI for configured INR prices and Binance Pay for configured USDT prices. NOWPayments is web-only. The owner sees a preview. Other eligible buyers can select a method, review the amount and request payment without a second login. QR display, Pay ID details and order status stay in Yuki. Authorize the actual transfer in the relevant payment app. Return to **Payments → Resume** to check an existing order.

Open **Preview checkout** in Super Admin to check the methods. **Copy link** copies a direct URL for the selected plan. Use **Copy shop link** for the entire catalog. The owner can preview checkout without creating an order.

On the independent website at `/pro`, the plan card shows each available payment method and its price before sign-in. Switch plans at the top when there are multiple offers. After selecting a method, sign in with Telegram, review the amount, then continue to generate a payment request. Reopening a plan link never creates an order automatically. Login, an active plan, current pricing, gateway configuration and eligibility are checked server-side. No session, order, merchant credentials or buyer information is exposed by the public catalog.

For provider details see [Razorpay single-use QR codes](https://razorpay.com/docs/api/qr-codes/create/), [QR payment verification](https://razorpay.com/docs/api/qr-codes/fetch-payments/) and [Binance API index](https://developers.binance.com/en/docs/llms.txt).

## Managing plans

Changes apply to new orders immediately without a redeploy. An outdated checkout selection requires a fresh review. Existing invoices retain their quoted terms for the checkout window. Each paid order keeps its original benefits and duration, even if the plan is later edited or removed. Passes do not renew automatically. Older purchases without saved terms receive 30 days of access with 90-day reports, CSV exports and group insights.

- Use **Duplicate** for a new draft. The arrows change display order. **Archive** stops new sales. From **Archived**, restore a draft or remove it to free a catalog slot. The limit is 40 plans including drafts and archives.
- **History** can restore up to nine preceding saved versions of the full catalog. The server rejects stale edits from another tab. Reload and review the latest version before retrying.
- Supabase stores each saved catalog as a private `plan_catalog` entry in `mod_log` with a null chat ID. Preserve these entries when pruning logs. Until the first save, legacy `PRO_STARS`, `PRO_INR_PAISE` and `PRO_USD_CENTS` can supply initial prices for configured methods. Leave them blank on new deployments.

## Prices and gateways

| Channel | Price and server settings | Verification |
| --- | --- | --- |
| Telegram Mini App | 1–10,000 Stars | Signed Mini App session, Telegram invoice in XTR, pre-checkout and a matching Telegram payment receipt |
| Mini App and web · Razorpay | INR from ₹1, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` | Single-use fixed-amount UPI QR from Razorpay. Enable QR Codes in the merchant account. Only a captured, unrefunded UPI payment for that QR and exact INR amount qualifies. |
| Mini App and web · Binance Pay | USDT from 1, `BINANCE_API_BASE`, `BINANCE_API_KEY`, `BINANCE_API_SECRET`, `BINANCE_PAY_ID` | A unique discount under one cent matches the incoming transfer. |
| Web · NOWPayments | USD from $0.01, `NOWPAYMENTS_API_KEY`, `NOWPAYMENTS_COIN` | USD-quoted crypto payment. The default is usdttrc20. A finished payment must match its order, payment ID, quoted currency and amount, and cover the requested crypto amount. |

The same Telegram account can resume its UPI and Binance Pay orders in either interface. Stars receipts, including donations, appear in the Mini App.

## Binance Pay relay

Set `BINANCE_API_BASE` to the trusted HTTPS origin of your own [Vercel relay](https://github.com/anupr3824-hash/binance-relay-main), without an endpoint path. The app signs GET requests for `/sapi/v1/pay/transactions` on Render. The relay sees the read-only API key, signed URL and transaction history. The API secret stays on Render. Protect relay access and logs, and use a dedicated receiving account. Do not grant trading or withdrawal permissions. Verify that BINANCE_PAY_ID belongs to the receiving account and that its transfers appear as positive USDT payments in the history endpoint.

The relay provides history only. Customers transfer the exact displayed six-decimal amount to the public Pay ID within 15 minutes. Never round or use an on-chain transfer for this method. This matches the payment to an order by amount and time. It does not verify payer identity. The payment ID can only be applied once. Disable this method if Binance rounds the amount, the history does not support this transfer type, or the account can exceed 100 transactions in a 15-minute window. Reconcile exceptions manually with the merchant ledger.

## Operations and support

- Order status is rechecked from the server while checkout is open. A worker also checks pending and expired gateway orders from the previous three days in batches while the service is awake. Render Free can sleep. Reopen the checkout or use **Recheck** after a delay. A payment might arrive after checkout expiry. Avoid paying twice.
- The bot recovers missed Stars receipts using Telegram's transaction ledger. Telegram refund updates revoke the matching credit. The database prevents duplicate credits and recalculates entitlement from the remaining paid orders. Reconcile external disputes and refunds with the provider directly. These do not automatically revoke a completed pass. After verifying a full external refund, a trusted database operator can call the service-only `yuki_settle` function with the original order, receipt, buyer, provider, amount and currency and the refund flag set to true.
- Users can send `/paysupport` with their order ID and a short description. Review requests by filtering the owner's audit log by `payment_support`. Respond to the affected customer directly. Never request an OTP, card PIN, wallet secret or Binance credentials.
- `/leaderboard` is public. The standings combine earned XP across groups, with messages as a tiebreaker. Seven-day scores use UTC days. The page returns aliases and counts only. Changing JWT_SECRET changes the aliases and ends existing sessions. Before migration a cached backend fallback aggregates the existing stats. Apply the SQL migration before growing to large groups.

## Feature locks

Open **Super Admin → Feature locks** at `/owner#features`. Each tool starts free. Select the tools to mark Pro and press **Save locks**. This policy applies across all groups. Publish an active plan first to ensure customers can subscribe. A Stars price selects native Mini App checkout. Browser checkout requires a web price and merchant configuration. Published plans appear even when checkout is unavailable. Drafts and archives stay private.

Any paid, currently active pass unlocks the selected tools for the purchasing Telegram account. Group permissions remain required. The bot owner is exempt. The per-plan report limits, CSV and group reports remain separate benefits. Locking an editor limits future changes. Existing protections, scheduled jobs and saved replies continue to run for the group. Users can still cancel a scheduled job. The backend checks access in bot commands, PM settings, group API actions and backup imports. Preserve the private global `premium_locks` records in `mod_log` when pruning.

## Stars donations

Send `/donate` to Yuki or tap **Donate**. The Mini App accepts whole amounts from 1 to 10,000 Stars. Telegram confirms the payment. A donation gives no Pro entitlement. The public leaderboard at `/leaderboard#donors` shows the top 50 aliases, amounts and donation counts for seven UTC days or all time. Paid Pro passes, pending orders and refunds do not count. The XP leaderboard remains available separately. Use **Super Admin → Payments** to check individual orders.

For existing Supabase projects, run [billing_upgrade.sql](billing_upgrade.sql) in the SQL Editor. It is repeatable. The previous billing schema also supports donations with a slower aggregate query. The upgrade adds the donor aggregate and distinct donation audit labels. No new environment variables are needed for Stars.

## Checkout regression tests

Use Node 20+ and run these commands from the repository root. The browser test uses the production frontend build with simulated sessions, prices and invoices. All requests are intercepted locally.

```sh
npm ci --prefix frontend
npm run build --prefix frontend
npm ci --prefix tests
(cd tests && npx playwright install chromium)
npm run test:store --prefix tests
```

If Chromium is already installed, skip the browser download and set `CHROMIUM_PATH` to its executable for the last command.
