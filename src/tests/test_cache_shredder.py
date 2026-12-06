"""End-to-end tests: a real Chromium, the unpacked extension and a local web server.

What is checked on disk: the HTTP cache (Default/Cache/Cache_Data)
and the V8 code cache (Default/Code Cache/js) of the browser profile.
"""
from conftest import Browser, stays, wait_until


def test_enabled_by_default(browser):
    assert browser.enabled() is True
    assert browser.title() == "Cache Shredder enabled"
    browser.load_page("default")
    assert wait_until(browser.cache_is_empty, timeout=5)


def test_first_install_clears_existing_cache(tmp_path, server, playwright):
    profile = tmp_path / "profile"
    b = Browser(playwright, profile, server).launch(with_extension=False)
    b.load_page("before-install")
    assert wait_until(b.cache_is_full)
    b.close()
    b = Browser(playwright, profile, server).launch()  # the extension is installed now
    try:
        assert wait_until(b.cache_is_empty, timeout=5)
    finally:
        b.close()


def test_click_toggles_and_updates_icon_title(browser):
    browser.click_icon()
    assert browser.enabled() is False
    assert browser.title() == "Cache Shredder disabled"
    browser.click_icon()
    assert browser.enabled() is True
    assert browser.title() == "Cache Shredder enabled"


def test_disabled_browser_caches_normally(browser):
    browser.set_enabled(False)
    browser.load_page("off")
    assert wait_until(browser.cache_is_full)
    assert stays(browser.cache_is_full), "cache must not be touched while disabled"


def test_enabling_clears_existing_cache(browser):
    browser.set_enabled(False)
    browser.load_page("before")
    assert wait_until(browser.cache_is_full)
    browser.set_enabled(True)
    assert wait_until(browser.cache_is_empty, timeout=5)


def test_cache_is_deleted_shortly_after_page_load(browser):
    browser.load_page("on")
    assert wait_until(browser.cache_is_empty, timeout=5), "cache must be deleted after the load"
    assert stays(browser.cache_is_empty)


def test_keeps_working_after_service_worker_restart(browser):
    """Chrome unloads idle MV3 service workers. The original Cache Killer turned itself off here."""
    browser.stop_service_worker()
    browser.page.wait_for_timeout(1000)
    browser.load_page("after-stop")
    assert wait_until(browser.cache_is_empty, timeout=6)
    assert browser.service_worker_was_restarted()
    assert browser.enabled() is True


def test_disabled_state_survives_browser_restart(browser):
    browser.set_enabled(False)
    browser.restart()
    assert browser.enabled() is False
    assert browser.title() == "Cache Shredder disabled"
    browser.load_page("off-after-restart")
    assert wait_until(browser.cache_is_full)
    assert stays(browser.cache_is_full)


def test_enabled_state_survives_browser_restart(browser):
    browser.set_enabled(False)
    browser.set_enabled(True)   # explicitly saved as "on", not just the default
    browser.restart()
    assert browser.enabled() is True
    assert browser.title() == "Cache Shredder enabled"
    browser.load_page("on-after-restart")
    assert wait_until(browser.cache_is_empty, timeout=5)


def test_requests_are_not_modified(browser, server):
    """Sites must not be able to tell whether the extension is on: identical request headers."""
    def headers_of_big_js():
        hs = [h for path, h in server.requests if path.startswith("/big.js")]
        assert hs, "big.js was not requested"
        return hs[-1]

    browser.set_enabled(False)
    browser.page.goto(server.url + "?h1")  # first load -> from the network
    off = headers_of_big_js()

    browser.set_enabled(True)              # enabling clears the cache -> network again
    server.requests.clear()
    browser.page.goto(server.url + "?h2")
    on = headers_of_big_js()

    assert sorted(off) == sorted(on)
    for name in off:
        if name.lower() != "referer":      # the referer contains the page query string
            assert off[name] == on[name], name
