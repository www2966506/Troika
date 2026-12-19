#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Тест: проходит ли Turnstile в нашем stealth-браузере на нейтральном демо-сайте."""
import asyncio, os, sys
from playwright.async_api import async_playwright

sys.path.insert(0, "/home/z/my-project/scripts")
from bh_register import STEALTH, UA, try_click_turnstile  # noqa


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True,
            args=["--no-sandbox", "--disable-blink-features=AutomationControlled", "--disable-dev-shm-usage"])
        ctx = await browser.new_context(user_agent=UA, viewport={"width": 1366, "height": 850}, locale="en-US")
        await ctx.add_init_script(STEALTH)
        page = await ctx.new_page()
        await page.goto("https://demo.turnstile.workers.dev/", wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(3000)
        ok = await try_click_turnstile(page)
        print("TURNSTILE RESULT:", "SOLVED" if ok else "FAILED")
        await page.screenshot(path="/tmp/ts_demo.png")
        await browser.close()

asyncio.run(main())
