"""Guards app/browser_fixes.py: both fixes depend on Streamlit's page structure,
so a Streamlit upgrade that breaks them fails here. `server` is in conftest.py."""

import pytest
from playwright.sync_api import Browser, Page, expect

TOUCH_TARGET_PX = 44


def test_page_language_is_portuguese(server: str, page: Page):
    page.goto(f"{server}/configuracoes")
    expect(page.get_by_role("heading", name="Configurações", level=1)).to_be_visible()
    expect(page.locator("html")).to_have_attribute("lang", "pt-BR")


def test_headings_are_compact_and_sequential(server: str, page: Page):
    page.goto(f"{server}/configuracoes")
    title = page.get_by_role("heading", name="Configurações", level=1)
    expect(title).to_be_visible()
    expect(page.get_by_role("heading", name="Corpo", level=2)).to_be_visible()
    assert page.locator("h3").count() == 0
    assert title.evaluate("el => getComputedStyle(el).fontSize") == "28px"
    # No "Link to heading" anchors and no English Enter hint in the form.
    assert page.get_by_role("link", name="Link to heading").count() == 0
    page.get_by_label("Jejum: mínimo").focus()
    expect(page.get_by_text("Press Enter to submit form")).to_have_count(0)


@pytest.fixture
def touch_page(browser: Browser):
    context = browser.new_context(viewport={"width": 1024, "height": 768}, is_mobile=True, has_touch=True)
    yield context.new_page()
    context.close()


def test_touch_screens_get_44px_targets(server: str, touch_page: Page):
    touch_page.goto(f"{server}/configuracoes")
    expect(touch_page.get_by_label("Jejum: mínimo")).to_be_visible()
    targets = {
        "menu": touch_page.get_by_test_id("stSidebarNavLink").first,
        "number field": touch_page.get_by_test_id("stNumberInputContainer").first,
        "text field": touch_page.get_by_test_id("stTextInputRootElement").first,
        "button": touch_page.get_by_role("button", name="Fazer backup agora"),
    }
    heights = {name: locator.bounding_box()["height"] for name, locator in targets.items()}
    assert all(height >= TOUCH_TARGET_PX for height in heights.values()), heights


def test_mouse_keeps_compact_targets(server: str, page: Page):
    page.goto(f"{server}/configuracoes")
    link = page.get_by_test_id("stSidebarNavLink").first
    expect(link).to_be_visible()
    assert link.bounding_box()["height"] < TOUCH_TARGET_PX
