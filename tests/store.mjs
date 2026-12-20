import { chromium } from "playwright";

import assert from "node:assert/strict";
const chrome = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH,
});
const page = await chrome.newPage({
  viewport: { width: 390, height: 844 },
  reducedMotion: "reduce",
});
// Intercept all traffic so the suite cannot sign in or send a payment.
const offers = { razorpay: [49900, "INR"], binance: [500, "USDT"] };
const catalog = {
  ready: true,
  revision: "test",
  premium_tools: [
    "AI moderation settings",
    "Scheduled posts & reminders",
    "Giveaways & rerolls",
  ],
  plans: [
    {
      id: "monthly",
      name: "Premium",
      description: "",
      days: 30,
      history_days: 90,
      groups: true,
      csv: true,
      offers,
      listed: { ...offers, nowpayments: [500, "USD"] },
    },
  ],
};
const first = catalog.plans[0];
let account = "free",
  mode = "gateways",
  pay,
  requests = [];
const errors = [];
page.on("pageerror", (e) => {
  errors.push(e.message);
  console.log(e.message);
});
page.setDefaultTimeout(16000);
await page.route("**/*", (route) => {
  const req = route.request(),
    url = new URL(req.url()),
    path = url.pathname;
  const send = (json, status = 200) => route.fulfill({ json, status });
  if (url.hostname === "telegram.org")
    return route.fulfill({
      contentType: "text/javascript",
      body: path.includes("widget")
        ? 'document.currentScript.parentNode.innerHTML="<button id=signin>Log in with Telegram</button>";document.getElementById("signin").onclick=()=>window.telegramLogin({id:123});'
        : 'window.Telegram={WebApp:{initData:"test-launch",expand(){},ready(){},openInvoice(u){window.invoice=u},isVersionAtLeast(){return true},setHeaderColor(){},setBackgroundColor(){},setBottomBarColor(){},disableVerticalSwipes(){},HapticFeedback:{selectionChanged(){}},BackButton:{show(){},hide(){},offClick(){},onClick(fn){window.back=fn}}}}',
    });
  if (path === "/api/auth/mini") return send({ token: "sim" });
  if (path === "/api/auth/login") {
    account = "free";
    return send({ ok: true });
  }
  if (path === "/api/auth/bot") return send({ username: "SampleBot" });
  if (path === "/api/me")
    return account === "guest"
      ? send({ detail: "Log in with Telegram." }, 401)
      : send({ name: "Alex", owner: account === "owner", groups: [] });
  if (path === "/api/store") return send(catalog);
  if (path === "/api/pro") {
    const mini = req.headers().authorization;
    const rates =
      mode === "none"
        ? {}
        : mode === "gateways"
          ? first.offers
          : { stars: [75, "XTR"] };
    const plan = mini ? { ...first, listed: rates, offers: rates } : first;
    const active = ["owner", "paid"].includes(account);
    const { offers, listed, ...terms } = plan;
    return send({
      ...catalog,
      active,
      terms: active ? terms : null,
      until:
        account === "paid"
          ? new Date(Date.now() + 86400000).toISOString()
          : null,
      orders: [],
      plans: [plan],
    });
  }
  if (path === "/api/pro/orders") {
    const j = req.postDataJSON();
    requests.push(j);
    pay = {
      ...j,
      id: "order",
      state: "pending",
      terms: first,
      expires_at: new Date(Date.now() + 900000).toISOString(),
      checkout:
        j.provider === "stars"
          ? { invoice: "https://t.me/test-invoice" }
          : j.provider === "razorpay"
            ? {
                image:
                  "data:image/svg+xml," +
                  encodeURIComponent(
                    '<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256"><text y="120">Test QR</text></svg>',
                  ),
              }
            : { pay_id: "123456", usdt: "4.996666" },
    };
    return send(pay);
  }
  if (path === "/api/pro/orders/order") return send(pay);
  if (path === "/api/pro/activity")
    return send([{ day: "2026-02-01", messages: 3, xp: 5 }]);
  if (path.startsWith("/api/")) return send({});
  return route.fulfill({
    path:
      "../frontend/dist" + (path.startsWith("/assets/") ? path : "/index.html"),
  });
});
const btn = (name) => page.getByRole("button", { name, exact: true }).first();
const click = (s) => page.locator(s).first().click();
const visit = async (path = "/app?page=premium") => {
  await page.goto("https://local.test" + path);
  await page.waitForSelector(".snow-pass");
  await page.waitForTimeout(path.startsWith("/app") ? 1700 : 380);
};
async function checkLayout(name) {
  await page.waitForTimeout(300);
  if (
    await page.evaluate(
      () => document.documentElement.scrollWidth > innerWidth + 1,
    )
  )
    throw Error("overflow " + name);

  console.log(name, "ok");
}
try {
  await visit();
  await checkLayout("premium-mini");
  assert.equal(await page.locator(".channel-row").count(), 2);
  assert.equal(await page.locator(".start-stars").count(), 0);
  await click(".channel-row.razorpay");
  await btn("Continue with UPI").click();
  await page.locator(".upi-image img").waitFor();
  assert.equal(await page.locator(".checkout a").count(), 0);
  await click(".upi-image");
  await page.locator(".upi-image.expanded").waitFor();
  assert.equal(requests[0].amount, 49900);
  assert.equal(requests[0].currency, "INR");
  await page.evaluate(() => window.back());
  await click(".channel-row.binance");
  await btn("Continue with Binance Pay").click();
  await page.getByText("Send exactly 4.996666 USDT").waitFor();
  assert.equal(requests[1].amount, 500);
  assert.equal(requests[1].currency, "USDT");
  assert.equal(requests.length, 2);
  assert.equal(page.url(), "https://local.test/app?page=premium");
  assert.equal(page.context().pages().length, 1);
  pay.state = "paid";
  pay.checkout = {};
  await page.evaluate(() => window.dispatchEvent(new Event("focus")));
  await page.getByText("Payment verified · Premium active").waitFor();
  await btn("Close").click();
  requests.length = 0;
  mode = "none";
  await visit();
  assert.equal(
    await page
      .locator(".method-sheet,.channel-row,.start-stars,.pay-choice")
      .count(),
    0,
  );
  assert(
    !/UPI|Binance|Choose payment method/i.test(
      await page.locator(".store").innerText(),
    ),
  );
  await page.locator(".tool-list button").click();
  assert.equal(await page.locator(".tool-entry").count(), 6);
  await btn("Activity").click();
  await page.getByText("Weekly activity").waitFor();
  await btn("Payments").click();
  await page.getByText("No payments or donations yet.").waitFor();
  await btn("Plan").click();
  await page.setViewportSize({ width: 320, height: 710 });
  await checkLayout("premium-small");
  await page.setViewportSize({ width: 390, height: 844 });
  mode = "stars";
  await visit();
  await checkLayout("premium-stars");
  await btn("Continue for 75 Stars").click();
  await btn("Pay with Stars").click();
  assert.equal(
    await page.evaluate(() => window.invoice),
    "https://t.me/test-invoice",
  );
  assert.equal(requests.length, 1);
  assert.equal(requests[0].amount, 75);
  account = "paid";
  mode = "gateways";
  await visit();
  assert.equal(await page.locator(".start-stars,.pass-note").count(), 0);
  await page.locator(".pass-access").waitFor();
  account = "owner";
  await visit();
  await checkLayout("premium-own");
  await page.getByText("Payment preview").waitFor();
  await click(".channel-row.binance");
  await page.getByText(/Owner preview/).waitFor();
  await btn("Close").click();
  account = "guest";
  await visit("/pro");
  await checkLayout("premium-web");
  assert.equal(await page.locator(".channel-row").count(), 2);
  await click(".channel-row.binance");
  await click("#signin");
  await btn("Continue with Binance Pay").click();
  await page.getByText(/Send exactly/).waitFor();
  assert.equal(requests.at(-1).amount, 500);
  await btn("Close").click();
  await click(".channel-row.razorpay");
  await btn("Continue with UPI").waitFor();
  await btn("Close").click();
  await page.setViewportSize({ width: 1300, height: 860 });
  account = "guest";
  await visit("/pro");
  await checkLayout("premium-desktop");
  await visit("/pro?plan=monthly");
  await page.locator(".method-sheet").waitFor();
  assert.equal(await page.locator(".pay-choice").count(), 2);
  assert.equal(requests.length, 2);
  assert.deepEqual(errors, []);
} finally {
  await chrome.close();
}
