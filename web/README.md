# AtlasSOC web page (ibert.se/AtlasSOC)

Static files only. Build the WebAssembly module with `scripts/build-web.sh`, then upload `web/AtlasSOC/`, with the
compressed copies last and the old ones deleted first (see "Smaller WebAssembly download")
(`index.html`, `atlassoc.js`, `atlassoc.css`, `atlassoc.wasm`, `atlassoc-preview.jpg`, `icon.svg`, `sitemap.xml`).
No keys, tokens or tracking are involved; the browser connects to GreyNoise only after the visitor presses Start.

## Search engines
- `index.html` carries the title, description, canonical URL (`https://ibert.se/AtlasSOC/`), Open Graph / Twitter
  tags and JSON-LD (`WebApplication`). The text under the start panel is plain HTML, so crawlers can read it
  without running WebAssembly.
- `robots.txt` only counts at the site root. Merge `web/site-root/robots.txt` into `https://ibert.se/robots.txt`
  (keep the rules already there, and make sure nothing there says `Disallow: /AtlasSOC`).
- The server must not send `X-Robots-Tag: noindex` for `/AtlasSOC/`.
- Optional: add `https://ibert.se/AtlasSOC/sitemap.xml` in Google Search Console and request indexing.

## Headers (`.htaccess` on the host, not in this repository)
Keep `Content-Security-Policy` with `frame-ancestors 'none'` and the other security headers. The page needs
`img-src 'self'` (preview image and icon) and nothing else new. Serve `atlassoc.wasm` as `application/wasm`.

After every upload run `scripts/check-headers.sh` (exit 0 = all present). The meta CSP in `index.html` cannot set
`frame-ancestors`, so if the host loses these headers the page could be framed (clickjacking); the check catches that.

## Smaller WebAssembly download
`scripts/compress-wasm.sh FILE.wasm` writes `.br` and `.gz` copies (about 0.49 and 0.66 MB instead of 1.85 MB), and
`web/wasm-compression.htaccess` makes the host send them to browsers that accept them. The host
prefers a copy to the `.wasm`, so a leftover or half-uploaded copy gives visitors an old or broken program:
- Building removes the old local copies. Run `compress-wasm.sh` after every build.
- When uploading, delete the old copies on the host first, then send the `.wasm` and the page files, and the new copies
  last. Send each file under a temporary name (`<name>.uploading`), compare it, and only then rename it.
- `scripts/deploy_globe.py` does all of this for the globe page, and refuses copies from another build.

## Screen size and pixel density
The core draws a 900-pixel-high frame whose width (1440 to 2160) follows the screen's shape (`web_layout`).
The page scales it into a canvas sized in device pixels (`devicePixelRatio`), and re-fits on resize, rotation,
zoom and moving to another display. Portrait phones get the 16:10 frame letterboxed and a hint to rotate.
