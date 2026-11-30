"""FP-01 Simple Form parity journey on the converted Forms Patterns app (target side).

Starts the built API and web app (local accounts), signs in, runs the same steps as recorded in APEX
(apex-observations-fp01.json) and writes target-fp01.json. Usage: journey_fp01.py <app dir> <database url> <out>
"""
import json
import os
import re
import secrets
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

app, db, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
API, WEB = "3301", "3300"
env = {**os.environ, "DATABASE_URL": db, "AUTH_MODE": "local", "SESSION_SECRET": secrets.token_hex(32),
       "API_PORT": API, "API_URL": f"http://127.0.0.1:{API}", "NODE_ENV": "production", "ACCESS_LOG": "off"}
acct = ["node", "apps/api/scripts/accounts.mjs"]
r = subprocess.run([*acct, "reset", "PARITY"], cwd=app, env=env, capture_output=True, text=True)
if r.returncode:
    r = subprocess.run([*acct, "create", "PARITY"], cwd=app, env=env, capture_output=True, text=True)
temp = re.search(r"temporary password: (\S+)", r.stdout).group(1)
procs = [subprocess.Popen(["node", "apps/api/dist/main.js"], cwd=app, env=env, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL, start_new_session=True),
         subprocess.Popen(["pnpm", "--filter", "./apps/web", "exec", "next", "start", "-p", WEB], cwd=app, env=env,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)]
base = f"http://127.0.0.1:{WEB}"
steps: list[dict] = []


def rows(page) -> list[str]:
    body = page.locator("table tbody tr")
    return [" | ".join(c.strip() for c in t.split("\t") if c.strip()) for t in body.all_inner_texts()]


def range_text(page) -> str:
    rr = page.get_by_test_id("row-range")
    return rr.inner_text().strip() if rr.count() else ""


def messages(page) -> list[str]:
    seen: list[str] = []
    for t in page.locator(".alert-success, .alert-error, .field-error, [role=alert]").all_inner_texts():
        t = " ".join(t.split())
        if t and t not in seen:
            seen.append(t)
    return seen


def record(step, page, **extra):
    steps.append({"step": step, "url": page.url.removeprefix(base), "rows": rows(page), "range": range_text(page),
                  "messages": messages(page), **extra})


def settle(page):
    # networkidle never settles here (prefetch requests); same approach as apex2next smoke
    page.wait_for_load_state("load")
    page.wait_for_timeout(1500)


try:
    for _ in range(120):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{API}/health")
            urllib.request.urlopen(f"{base}/login")
            break
        except Exception:
            time.sleep(0.5)
    routes_ts = (app / "apps/web/lib/app-routes.generated.ts").read_text(encoding="utf-8")
    login = dict(re.findall(r"(\w+): '([^']*)'", re.search(r"LOGIN_PAGE = \{(.*?)\}", routes_ts).group(1)))
    with sync_playwright() as p:
        page = p.chromium.launch().new_page()
        dialogs: list[str] = []
        page.on("dialog", lambda d: (dialogs.append(d.message), d.accept()))
        page.goto(f"{base}/login")
        page.wait_for_timeout(800)
        page.fill(f"#{login['username']}", "PARITY")
        page.fill(f"#{login['password']}", temp)
        page.click("button[type=submit]")
        page.wait_for_url(lambda u: "/login" not in u, timeout=15000)
        if "/account/password" in page.url:
            new = secrets.token_urlsafe(18) + "9a"
            page.wait_for_timeout(800)
            page.fill("#pw_current", temp)
            page.fill("#pw_next", new)
            page.fill("#pw_confirm", new)
            page.locator("main form button[type=submit], .panel form button[type=submit]").last.click()
            page.wait_for_url(lambda u: "/account/password" not in u, timeout=15000)

        page.goto(f"{base}/categories"); settle(page)
        record("A1 list default", page)
        page.get_by_role("search").get_by_role("searchbox").fill("tr")
        page.get_by_role("search").get_by_role("button", name="Go").click()
        page.wait_for_url("**q=tr**"); settle(page)
        record("A2 search tr", page)
        page.goto(f"{base}/categories?sort=category_name&dir=desc"); settle(page)
        record("A3 sort Category descending", page)
        page.goto(f"{base}/categories"); settle(page)
        record("A4 reset", page)

        page.goto(f"{base}/categories/new"); settle(page)
        form = {"labels": page.locator("main label").all_inner_texts(),
                "buttons": page.locator("main form button").all_inner_texts(),
                "active_default": page.get_by_label("Active").input_value()}
        page.get_by_role("button", name="Create").click(); settle(page)
        record("B1 create with empty name", page, form=form)
        page.get_by_label("Category Name").fill("R4A-PARITY-Taxi")
        page.get_by_label("Description").fill("Taxi and ride hailing")
        page.get_by_role("button", name="Create").click(); settle(page)
        record("B2 create R4A-PARITY-Taxi", page)

        page.goto(f"{base}/categories/new"); settle(page)
        page.get_by_label("Category Name").fill("R4A-PARITY-Taxi")
        page.get_by_role("button", name="Create").click(); settle(page)
        record("B3 create duplicate name", page)

        page.goto(f"{base}/categories"); settle(page)
        page.locator("table tbody tr", has_text="R4A-PARITY-Taxi").locator("a").first.click(); settle(page)
        page.get_by_label("Description").fill("Taxi, ride hailing and parking")
        page.get_by_label("Active").select_option("N")
        page.get_by_role("button", name="Save Changes").click(); settle(page)
        record("B4 edit Taxi: description, Active No", page)

        page.goto(f"{base}/categories/new"); settle(page)
        page.get_by_label("Category Name").fill("R4A-PARITY-Delete")
        page.get_by_role("button", name="Create").click(); settle(page)
        page.locator("table tbody tr", has_text="R4A-PARITY-Delete").locator("a").first.click(); settle(page)
        page.get_by_role("button", name="Delete").click(); settle(page)
        record("B5 create and delete R4A-PARITY-Delete", page, confirm=list(dialogs))
finally:
    for pr in procs:
        try:
            os.killpg(pr.pid, 15)
        except ProcessLookupError:
            pass

state = subprocess.run(["psql", "-At", "-F", "|", "-c",
                        "select category_name, coalesce(description,''), active_yn from app.sfm_expense_categories order by category_name collate \"C\"",
                        db], capture_output=True, text=True).stdout.split("\n")
out.write_text(json.dumps({"steps": steps, "finalState": [s for s in state if s]}, indent=2), encoding="utf-8")
print(f"{len(steps)} steps -> {out}")
