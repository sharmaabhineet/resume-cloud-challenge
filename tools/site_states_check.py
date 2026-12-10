"""Browser check of the home page's loading, success, empty and error states, the no-JavaScript view, phone width
and (optionally) axe. posts.json / repos.json are stubbed, so it needs no AWS and no network.
Usage: python -m http.server 8811 (in the repo root), then python tools/site_states_check.py http://127.0.0.1:8811
Set AXE_JS=/path/to/axe.min.js to run axe-core on the page."""
import json
import os
import sys

from playwright.sync_api import sync_playwright

B = sys.argv[1].rstrip("/")
fails = []


def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


POSTS = {"updated": "2026-12-10T09:00:00Z", "total_posts": 2, "top_tags": [{"tag": "ai", "count": 2}], "posts": [
    {"title": "Living with a <b>Non-Deterministic</b> Dependency", "url": "https://medium.com/@sharmaabhineet/x",
     "published": "Nov 11, 2026", "tags": ["ai"], "reading_time": 7, "summary": "A summary.", "thumbnail": None},
    {"title": "Second", "url": "javascript:alert(1)", "published": "Sep 18, 2026", "tags": [], "reading_time": 5,
     "summary": "", "thumbnail": None}]}
REPOS = {"generated_at": "2026-12-10T09:30:00+00:00", "ai_summary": "Builds AI-native systems.",
         "activity": {"contributions_30d": 10, "private_contributions_30d": 8, "commits_30d": 2, "repos_active": 2},
         "repos": [{"name": "gyaan", "description": "An AI-native system", "url": "https://github.com/sharmaabhineet/gyaan",
                    "private": False, "language": "Python", "stars": 0, "forks": 0, "topics": [], "updated_at": ""}]}


def page(b, posts=None, repos=None, status=200, js=True, width=1360):
    ctx = b.new_context(java_script_enabled=js, viewport={"width": width, "height": 900})
    pg = ctx.new_page()
    def stub(body):
        payload = json.dumps(body if body is not None else {})
        return lambda route: route.fulfill(status=status, content_type="application/json", body=payload)
    for path, body in (("/posts.json", posts), ("/repos.json", repos)):
        pg.route(f"**{path}", stub(body))
    pg.goto(B + "/index.html")
    pg.wait_for_timeout(1200)
    return pg


with sync_playwright() as p:
    b = p.chromium.launch()
    pg = page(b, POSTS, REPOS)
    ok(pg.locator("#posts-grid .post-card").count() == 2, "posts render")
    ok(pg.locator("#posts-grid b").count() == 0 and "<b>Non-Deterministic</b>" in pg.locator("#posts-grid").inner_text(),
       "post titles are shown as text, not HTML")
    ok(pg.locator('#posts-grid a[href^="javascript:"]').count() == 0, "a non-https link is not clickable as a script")
    ok(pg.locator("#repos-grid .repo-card").count() == 1 and pg.locator("#github-summary-text").inner_text() != "",
       "repos and the activity summary render")
    pg = page(b, {"posts": []}, {"repos": []})
    ok("No posts yet." in pg.locator("#posts-grid").inner_text(), "empty posts state")
    ok("No repositories found." in pg.locator("#repos-grid").inner_text(), "empty repos state")
    pg = page(b, status=500)
    ok("See the last saved list" in pg.locator("#posts-grid").inner_text(), "posts error state links the saved page")
    ok("See the last saved list" in pg.locator("#repos-grid").inner_text(), "repos error state links the saved page")
    pg = page(b, js=False)
    txt = pg.locator("body").inner_text()
    ok("Project Gyaan" in txt and "Staff Software Engineer" in txt, "no-JS: Gyaan and title are in the page")
    ok(pg.locator('a[href="writing.html"]').count() > 0 and pg.locator('a[href="code.html"]').count() > 0,
       "no-JS: links to the plain writing and code pages")
    pg = page(b, POSTS, REPOS, width=390)
    ok(pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), "no sideways scroll at 390px")
    if os.environ.get("AXE_JS"):
        pg = page(b, POSTS, REPOS)
        pg.add_script_tag(path=os.environ["AXE_JS"])
        v = pg.evaluate("async () => (await axe.run(document, {runOnly: ['wcag2a','wcag2aa']})).violations"
                        ".map(x => x.id + ':' + x.nodes.length)")
        ok(v == [], f"axe WCAG 2 A/AA: {v}")
    b.close()
sys.exit(1 if fails else 0)
