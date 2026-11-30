"""Verify deployed public HTML against the checked-out release."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlsplit
import hashlib
import sys
import time
from editorial_gate import Page, HOST, LANG, public_path

def verify(path, root):
    name = path.relative_to(root).as_posix()
    route = public_path(name)
    local = path.read_bytes()
    expected = Page(path)
    token = hashlib.sha256(local).hexdigest()[:16]
    url = "https://" + HOST + route
    error = "not fetched"
    for attempt in range(4):
        try:
            request = Request(url + "?editorial=" + token, headers={
                "User-Agent": "BitKultur-Editorial-Live-Verification/1.0",
                "Cache-Control": "no-cache", "Accept": "text/html"})
            with urlopen(request, timeout=15) as response:
                target = urlsplit(response.geturl())
                if response.status != 200 or target.hostname != HOST or target.path != route:
                    raise ValueError("unexpected HTTP response or redirect: " + response.geturl())
                body = response.read()
                if body == local:
                    return True, "PASS exact HTML " + url
                if Page(html=body.decode("utf-8")).fingerprint() == expected.fingerprint():
                    return True, "PASS equivalent HTML content " + url
                raise ValueError("public HTML does not match release")
        except Exception as exc:
            error = str(exc)
            if attempt < 3:
                time.sleep(3 * (attempt + 1))
    return False, "FAIL " + url + ": " + error

def main():
    root = Path(".").resolve()
    paths = [root / "index.html"]
    for lang, folder in LANG.items():
        paths.extend([root / lang / "index.html", root / lang / "lexikon/index.html"])
        paths.extend(sorted((root / folder).glob("*/index.html")))
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda p: verify(p, root), paths))
    for _, message in results:
        print(message, flush=True)
    print("LIVE verification:", sum(ok for ok, _ in results), "/", len(results), flush=True)
    return 0 if all(ok for ok, _ in results) else 1

if __name__ == "__main__":
    sys.exit(main())
