// ==UserScript==
// @name         Acoustic SDK Config draft loader
// @namespace    acoustic-connect
// @version      1.0
// @description  Lets sdk-config-coding load a draft SDK Config into a site that has none. Does nothing until Claude turns it on for a tab.
// @author       Acoustic
// @match        *://*/*
// @run-at       document-start
// @grant        none
// @noframes
// ==/UserScript==

// Installed once, for every site. It does nothing on its own: only in a tab where
// sdk-config-coding has set the `acousticDraft` flag in sessionStorage does it add
// a <script> for /__acoustic-draft/sdk-config.js on the site's own domain. A network
// mock in that tab answers that request with the local draft, so the site's server
// never sees it. The flag is per tab and per domain, and ends when the tab closes.
//
// It asks for the draft before the page's own scripts run, but an added <script> doesn't
// hold up the page: the draft runs when it arrives, which on a fast page is after the
// page has loaded, as with an async tag. The SDK initialises at DOMContentLoaded, or
// straight away if that has passed.

(function () {
    'use strict';
    if (!/^https?:$/.test(location.protocol)) return;
    if (sessionStorage.getItem('acousticDraft') !== '1') return;

    function insert() {
        const script = document.createElement('script');
        script.src = location.origin + '/__acoustic-draft/sdk-config.js';
        document.head.appendChild(script);
    }

    // At document-start there may be no <head> yet (not even an <html>).
    if (document.head) {
        insert();
        return;
    }
    const observer = new MutationObserver(function () {
        if (document.head) {
            observer.disconnect();
            insert();
        }
    });
    observer.observe(document, { childList: true, subtree: true });
}());
