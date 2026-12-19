#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Рендер живой главной x99999.ru после восстановления карточек."""
import asyncio
from playwright.async_api import async_playwright

async def shot(page, url, path, width, height):
    await page.set_viewport_size({"width": width, "height": height})
    await page.goto(url, wait_until="networkidle", timeout=90000)
    await page.wait_for_timeout(2500)
    await page.screenshot(path=path, full_page=True)
    print("saved", path)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=["--no-sandbox"])
        pg = await b.new_page()
        await shot(pg, "https://x99999.ru/", "/tmp/render/home_desktop.png", 1440, 900)
        await shot(pg, "https://x99999.ru/", "/tmp/render/home_mobile.png", 390, 844)
        await b.close()

asyncio.run(main())
