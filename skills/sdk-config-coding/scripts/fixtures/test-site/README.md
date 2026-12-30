# Local test site

A synthetic site for testing how sdk-config-coding injects a draft SDK Config. Not customer data.

- `with-config/`: pages that load the site's own SDK Config from `/static/acoConnectSdkConfig.js` (a stand-in that only logs). A network mock replaces it with the draft.
- `no-config/`: pages with no SDK Config, for the draft loader userscript plus a mock on `/__acoustic-draft/sdk-config.js`.
- Each folder has `a.html` linking to `b.html`, to check that injection survives a full page load.
- `sdk-config.js`: the draft. Its `initLogSignal()` is SDK-config-assistant's framework (`assets/initLogSignal.js`) cut down to one `pageView` signal, so a working draft logs "fake pageView signal" in the console on every page. It loads the real SDK from the Acoustic CDN, posts to this server's `/collector` (nothing reaches Acoustic), and logs timing lines starting `[timing]`. If the framework changes, rebuild it the same way: a draft whose `initLogSignal()` only returns `cfg` loads but never logs a signal.

Serve it with `python3 serve.py [port]` (default 8765). Every request is logged, so you can see whether a mocked request reached the server.
