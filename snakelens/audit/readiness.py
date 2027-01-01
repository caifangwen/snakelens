"""Bounded observation of the main content and same-origin data requests."""
import time
from urllib.parse import urlsplit

ROOT = ':is(main,article,[role="main"],#main,.entry-content)'
SHELL = ROOT + ' :is(.skeleton,.skeleton-loader,[data-loading="true"],[aria-busy="true" i])'
BUSY = ROOT + '[aria-busy="true" i],' + SHELL


def track(page, url):
    pending = set()
    origin = urlsplit(url).netloc

    def start(request):
        if request.resource_type in ("xhr", "fetch") and urlsplit(request.url).netloc == origin:
            pending.add(request)

    page.on("request", start)
    page.on("requestfinished", pending.discard)
    page.on("requestfailed", pending.discard)
    return pending


def settle(page, pending, deadline, minimum):
    # Retain the configured minimum. Ignore clocks and animations outside main.
    start = time.monotonic()
    end = min(deadline, start + minimum/1000 + 2.5)
    observer = page.evaluate_handle("""([root, busy]) => {
        const state = {last: performance.now()};
        const observer = new MutationObserver(records => {
            if (records.some(r => (r.target.parentElement?.closest(root) ||
                    r.target.closest?.(root) ||
                    [...r.addedNodes].some(n => n.matches?.(root))))) {
                state.last = performance.now();
            }
        });
        observer.observe(document, {childList:true, subtree:true, characterData:true,
            attributeFilter:['aria-busy','data-loading','hidden']});
        const shell = document.querySelector(busy);
        if (shell) shell.scrollIntoView({block:'nearest'});
        return {ready: () => performance.now()-state.last >= 200 &&
                ![...document.querySelectorAll(busy)].some(x => x.getClientRects().length),
                stop: () => observer.disconnect()};
    }""", [ROOT, BUSY])
    try:
        while time.monotonic() < end:
            if (time.monotonic()-start >= minimum/1000 and not pending
                    and observer.evaluate("watch => watch.ready()")):
                break
            page.wait_for_timeout(max(1, min(75, (end-time.monotonic())*1000)))
    finally:
        observer.evaluate("watch => watch.stop()")
        observer.dispose()
