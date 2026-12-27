"""Serve the whole site locally, the way vercel.json wires it in production.

`vercel.json` serves `public/` filesystem-first (the cover page is its
`index.html`) and rewrites the extensionless routes — `/rules`, `/rung0` and
the rest — onto files inside it. There is no single command that reproduces
that locally, so reviewing a change to the cover page and the visualizers
together meant three terminals and a guess. This is that one command:

    bash scripts/site/vercel_build.sh          # build public/
    uv run python scripts/site/serve_site.py   # http://localhost:4321

Stdlib only, so it can never break on the solver's numeric stack.
"""

import argparse
import json
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "public"

# Read from vercel.json rather than mirrored by hand: a hand copy silently
# missed each new rung's rewrite, which is the one thing this server exists
# to reproduce. "/" needs no rule: SimpleHTTPRequestHandler serves a
# directory's index.html, the same filesystem-first default Vercel applies.
REWRITES = {
    rule["source"]: rule["destination"]
    for rule in json.loads((ROOT / "vercel.json").read_text())["rewrites"]
}


class Handler(SimpleHTTPRequestHandler):
    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0].split("#", 1)[0]
        if path in REWRITES:
            self.path = REWRITES[path]
        super().do_GET()

    def end_headers(self) -> None:
        # This server exists to look at a change. Left to itself a browser
        # keeps a script or a sheet for a share of its age, and a reload
        # shows the old one after the file has changed; nothing served here
        # may be kept.
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


# One thread per connection. A browser opens idle connections ahead of need
# and sends nothing on them; a server that takes one connection at a time
# waits on the first of those forever, and every page after it hangs.
Server = ThreadingHTTPServer


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=4321)
    args = parser.parse_args()

    if not PUBLIC.is_dir():
        sys.exit("public/ is missing — run `bash scripts/site/vercel_build.sh` first.")

    handler = partial(Handler, directory=str(PUBLIC))
    with Server(("127.0.0.1", args.port), handler) as httpd:
        print(f"serving the site on http://localhost:{args.port}", flush=True)
        httpd.serve_forever()


if __name__ == "__main__":
    main()
