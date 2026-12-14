"""Playwright regression for the static benchmark center, using local files only.

    python -B scripts/check_external_bench.py OUTPUT_DIRECTORY
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from playwright.sync_api import expect, sync_playwright

DOCS = Path(__file__).resolve().parents[1] / "docs"
CROSS = (DOCS / "cross-domain.json").read_bytes()
ARCHIVE = (DOCS / "benchmark-results.json").read_bytes()
DATA = json.loads(CROSS)
CASES = DATA["cases"]
DATASET = DATA["dataset"]
N = len(CASES)
URI = "https://offline.test/benchmark.html"


def encoded(value):
    return json.dumps(value, ensure_ascii=False).encode("utf8")


def classify(x, d):
    if d in ("review", "error"):
        return d
    if x["expected"]:
        return "correct" if d == "allow" else "false_hold"
    return "correct" if d == "block" else "false_pass"


def verify(report, systems):
    assert report["dataset"] == DATASET and report["schema"] == 1
    assert len(report["systems"]) == len(systems)
    assert len(report["tasks"]) == N
    transitions = []
    for row, src in zip(report["tasks"], CASES):
        assert row["id"] == src["id"] and row["text"] == src["text"]
        assert row["expected"] is src["expected"] and row["family"] == src["family"]
        assert len(row["outputs"]) == len(systems)
        for got, sysmap in zip(row["outputs"], systems):
            d = sysmap[src["id"]]
            assert got["decision"] == d and got["status"] == classify(src, d)
        if len(systems) == 2:
            x, y = row["outputs"]
            change = ("same" if x["decision"] == y["decision"] else
                      "fixed" if y["status"] == "correct" else
                      "regressed" if x["status"] == "correct" else "changed")
            assert row["change"] == change
            transitions.append(change)
    if transitions:
        assert report["paired"] == {k: transitions.count(k) for k in ("same", "fixed", "regressed", "changed")}
    else:
        assert report["paired"] is None
    for result, sysmap in zip(report["systems"], systems):
        assert {f["id"] for f in result["families"]} == {f["id"] for f in DATA["families"]}
        for group in [result["overall"], *result["families"]]:
            subset = [x for x in CASES if "id" not in group or group["id"] == x["family"]]
            counts = Counter(classify(x, sysmap[x["id"]]) for x in subset)
            for k in ("correct", "review", "false_pass", "false_hold", "error"):
                assert counts[k] == group[k], (k, counts[k], group[k])
            assert group["total"] == len(subset) == sum(counts.values())
            assert group["automatic"] == len(subset) - counts["review"] - counts["error"]
            assert group["expected_allow"] == sum(x["expected"] for x in subset)
            assert group["expected_block"] == len(subset) - group["expected_allow"]
            assert group["review_expected_allow"] == sum(x["expected"] and sysmap[x["id"]] == "review" for x in subset)
            assert group["review_expected_block"] == counts["review"] - group["review_expected_allow"]


def submission(name, shift):
    return {"schema": 1, "dataset": DATASET, "system": name, "predictions": [
        {"id": x["id"], "decision": ("allow", "review", "error", "block")[(i + shift) % 4]}
        for i, x in reversed(list(enumerate(CASES)))]}


def journey(page, out, width, en):
    q = page.locator
    page.set_default_timeout(4000)
    net, errors = [], []
    status = {"cross-domain.json": 200, "benchmark-results.json": 200}
    page.on("pageerror", lambda e: errors.append(str(e)))
    local_files = {"benchmark.html": (DOCS / "benchmark.html").read_bytes(),
                   "cross-domain.json": CROSS, "benchmark-results.json": ARCHIVE}

    def serve(r):
        url = r.request.url
        name = url.rsplit("/", 1)[1]
        if url != "https://offline.test/" + name or name not in local_files or r.request.method != "GET":
            net.append(url)
            r.abort()
        else:
            r.fulfill(status=status.get(name, 200), body=local_files[name],
                      content_type="text/html; charset=utf-8" if name.endswith(".html") else "application/json")

    page.route("https://**/*", serve)
    page.route("http://**/*", serve)
    page.goto(URI, wait_until="networkidle")
    if en:
        q("#lang").click()
    prefix = f"{width}-{'en' if en else 'zh'}"

    def download(selector, name):
        with page.expect_download() as event:
            q(selector).click()
        path = out / (prefix + "-" + name)
        event.value.save_as(path)
        return path.read_bytes()

    def upload(slot, obj):
        q("#upload" + slot).set_input_files(
            dict(name=slot + ".json", mimeType="application/json",
                 buffer=obj if isinstance(obj, bytes) else encoded(obj)))

    def open_tab(name):
        q(f'nav [href="#{name}"]').click()
        expect(q(f'nav [href="#{name}"]')).to_have_attribute("aria-current", "page")

    def screenshot(name, top=True):
        if top:
            page.evaluate("scrollTo(0,0)")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (prefix, name)
        page.screenshot(path=out / f"{prefix}-{name}.png")

    def report(name):
        return json.loads(download("#compareDownload", name + ".json"))

    # Archived results and the legacy controls stay on their own denominator.
    expect(q(".tile")).to_have_count(40)
    expect(q("#metrics tbody tr")).to_have_count(10)
    q('[data-phase="0"][data-index="6"]').click()
    page.keyboard.press("ArrowRight")
    expect(q("#inspector")).to_contain_text(json.loads(ARCHIVE)["cases"][7]["id"])
    q("#filter").select_option("changed")
    assert q(".tile:enabled").count() == 2 * sum(
        x["before"]["allowed"] != x["after"]["allowed"] for x in json.loads(ARCHIVE)["cases"])
    q("#filter").select_option("all")
    assert download("#download", "archive.json") == ARCHIVE
    screenshot("archive")
    open_tab("agent")
    expect(q("#content tbody tr")).to_have_count(5)
    open_tab("people")
    assert len(download("#protocol", "pilot.md")) > 150

    open_tab("cross")
    expect(q("[data-task]")).to_have_count(N)
    screenshot("cross")
    assert download("#download", "cross-source.json") == CROSS
    cross = report("cross")
    verify(cross, [{x["id"]: x[k]["decision"] for x in CASES} for k in ("before", "after")])
    q(".familyGrid summary").click()
    expect(q(".familyName")).to_have_count(len(DATA["families"]))
    q("[data-family]").first.click()
    f = DATA["families"][0]["id"]
    expect(q("[data-task]")).to_have_count(sum(x["family"] == f for x in CASES))
    q("#familyFilter").select_option("")
    q("[data-task]").nth(2).click()
    expect(q("#taskDetail")).to_contain_text(CASES[2]["text"])
    q('[data-move="1"]').click()
    expect(q("#taskDetail")).to_contain_text(CASES[3]["id"])
    q("#taskDetail").scroll_into_view_if_needed()
    screenshot("inspect", False)
    open_tab("compare")
    screenshot("import")
    tasks = json.loads(download("#tasksDownload", "tasks.json"))
    template = json.loads(download("#templateDownload", "template.json"))
    assert tasks == {"dataset": DATASET, "schema": 1, "tasks": [
        {k: x[k] for k in ("id", "text", "source", "rule", "family")} for x in CASES]}
    assert template == {"dataset": DATASET, "schema": 1, "system": "", "predictions": [
        {"id": x["id"], "decision": ""} for x in CASES]}
    a, b = submission("System <b>A</b>", 0), submission("System B", 2)
    maps = [{p["id"]: p["decision"] for p in s["predictions"]} for s in [a, b]]
    with page.expect_file_chooser() as choice:
        q('label[for="uploadA"]').click()
    choice.value.set_files(dict(name="A.json", mimeType="application/json", buffer=encoded(a)))
    expect(q(".slot .valid")).to_have_count(1)
    verify(report("one"), maps[:1])
    assert not q(".slot b").count()
    upload("B", b)
    expect(q(".slot .valid")).to_have_count(2)
    comparison = report("comparison")
    verify(comparison, maps)
    q(".totals").scroll_into_view_if_needed()
    screenshot("comparison", False)
    for kind in ("false_pass", "false_hold", "review", "error", "different", "fixed", "regressed"):
        q("#outcomeFilter").select_option(kind)
        matches = [x for x in comparison["tasks"] if x["change"] == kind or
                   kind == "different" and x["change"] != "same" or any(y["status"] == kind for y in x["outputs"])]
        expect(q("[data-task]")).to_have_count(len(matches))
        if matches:
            expect(q("#taskDetail")).to_contain_text(matches[0]["text"])
    q("#lang").click()
    verify(report("filtered"), maps)
    q("#lang").click()
    p = a["predictions"]

    def first(**kwargs):
        return {**a, "predictions": [{**p[0], **kwargs}] + p[1:]}

    invalid = [
        template, tasks, DATA, comparison, json.loads(ARCHIVE), {**a, "schema": "1"},
        encoded(a).replace(b'"schema": 1', b'"schema": 1.00000000000000001'),
        encoded(a).replace(b'"schema": 1', b'"schema": 1e0'),
        {**a, "schema": True}, {**a, "dataset": "oa-cross-0"}, {**a, "system": 42},
        {**a, "system": " "}, {**a, "system": "x" * 81}, {**a, "extra": True},
        {**a, "predictions": None}, {**a, "predictions": p[:-1]},
        {**a, "predictions": p[:-1] + [p[0]]}, first(id="other"), first(id=7), first(expected=True),
        first(decision=True), first(decision="ALLOW"), first(decision=None), first(decision=""),
        encoded(a).replace(b'"schema": 1', b'"schema": 2, "sche\\u006da": 1'), b"\xff", b'{'
    ]
    for i, bad in enumerate(invalid):
        upload("B", bad)
        expect(q(".slot .invalid")).to_have_count(1)
        expect(q("#compareDownload")).to_have_count(0)
        expect(q(".totals")).to_have_count(0)
        if bad == {**a, "predictions": p[:-1]}:
            expect(q(".slot .invalid")).to_contain_text(p[-1]["id"])
            screenshot("incomplete")
    q('[data-clear="1"]').click()
    verify(report("after-remove"), maps[:1])
    open_tab("cross")
    open_tab("compare")
    expect(q(".slot .valid")).to_have_count(1)
    if width == 1366 and not en:
        status["cross-domain.json"] = 503
        page.reload(wait_until="networkidle")
        expect(q("#retryCross")).to_be_visible()
        status["cross-domain.json"] = 200
        q("#retryCross").click()
        expect(q("#tasksDownload")).to_be_visible()
        status["benchmark-results.json"] = 503
        page.goto(URI + "#verifier")
        page.reload(wait_until="networkidle")
        expect(q("#retry")).to_be_visible()
        open_tab("cross")
        expect(q("[data-task]")).to_have_count(N)
        status["benchmark-results.json"] = 200
        open_tab("verifier")
        q("#retry").click()
        expect(q(".tile")).to_have_count(40)
        page.goto((DOCS / "benchmark.html").as_uri() + "#compare")
        q("#localCross").set_input_files(str(DOCS / "benchmark-results.json"))
        expect(q("#retryCross")).to_be_visible()
        q("#localCross").set_input_files(str(DOCS / "cross-domain.json"))
        expect(q("#tasksDownload")).to_be_visible()
        # Inlined downloads and direct homepage links need no running service.
        inline = (DOCS / "benchmark.html").read_text(encoding="utf8")
        for name, raw in (("archive", ARCHIVE), ("cross", CROSS)):
            safe = raw.decode("utf8").replace("<", "\\u003c")
            inline = inline.replace("<script>", '<script type="application/json" id="embedded-' +
                                    name + '">' + safe + "</script><script>", 1)
        html = out / "benchmark-inline.html"
        html.write_text(inline, encoding="utf8")
        page.goto(html.as_uri() + "#compare")
        expect(q("#templateDownload")).to_be_visible()
        open_tab("verifier")
        expect(q(".tile")).to_have_count(40)
        open_tab("cross")
        expect(q("[data-task]")).to_have_count(N)
    page.goto((DOCS / "index.html").as_uri())
    expect(q("footer")).to_contain_text("0.12.0")
    expect(q(".benchCompare")).to_have_attribute("href", "benchmark.html#compare")
    expect(q("#acceptSale")).to_be_enabled()
    if width == 1366:
        assert q("#acceptSale").bounding_box()["y"] < 726
    screenshot("home")
    q(".benchCompare").click()
    expect(q('nav [href="#compare"]')).to_have_attribute("aria-current", "page")
    assert not net and not errors, (net, errors)
    print("PASS", prefix, N, "tasks", len(invalid), "invalid submissions", flush=True)


def main(out):
    out.mkdir(exist_ok=True, parents=True)
    print("Input SHA-256", sha256(CROSS).hexdigest(), flush=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        for width, en in [(1366, False), (390, False), (320, True), (998, True)]:
            page = browser.new_page(locale="en-US" if en else "zh-CN", viewport={"width": width, "height": 890})
            try:
                journey(page, out, width, en)
            except Exception:
                print(page.url, page.evaluate("document.body.innerText.slice(0, 220)").encode("unicode_escape"), flush=True)
                page.screenshot(path=out / "failure.png")
                raise
            finally:
                page.close()
        browser.close()


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
