"""The local site server shows what is on disk now, and does not stall.

`scripts/site/serve_site.py` is how a change to the site is looked at before
it is pushed. Two things about it are not optional, because each has already
cost a review of a page that was not the page:

- **Nothing it serves may be reused by the browser.** With no caching
  header, Chrome keeps a script or a sheet for a share of its age and a
  reload goes on showing the old one (2026-12-23: a rebuilt study page
  "still the old one" after its files had changed).
- **One idle connection must not block the rest.** A browser opens
  connections ahead of need and sends nothing on them.
"""

from __future__ import annotations

import importlib.util
import socket
import threading
import urllib.request
from functools import partial
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _serve(directory: Path):
    """Start the site's own handler over `directory` on a free port.

    In: a folder to serve. Out: `(server, base_url)`, the server already
    answering on a daemon thread; the caller shuts it down. The module is
    loaded from its path because `scripts/` is not a package.
    """
    spec = importlib.util.spec_from_file_location("serve_site", ROOT / "scripts" / "site" / "serve_site.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    server = module.Server(("127.0.0.1", 0), partial(module.Handler, directory=str(directory)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def test_nothing_served_may_be_kept_by_the_browser(tmp_path: Path) -> None:
    (tmp_path / "page.js").write_text("// one\n")
    server, base = _serve(tmp_path)
    try:
        with urllib.request.urlopen(f"{base}/page.js", timeout=5) as response:
            assert response.headers["Cache-Control"] == "no-store"
            assert response.read() == b"// one\n"
    finally:
        server.shutdown()
        server.server_close()


def test_an_idle_connection_does_not_block_the_next_request(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("<p>here</p>")
    server, base = _serve(tmp_path)
    idle = socket.create_connection(server.server_address, timeout=5)
    try:
        with urllib.request.urlopen(f"{base}/index.html", timeout=5) as response:
            assert response.status == 200
    finally:
        idle.close()
        server.shutdown()
        server.server_close()
