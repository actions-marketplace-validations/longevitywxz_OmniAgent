"""Exercise the five editable examples without a server or any network access.

Run with a writable evidence directory, e.g. python scripts/check_industry_pages.py out.
"""
from pathlib import Path
import sys

from playwright.sync_api import expect, sync_playwright

DOCS = Path(__file__).resolve().parents[1] / "docs"


def inlined(out):
    html = (DOCS / "index.html").read_text("utf8")
    for file in ("oa-browser.js", "local-csv.js"):
        tag = f'<script src="{file}"></script>'
        assert html.count(tag) == 1
        html = html.replace(tag, "<script>" + (DOCS / file).read_text("utf8") + "</script>")
    offline = out / "industry-offline.html"
    offline.write_text(html, "utf8")
    return offline


def exercise(page, cn, width, start, out):
    prefix = ("zh" if cn else "en") + "-" + str(width)
    network, errors = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def disallow(route):
        network.append(route.request.url)
        route.abort()

    page.route("https://**/*", disallow)
    page.route("http://**/*", disallow)
    page.set_default_timeout(3500)
    q = page.locator
    page.goto(start.as_uri(), wait_until="networkidle")
    expect(q("[data-case]")).to_have_count(5)
    expect(q("#benchLink")).to_have_attribute("href", "benchmark.html")
    expect(q("#saveSale")).to_have_text("下载示例 TXT" if cn else "Download sample TXT")
    assert "draft.docx" not in q("#sales").inner_text()

    def checked():
        expect(q("#editSale")).to_be_enabled()
        expect(q("#editSale")).to_have_text("编辑文稿" if cn else "Edit text")
        assert page.evaluate("document.documentElement.scrollWidth===innerWidth")

    def capture(name):
        checked()
        page.screenshot(path=out / f"{prefix}-{name}.png")

    def case(name):
        q(f'[data-case="{name}"]').click()
        checked()
        expect(q(f'[data-case="{name}"]')).to_have_attribute("aria-pressed", "true")
        expect(q(".draft32 h3")).to_contain_text(name + ".txt")
        if width <= 700:
            assert q(".scenes").bounding_box()["y"] < 30

    def edit(i, text):
        q("#editSale").click()
        expect(q("#saveSale")).to_be_disabled()
        q("#salesText textarea").nth(i).fill(text)
        q("#editSale").click()
        checked()

    def download(name):
        with page.expect_download() as event:
            q("#saveSale").click()
        assert event.value.suggested_filename == f"OmniAgent-{name}.txt"
        path = out / f"{prefix}-{name}.txt"
        event.value.save_as(path)
        return path.read_text("utf8")

    def click(key):
        q("#" + key).click()
        checked()

    def counts(good, bad, review):
        for cls, num in (("correct", good), ("wrong", bad), ("manual", review)):
            expect(q("#salesText ." + cls)).to_have_count(num)

    checked()
    counts(0, 2, 1)
    assert q("#sourceRows tr").all_inner_texts() == (
        ["2\t华东\t一季度\t120\t万元", "3\t华南\t一季度\t80\t万元", "4\t华东\t二季度\t120\t万元"]
        if cn else ["2\tEast\tQ1\t120\t¥10k", "3\tSouth\tQ1\t80\t¥10k", "4\tEast\tQ2\t120\t¥10k"]
    )
    if width == 1366:
        assert q("#acceptSale").bounding_box()["y"] < 726
    if width <= 700:
        q("#trySale").click()
    capture("sales")
    click("checkSale")
    counts(2, 0, 1)
    click("acceptSale")
    counts(2, 0, 1)
    txt = download("sales")
    assert "[R1]" in txt and "80" in txt and ("已标记待核实" if cn else "Flagged for review") in txt
    edit(0, "华东一季度销售额为1万元[R3]。" if cn else "East Q1 sales were 1 × ¥10k [R3].")
    click("acceptSale")
    counts(2, 0, 1)
    expect(q("#salesText")).to_contain_text("120")

    case("finance")
    counts(1, 1, 0)
    expect(q("#whySale")).to_contain_text("(120 − 100) ÷ 100 × 100% = 20%")
    capture("finance")
    click("acceptSale")
    counts(2, 0, 0)
    assert ("同比增长20%" if cn else "rose by 20% YoY") in download("finance")
    click("undoSale")
    counts(1, 1, 0)
    sentences = (
        ["2025年收入同比没有增长20%[R2]。", "2025年收入同比并未增长20%[R2]。",
         "预计2025年收入同比增长20%[R2]。", "2025年收入同比增长20个百分点[R2]。",
         "2024年收入同比增长20%[R1]。", "2025年收入同比增长20%[R2]，未达预期。"]
        if cn else
        ["2025 revenue did not rise by 20% YoY [R2].", "2025 revenue rose by 20 percentage points YoY [R2].",
         "2024 revenue rose by 20% YoY [R1].", "2025 revenue rose by 20% YoY [R2]. Expected."]
    )
    for s in sentences:
        edit(1, s)
        counts(1, 0, 1)
        expect(q("#checkSale")).to_be_hidden()
    edit(1, "2025年收入较上年增长20.000%[R2]。" if cn else "2025 revenue rose by 20.000% YoY [R2].")
    counts(2, 0, 0)
    edit(1, "2025年收入同比下降20%[R1]。" if cn else "2025 revenue fell by 20% YoY [R1].")
    click("acceptSale")
    counts(2, 0, 0)

    case("research")
    counts(0, 2, 1)
    capture("research")
    if width <= 700:
        box = q("#acceptSale").bounding_box()
        assert box["y"] + box["height"] <= page.viewport_size["height"]
    click("checkSale")
    counts(2, 0, 1)
    assert "37 MPa" in download("research")
    edit(0, "试样 A 在25℃时的拉伸强度为42 Pa[R1]。" if cn else "Sample A at 25 °C measured 42 Pa [R1].")
    counts(1, 0, 2)

    case("model")
    counts(0, 2, 0)
    capture("model")
    expect(q("#whySale")).to_contain_text("v2")
    click("acceptSale")
    expect(q("#whySale")).to_contain_text("验证集" if cn else "Validation")
    click("acceptSale")
    counts(2, 0, 0)
    assert "[R3]" in download("model")
    edit(0, "模型 A v1 在测试集的准确率为1%[R1]。" if cn else "Model A v1 test accuracy was 1% [R1].")
    click("acceptSale")
    counts(2, 0, 0)
    expect(q("#salesText")).to_contain_text("v1")

    case("agent")
    counts(0, 1, 0)
    expect(q(".toolCheck")).to_contain_text("48")
    expect(q("#salesText .wrong")).to_contain_text("84")
    capture("agent")
    click("acceptSale")
    counts(1, 0, 0)
    assert download("agent").count("48") >= 2
    edit(0, "订单 A-17 在6月交付84件[R2]。" if cn else "Order A-17 shipped 84 units in June [R2].")
    counts(0, 0, 1)
    edit(0, "订单 A-17 在5月交付48件[R2]。" if cn else "Order A-17 shipped 48 units in May [R2].")
    counts(0, 1, 0)
    click("checkSale")
    counts(1, 0, 0)
    q("#editSale").click()
    literal = "<b>review this</b>" + "x" * 420
    q("#salesText textarea").fill(literal)
    case("research")
    counts(1, 0, 2)
    case("agent")
    expect(q("#salesText")).to_contain_text(literal)
    expect(q("#salesText b")).to_have_count(0)
    q("#lang").click()
    expect(q("#salesText")).to_contain_text(literal)
    q("#lang").click()
    checked()
    click("again")
    counts(0, 1, 0)
    case("finance")
    counts(2, 0, 0)
    # A previous asynchronous check must not repaint the newly selected example.
    page.evaluate("""() => {
        for (const key of ['sales','model','agent','finance'])
            document.querySelector('[data-case="' + key + '"]').click()
    }""")
    checked()
    expect(q(".draft32 h3")).to_contain_text("finance.txt")
    counts(2, 0, 0)
    q('.notes32 a[href="#install"]').click()
    expect(q("#install")).to_be_in_viewport()
    expect(q("#install")).to_contain_text("Word")
    q('a[href="#local"]').first.click()
    expect(q("#demo")).to_be_hidden()
    q("#csv-back").click()
    expect(q(".scenes")).to_be_in_viewport()
    counts(2, 0, 0)
    assert not errors and not network, (errors, network)
    print("PASS", prefix, "sales, finance, research, model, agent, state, routes, no network", flush=True)


def main(out):
    out.mkdir(exist_ok=True, parents=True)
    offline = inlined(out)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        for cn, width in [(True, 1366), (False, 1366), (False, 998), (True, 390), (False, 320)]:
            page = browser.new_page(locale="zh-CN" if cn else "en-US",
                                    viewport={"width": width, "height": 844 if width < 600 else 768})
            try:
                exercise(page, cn, width, offline if width < 600 else DOCS / "index.html", out)
            except Exception:
                page.screenshot(path=out / "failure.png")
                raise
            finally:
                page.close()
        browser.close()


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
