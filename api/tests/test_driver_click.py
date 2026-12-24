from talnex_ai.testing.runner.actions import Click, Target
from talnex_ai.testing.runner.driver import PlaywrightDriver


class Element:
    def __init__(self, page, fail_normal):
        self.page, self.fail_normal, self.clicks = page, fail_normal, []

    def click(self, timeout, force=False):
        self.clicks.append(force)
        if not force and self.fail_normal:
            if self.page.change_on_slow_click:
                self.page.text = "after"
            raise TimeoutError("Locator.click: Timeout 8000ms exceeded.")


class Page:
    url = "https://site.test/"

    def __init__(self, change_on_slow_click):
        self.text, self.change_on_slow_click = "before", change_on_slow_click

    def evaluate(self, script):
        return self.text


def driver(change_on_slow_click):
    d = PlaywrightDriver.__new__(PlaywrightDriver)
    d.page = Page(change_on_slow_click)
    element = Element(d.page, fail_normal=True)
    d._find = lambda target, use="click": element
    return d, element


CLICK = Click(type="click", target=Target(kind="text", name="Create account"))


def test_a_slow_click_that_changed_the_page_counts_as_done():
    d, element = driver(change_on_slow_click=True)
    d._click(CLICK)
    assert element.clicks == [False]  # no second click: that could press the next page's button


def test_a_slow_click_that_changed_nothing_is_tried_once_without_the_checks():
    d, element = driver(change_on_slow_click=False)
    d._click(CLICK)
    assert element.clicks == [False, True]
