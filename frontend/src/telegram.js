import { api, setMiniToken } from "./api";
export const mini = location.pathname === "/app";
export const webApp = () => window.Telegram?.WebApp;

export async function openSession() {
  if (mini) {
    if (!webApp())
      await new Promise((resolve, reject) => {
        const sdk = document.createElement("script");
        const fail = () =>
          reject(
            Error(
              "Telegram could not load. Check your connection and try again.",
            ),
          );
        const timer = setTimeout(fail, 12000);
        sdk.src = "https://telegram.org/js/telegram-web-app.js";
        sdk.onload = () => {
          clearTimeout(timer);
          resolve();
        };
        sdk.onerror = fail;
        document.head.append(sdk);
      });
    const app = webApp();
    app?.ready();
    if (!app?.initData)
      throw Error(
        "Open Yuki from the bot’s menu or send /dashboard in your private Telegram chat.",
      );
    app.expand();
    if (app.isVersionAtLeast("6.9")) {
      app.setHeaderColor("#ffffff");
      app.setBackgroundColor("#f4f7fc");
    }
    if (app.isVersionAtLeast("7.7")) app.disableVerticalSwipes();
    if (app.isVersionAtLeast("7.10")) app.setBottomBarColor("#ffffff");
    const { token } = await api("/auth/mini", { init_data: app.initData });
    setMiniToken(token);
  }
  return api("/me");
}
export function goTelegram(e) {
  if (mini && webApp()?.isVersionAtLeast("6.1")) {
    e.preventDefault();
    webApp().openTelegramLink(e.currentTarget.href);
  }
}
