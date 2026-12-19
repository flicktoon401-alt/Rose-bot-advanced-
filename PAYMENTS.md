# Yuki Pro and public ranks

## Enable purchases

1. Run `supabase_setup.sql` in the SQL Editor of the existing Yuki Supabase project. The script is repeatable. Existing installations can also run just the block from `-- Yuki Pro.` through `notify pgrst` in a transaction. This adds an order ledger with RLS and service-only functions. No consumer access to Supabase is needed.
2. Open `/owner#payments` in the browser using the configured owner's Telegram account. Check the database status. Price settings are optional. Leaving them blank disables new purchases. Owners can preview Pro reports without paying.
3. Configure only the desired methods under Render → Environment. Set secrets on the server and keep them out of Git. Save and redeploy. Use test accounts first where the provider supports them. Confirm merchant eligibility, currency support, minimum amounts and fees. The configuration view checks for settings, not an approved merchant account.
4. Use a second, non-owner Telegram account to test the chosen gateway. Check the order in the provider dashboard and in `/owner#payments`. Verify that access starts only after confirmation. Retain enough balance to handle refunds. Do not grant access from a screenshot, redirect or client callback.

## Prices and gateways

Each pass adds 30 days to the purchasing Telegram account. No automatic renewal. The customer receives a 90-day personal report, CSV exports, and group growth, spam and busiest-hour analytics for groups they administer. Group access is checked separately on the server.

| Channel | Variables | Verification |
| --- | --- | --- |
| Telegram Mini App | `PRO_STARS` in whole Stars, 1–10000 | Signed Mini App session, Telegram invoice in XTR, pre-checkout and a matching Telegram payment receipt |
| Web · Razorpay | `PRO_INR_PAISE` in paise, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` | Single-use fixed-amount UPI QR from Razorpay. Enable QR Codes in the merchant account. Only a captured, unrefunded UPI payment for that QR and exact INR amount qualifies. |
| Web · Binance Pay | `PRO_USD_CENTS` in US cents, at least 100, `BINANCE_API_BASE`, `BINANCE_API_KEY`, `BINANCE_API_SECRET`, `BINANCE_PAY_ID` | The same numerical price in USDT, with a unique discount under one cent to match an incoming transfer. |
| Web · NOWPayments | `PRO_USD_CENTS`, `NOWPAYMENTS_API_KEY`, `NOWPAYMENTS_COIN` | USD-quoted crypto payment. The default is usdttrc20. Select a currency and network supported by the merchant. A finished payment must match its order, payment ID, quoted currency and amount, and cover the requested crypto amount. |

Use the independent browser page `/pro` for web purchases with the same Telegram identity. The Mini App only offers [Telegram Stars](https://core.telegram.org/bots/payments-stars). Do not promote external payment methods inside the bot or Mini App.

## Binance Pay relay

Set `BINANCE_API_BASE` to the trusted HTTPS origin of your own [Vercel relay](https://github.com/anupr3824-hash/binance-relay-main), without an endpoint path. The app signs GET requests for `/sapi/v1/pay/transactions` on Render. The relay sees the read-only API key, signed URL and transaction history. The API secret stays on Render. Protect relay access and logs, and use a dedicated receiving account. Do not grant trading or withdrawal permissions. Verify that BINANCE_PAY_ID belongs to the receiving account and that its transfers appear as positive USDT payments in the history endpoint.

The relay provides history only. Customers transfer the exact displayed six-decimal amount to the public Pay ID within 15 minutes. Never round or use an on-chain transfer for this method. This matches the payment to an order by amount and time. It does not verify payer identity. The payment ID can only be applied once. Disable this method if Binance rounds the amount, the history does not support this transfer type, or the account can exceed 100 transactions in a 15-minute window. Reconcile exceptions manually with the merchant ledger.

## Operations and support

- Order status is rechecked from the server while checkout is open. A worker also checks pending and expired web orders from the previous three days in batches while the service is awake. Render Free can sleep. Reopen the checkout or use **Recheck** after a delay. A payment might arrive after checkout expiry. Avoid paying twice.
- The bot recovers missed Stars receipts using Telegram's transaction ledger. Telegram refund updates revoke the matching credit. The database prevents duplicate credits and recalculates entitlement from the remaining paid orders. Reconcile external disputes and refunds with the provider directly. These do not automatically revoke a completed pass. After verifying a full external refund, a trusted database operator can call the service-only `yuki_settle` function with the original order, receipt, buyer, provider, amount and currency and the refund flag set to true.
- Users can send `/paysupport` with their order ID and a short description. Review requests by filtering the owner's audit log by `payment_support`. Respond to the affected customer directly. Never request an OTP, card PIN, wallet secret or Binance credentials.
- `/leaderboard` is public. The standings combine earned XP across groups, with messages as a tiebreaker. Seven-day scores use UTC days. The page returns aliases and counts only. Changing JWT_SECRET changes the aliases and ends existing sessions. Before migration a cached backend fallback aggregates the existing stats. Apply the SQL migration before growing to large groups.
