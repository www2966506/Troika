#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Регистрация на bot-hosting.net с email-кодом (mail.tm) через stealth-Playwright.
Шаги (state сохраняется в scripts/bh_state.json):
  python bh_register.py open      — открыть форму регистрации, заполнить, пройти Turnstile, запросить код
  python bh_register.py verify    — достать код из почты, ввести, создать аккаунт
  python bh_register.py status    — проверить, куда мы залогинены (скриншот + url)
"""
import asyncio, json, os, re, sys, time
from playwright.async_api import async_playwright

BASE = "https://bot-hosting.net"
MAIL_BASE = "https://api.mail.tm"
STATE = "/home/z/my-project/scripts/bh_state.json"
MAIL_CREDS = "/home/z/my-project/scripts/mail_tm_creds.json"
EMAIL = "BOT-HOSTING-EMAIL@placeholder"
USERNAME = "troika-agent"
PASSWORD = "ВСТАВЬ-ПАРОЛЬ-BOT-HOSTING"

STEALTH = """
Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
window.chrome = window.chrome || {runtime: {}, loadTimes: () => {}, csi: () => {}};
Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
Object.defineProperty(navigator, 'languages', {get: () => ['en-US', 'en', 'ru']});
const origQuery = window.navigator.permissions.query;
window.navigator.permissions.query = (p) => p.name === 'notifications'
  ? Promise.resolve({state: Notification.permission})
  : origQuery(p);
"""

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"


HEADLESS = os.environ.get("BH_HEADLESS", "1") == "1"


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


async def new_context(p):
    browser = await p.chromium.launch(
        headless=HEADLESS,
        **({"channel": "chromium"} if not HEADLESS else {}),
        args=["--no-sandbox", "--disable-blink-features=AutomationControlled",
              "--disable-dev-shm-usage"])
    ctx = await browser.new_context(user_agent=UA, viewport={"width": 1366, "height": 850},
                                    locale="en-US", timezone_id="Europe/Berlin")
    await ctx.add_init_script(STEALTH)
    if os.path.exists(STATE):
        await ctx.storage_state(path=STATE)
    return browser, ctx


async def mail_token():
    c = json.load(open(MAIL_CREDS))
    import requests
    r = requests.post(f"{MAIL_BASE}/token", json={"address": c["address"], "password": c["password"]},
                      headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
    return r.json()["token"]


async def fetch_code():
    import requests
    tok = await mail_token()
    for _ in range(12):
        msgs = requests.get(f"{MAIL_BASE}/messages", headers={"Authorization": f"Bearer {tok}", "User-Agent": "Mozilla/5.0"}, timeout=20).json()
        for m in msgs.get("hydra:member", []):
            if "bot-hosting" in (m.get("from", {}).get("address", "") + m.get("subject", "")).lower() or "code" in m.get("subject", "").lower():
                full = requests.get(f"{MAIL_BASE}/messages/{m['id']}", headers={"Authorization": f"Bearer {tok}", "User-Agent": "Mozilla/5.0"}, timeout=20).json()
                text = (full.get("text") or "") + " " + " ".join(full.get("html", []))
                codes = re.findall(r"\b(\d{6})\b", text)
                if codes:
                    return codes[0], m["subject"]
        await asyncio.sleep(5)
    return None, None


async def try_click_turnstile(page):
    """Ждём и тыкаем чекбокс Turnstile. Возвращает True только при полученном токене."""
    for attempt in range(8):
        frame = None
        for f in page.frames:
            if "challenges.cloudflare.com" in (f.url or ""):
                frame = f
                break
        if frame is None:
            return True  # виджета нет — капча не требуется
        try:
            tok = await frame.get_attribute('input[name="cf-turnstile-response"]', "value", timeout=2000)
            if tok and len(tok) > 10:
                return True  # уже решена
        except Exception:
            tok = None
        try:
            cb = await frame.wait_for_selector("input[type=checkbox]", timeout=2000)
            if cb:
                await cb.click()
        except Exception:
            pass
        # ждём появления токена после клика
        for _ in range(6):
            await page.wait_for_timeout(1500)
            try:
                tok = await frame.get_attribute('input[name="cf-turnstile-response"]', "value", timeout=2000)
                if tok and len(tok) > 10:
                    return True
            except Exception:
                pass
    return False


async def dump(page, tag):
    await page.screenshot(path=f"/tmp/bh_{tag}.png")
    txt = (await page.locator("body").inner_text())[:300].replace("\n", " | ")
    print(f"[{tag}] URL: {page.url}")
    print(f"[{tag}] TXT: {txt}")


async def wait_clerk(page, timeout=60000):
    """Ждём загрузки Clerk-формы (минуя межстраничный Cloudflare-челлендж)."""
    deadline = time.time() + timeout / 1000
    while time.time() < deadline:
        body = await page.locator("body").inner_text()
        if "Continue with email" in body:
            return True
        solved = await try_click_turnstile(page)
        if solved and "Continue with email" in await page.locator("body").inner_text():
            return True
        await page.wait_for_timeout(2000)
    return False


async def step_open():
    async with async_playwright() as p:
        browser, ctx = await new_context(p)
        page = await ctx.new_page()
        await page.goto(f"{BASE}/login", wait_until="domcontentloaded", timeout=90000)

        ok = await wait_clerk(page)
        print("clerk loaded:", ok)
        if not ok:
            await dump(page, "no_clerk")
            await ctx.storage_state(path=STATE)
            await browser.close()
            return

        # Шаг 1: email + Continue with email
        await page.locator("input[type=email], input[name=identifier]").first.fill(EMAIL)
        await page.locator("button:has-text('Continue with email')").first.click()
        await page.wait_for_timeout(3000)
        await dump(page, "screen2")

        # Шаг 2: создать аккаунт
        create = page.locator("button:has-text('Create one with your email')")
        if await create.count():
            await create.click()
            await page.wait_for_timeout(3000)
        await dump(page, "screen3")

        # Шаг 3: username + password
        user_fld = page.get_by_label("Username", exact=False)
        pass_fld = page.get_by_role("textbox", name="Password")
        if await user_fld.count():
            await user_fld.fill(USERNAME)
        else:
            await page.locator("input[id*=username], input[name*=username]").first.fill(USERNAME)
        if await pass_fld.count():
            await pass_fld.fill(PASSWORD)
        await page.wait_for_timeout(500)

        # Шаг 4: Turnstile + Send me a code
        for attempt in range(2):
            ok = await try_click_turnstile(page)
            log(f"attempt {attempt}: turnstile passed: {ok}")
            send = page.locator("button:has-text('Send me a code')")
            if await send.count():
                await send.click()
                await page.wait_for_timeout(4000)
                body = await page.locator("body").inner_text()
                if "complete the captcha" not in body:
                    log("Код отправлен или другая ошибка:", body[:150].replace(chr(10), " | "))
                    break
                log("капча не принята, повторяю")
        await dump(page, "sent")
        await ctx.storage_state(path=STATE)
        await browser.close()


async def step_verify():
    code, subj = await fetch_code()
    print("code:", code, "subject:", subj)
    if not code:
        print("Код не найден в почте — запустите verify позже ещё раз")
        return
    async with async_playwright() as p:
        browser, ctx = await new_context(p)
        page = await ctx.new_page()
        await page.goto(f"{BASE}/login", wait_until="networkidle", timeout=90000)
        await page.wait_for_timeout(2500)
        inp = page.locator("input[inputmode=numeric], input[name=code], input[autocomplete=one-time-code]").first
        if not await inp.count():
            # Clerk: поле верификации может быть в открытом виде после логина
            print("Поле кода не найдено. PAGE:", (await page.locator("body").inner_text())[:300].replace("\n", " | "))
            await ctx.storage_state(path=STATE)
            await browser.close()
            return
        await inp.fill(code)
        await page.wait_for_timeout(2500)
        cont = page.locator("button:has-text('Continue'), button:has-text('Verify')").last
        if await cont.count():
            await cont.click()
        await page.wait_for_timeout(6000)
        await page.screenshot(path="/tmp/bh_after_verify.png", full_page=True)
        await ctx.storage_state(path=STATE)
        print("URL:", page.url)
        print("PAGE:", (await page.locator("body").inner_text())[:400].replace("\n", " | "))
        await browser.close()


async def step_status():
    async with async_playwright() as p:
        browser, ctx = await new_context(p)
        page = await ctx.new_page()
        await page.goto(f"{BASE}/", wait_until="networkidle", timeout=90000)
        await page.wait_for_timeout(3000)
        await page.screenshot(path="/tmp/bh_status.png", full_page=True)
        print("URL:", page.url)
        print("PAGE:", (await page.locator("body").inner_text())[:400].replace("\n", " | "))
        await browser.close()


if __name__ == "__main__":
    asyncio.run({"open": step_open, "verify": step_verify, "status": step_status}[sys.argv[1]]())
