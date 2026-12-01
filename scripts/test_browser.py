"""Playwright acceptance through real page controls, at desktop and phone sizes."""

import argparse
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--screenshots", action="store_true")
args = parser.parse_args()


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def test(b, width, height, mobile, url):
    ctx = b.new_context(
        viewport={"width": width, "height": height},
        has_touch=mobile,
        is_mobile=mobile,
        device_scale_factor=1,
    )
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(url)
    state = page.locator("#readout")
    expect(state).to_contain_text("待机")
    assert page.evaluate("document.documentElement.scrollWidth") <= width
    assert page.locator("#orientation").input_value() == "1"
    if args.screenshots:
        target = ROOT / "docs/images" / ("mobile.png" if mobile else "desktop.png")
        page.wait_for_timeout(480)
        page.screenshot(path=str(target), full_page=True)
    screen = page.locator("#screen")
    for rotation in ("0", "3", "2", "1"):
        page.locator("#orientation").select_option(rotation)
        w, h = (320, 172) if int(rotation) % 2 else (172, 320)
        assert (screen.get_attribute("width"), screen.get_attribute("height")) == (
            str(w),
            str(h),
        )
        expect(page.locator("#size")).to_have_text(f"{w} × {h} px")
        screen.scroll_into_view_if_needed()
        r = screen.bounding_box()
        assert abs(r["width"] / r["height"] - w / h) < 0.025
        assert page.evaluate("document.documentElement.scrollWidth") <= width
        # Swipe left and back on the reoriented glass, including both reversed mounts.
        cy = r["y"] + r["height"] * 0.55
        for a, z, label in ((0.8, 0.18, "任务页"), (0.18, 0.8, "宠物页")):
            page.mouse.move(r["x"] + a * r["width"], cy)
            page.mouse.down()
            page.mouse.move(r["x"] + z * r["width"], cy, steps=6)
            page.mouse.up()
            expect(state).to_contain_text(label)
    faces = page.locator(".face")
    assert faces.count() == 16
    for btn in faces.all():
        btn.click()
        expect(state).to_contain_text(btn.inner_text().strip())
    page.locator("#auto").click()
    screen = page.locator("#screen")
    if mobile:
        screen.tap()
    else:
        screen.click()
    expect(state).to_contain_text("开心")
    page.locator('[data-status="running"]').click()
    expect(state).to_contain_text("工作")
    page.locator('[data-status="testing"]').click()
    expect(state).to_contain_text("思考")
    page.locator('[data-status="failed"]').click()
    expect(state).to_contain_text("委屈")
    screen.click()
    expect(state).to_contain_text("待机")
    page.locator('[data-tab="comfyui"]').click()
    page.locator('[data-status="loading"]').click()
    expect(state).to_contain_text("思考")
    page.locator("#progress").fill("67")
    expect(state).to_contain_text("工作")
    page.locator("#protocol summary").click()
    expect(page.locator("#log")).to_contain_text('"progress":67')
    page.locator("#raw").fill('{"type":"heartbeat","version":2}')
    page.locator("#send button").click()
    expect(page.locator("#log")).to_contain_text("拒绝")
    page.locator('[data-status="completed"]').click()
    expect(state).to_contain_text("庆祝")
    screen.click()
    expect(state).to_contain_text("待机")
    page.locator("#link").click()
    expect(page.locator("#connection")).to_have_text("独立模式")
    assert page.locator('[data-status="failed"]').is_disabled()
    screen.scroll_into_view_if_needed()
    r = screen.bounding_box()
    x = r["x"] + r["width"] * 0.75
    y = r["y"] + r["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x - r["width"] * 0.5, y, steps=8)
    page.mouse.up()
    expect(state).to_contain_text("任务页")
    page.mouse.move(x, y)
    page.mouse.down()
    page.wait_for_timeout(950)
    page.mouse.up()
    expect(state).to_contain_text("放松")
    page.locator("#speed").select_option("4")
    page.locator("#link").click()
    page.locator('[data-tab="system"]').click()
    page.locator("#gpu").fill("97")
    expect(state).to_contain_text("高负载", timeout=10000)
    page.locator("#lock").click()
    expect(state).to_contain_text("睡眠")
    page.locator("#lock").click()
    expect(state).to_contain_text("高负载")
    assert not errors, errors
    print(
        f"{width}x{height}: 16 expressions, gestures, tasks, protocol, load, lock, speed, disconnect passed",
        flush=True,
    )
    ctx.close()


with ThreadingHTTPServer(
    ("127.0.0.1", 0), functools.partial(Handler, directory=ROOT)
) as server:
    Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/simulator/"
    with sync_playwright() as pw:
        b = pw.chromium.launch(
            executable_path=os.getenv("CLAWD_CHROMIUM"),
            args=["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"],
        )
        test(b, 1360, 960, False, url)
        test(b, 390, 844, True, url)
        b.close()
    server.shutdown()
