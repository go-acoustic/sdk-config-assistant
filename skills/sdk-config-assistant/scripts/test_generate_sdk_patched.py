"""
Unit tests for generate_sdk_patched.py: build-note injection and its warning,
Pro-tier overrides, effect enum clamping, the pageView/type2 URL fix, logging
flags by mode, validator modes and loading the base initLogSignal.js.
"""
import io
import os
import pathlib
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(__file__))

import generate_sdk_patched as gen  # noqa: E402  (after path fix)


# ---------------------------------------------------------------------------
# Helper: build a minimal profile dict
# ---------------------------------------------------------------------------
def _profile(tier="Premium", production_domain="www.example.com"):
    return {
        "customer": {
            "tier": tier,
            "productionDomain": production_domain,
            "appKey": "TEST_APP_KEY",
            "collectorUrl": "https://collector.example.com",
        },
        "settings": {"tier": tier, "fakeSignals": True},
        "signals": {},
        "inspection": {},
    }


# ---------------------------------------------------------------------------
# 1. Build-note format
# ---------------------------------------------------------------------------
class TestBuildNote(unittest.TestCase):
    def test_build_note_format(self):
        """build_full_sdk embeds 'Domain - DDMMYYYY' in the SDK string."""
        profile = _profile(production_domain="www.mysite.co.uk")
        sdk = gen.build_full_sdk("function initLogSignal(){}", profile)
        # pattern: domain - DDMMYYYY
        self.assertRegex(sdk, r"www\.mysite\.co\.uk - \d{8}")

    def test_build_note_fallback_domain(self):
        """When productionDomain is absent, uses 'unknown'."""
        profile = _profile()
        del profile["customer"]["productionDomain"]
        sdk = gen.build_full_sdk("function initLogSignal(){}", profile)
        self.assertIn("unknown -", sdk)


# ---------------------------------------------------------------------------
# 2. Pro-tier overrides
# ---------------------------------------------------------------------------
class TestProTierOverrides(unittest.TestCase):
    _PRO_FLAGS = [
        "gestures.enabled = false",
        "ajaxListener.enabled = false",
        "core.frames = {}",
        "domCapture.enabled = false",
        "overstat.enabled = false",
        "mousemove.enabled = false",
    ]

    def _sdk_for_tier(self, tier):
        """Build the SDK Config from the real template for the given tier."""
        return gen.build_full_sdk("function initLogSignal(){}", _profile(tier=tier))

    def test_template_has_injection_point(self):
        """The overrides go in before the first `return config;`; without it they silently vanish."""
        self.assertIn("        return config;", gen.SDK_TEMPLATE_PATH.read_text(encoding="utf-8"))

    def test_pro_tier_injects_all_six_overrides(self):
        sdk = self._sdk_for_tier("Pro")
        for flag in self._PRO_FLAGS:
            self.assertIn(flag, sdk, f"Missing Pro-tier flag: {flag}")

    def test_connect_pro_tier_injects_overrides(self):
        sdk = self._sdk_for_tier("Connect Pro")
        self.assertIn("gestures.enabled = false", sdk)

    def test_connect_pro_hyphen_variant(self):
        sdk = self._sdk_for_tier("connect-pro")
        self.assertIn("gestures.enabled = false", sdk)

    def test_premium_tier_no_overrides(self):
        sdk = self._sdk_for_tier("Premium")
        self.assertNotIn("Pro-tier overrides", sdk)

    def test_ultimate_tier_no_overrides(self):
        sdk = self._sdk_for_tier("Ultimate")
        self.assertNotIn("Pro-tier overrides", sdk)

    def test_promotional_tier_no_overrides(self):
        """'Promotional' contains 'pro' as substring — must NOT trigger Pro-tier."""
        sdk = self._sdk_for_tier("Promotional")
        self.assertNotIn("Pro-tier overrides", sdk)

    def test_approved_tier_no_overrides(self):
        """'Approved' contains 'pro' as substring — must NOT trigger Pro-tier."""
        sdk = self._sdk_for_tier("Approved")
        self.assertNotIn("Pro-tier overrides", sdk)


# ---------------------------------------------------------------------------
# 3. Effect enum clamping (_field_lines)
# ---------------------------------------------------------------------------
class TestEffectClamping(unittest.TestCase):
    def _lines_for_effect(self, source_value="positive"):
        """Call _field_lines with a single 'effect' field mapped via dataLayer."""
        fields = {"effect": {"source": "dataLayer", "path": "ecommerce.effect"}}
        return "\n".join(gen._field_lines(fields))

    def test_effect_output_uses_var_not_const(self):
        out = self._lines_for_effect()
        self.assertIn("var _eff", out)
        self.assertNotIn("const _eff", out)

    def test_effect_clamps_to_positive_or_negative(self):
        out = self._lines_for_effect()
        self.assertIn("_eff === 'negative' ? 'negative' : 'positive'", out)

    def test_effect_has_schema_comment(self):
        out = self._lines_for_effect()
        self.assertIn("neutral", out.lower())  # comment mentions it


# ---------------------------------------------------------------------------
# 4. URL fix — _source_expr type2 fallback
# ---------------------------------------------------------------------------
class TestUrlFix(unittest.TestCase):
    def test_type2_url_uses_href_split(self):
        """type2 fallback must use location.href.split('?')[0], not pathname."""
        expr = gen._source_expr({"source": "type2", "path": "screenview.url"})
        self.assertIn("location.href.split('?')[0]", expr)
        self.assertNotIn("location.pathname", expr)

    def test_type2_url_strips_query_string(self):
        expr = gen._source_expr({"source": "type2", "path": "screenview.url"})
        self.assertIn("split('?')[0]", expr)


# ---------------------------------------------------------------------------
# 5. Build-note substitution warning (stderr)
# ---------------------------------------------------------------------------
class TestBuildNoteWarning(unittest.TestCase):
    def test_warning_on_template_mismatch(self):
        """build_full_sdk warns on stderr when the template has no build-note to replace."""
        with tempfile.TemporaryDirectory() as d:
            tpl = pathlib.Path(d) / "sdk-template.js"
            tpl.write_text(gen.SDK_INSERT_MARKER + "\n        return config;\n", encoding="utf-8")
            err = io.StringIO()
            with patch.object(gen, "SDK_TEMPLATE_PATH", tpl), redirect_stderr(err):
                gen.build_full_sdk("function initLogSignal(){}", _profile(production_domain="www.test.com"))
        self.assertIn("build-note substitution found no match", err.getvalue())

    def test_no_warning_with_real_template(self):
        err = io.StringIO()
        with redirect_stderr(err):
            sdk = gen.build_full_sdk("function initLogSignal(){}", _profile(production_domain="www.mysite.co.uk"))
        # The note must actually land in the build, not just the warning stay silent.
        self.assertRegex(sdk, r'"www\.mysite\.co\.uk - \d{8}"')
        self.assertNotIn("build-note substitution found no match", err.getvalue())


# ---------------------------------------------------------------------------
# Logging flags follow settings.mode (production must turn errorLog off)
# ---------------------------------------------------------------------------
class TestLoggingFlags(unittest.TestCase):
    BASE = "var cfg = { errorLog: true, eventLog: false, signalsLog: true, fakeSignals: true, signals: {} };"

    def _flags(self, mode):
        profile = _profile()
        profile["settings"]["mode"] = mode
        js = gen.configure_init_log_signal(self.BASE, profile)
        return {k: re.search(k + r"\s*:\s*(true|false)", js).group(1)
                for k in ("errorLog", "eventLog", "signalsLog", "fakeSignals")}

    def test_production_flags(self):
        # "production" is the mode the skill writes; "real" is its older name and must behave the same.
        for mode in ("production", "real"):
            with self.subTest(mode=mode):
                f = self._flags(mode)
                self.assertEqual(f["fakeSignals"], "false")
                self.assertEqual(f["errorLog"], "false")
                self.assertEqual(f["eventLog"], "false")
                self.assertEqual(f["signalsLog"], "true")

    def test_test_mode_flags(self):
        f = self._flags("test")
        self.assertEqual(f["fakeSignals"], "true")
        self.assertEqual(f["errorLog"], "true")
        self.assertEqual(f["eventLog"], "false")  # SKILL.md guardrail: off in both modes
        self.assertEqual(f["signalsLog"], "true")

    def test_test_mode_turns_eventlog_off_even_if_base_has_it_on(self):
        profile = _profile()
        profile["settings"]["mode"] = "test"
        js = gen.configure_init_log_signal(self.BASE.replace("eventLog: false", "eventLog: true"), profile)
        self.assertRegex(js, r"eventLog\s*:\s*false")


# ---------------------------------------------------------------------------
# validate_profile.py accepts the production mode under both names
# ---------------------------------------------------------------------------
class TestValidatorModes(unittest.TestCase):
    def test_modes(self):
        import validate_profile as vp
        self.assertEqual(vp.ALLOWED_MODES, {"test", "production", "real"})
        self.assertEqual(vp.PRODUCTION_MODES, {"production", "real"})
        self.assertNotIn("staging", vp.ALLOWED_MODES)


# ---------------------------------------------------------------------------
# load_base(): shipped asset, fallback order, helper injection
# ---------------------------------------------------------------------------
_FAKE_BASE = (
    "function initLogSignal() {\n"
    "    function logEnhanced(x) { return x; }\n"
    "    const help = { cssGet: cssGet, };\n"
    "}\n"
)


class TestLoadBase(unittest.TestCase):
    def test_asset_ships_with_skill(self):
        js = gen._LOCAL_BASE_JS.read_text(encoding="utf-8")
        self.assertIn("function initLogSignal", js)
        self.assertIn("function logEnhanced(", js)
        self.assertIn("cssGet: cssGet,", js)

    def test_explicit_path_injects_helpers(self):
        js = gen.load_base(gen._LOCAL_BASE_JS)
        self.assertIn("jsonLdGet: jsonLdGet,", js)

    def test_no_path_uses_asset_and_injects_helpers(self):
        with patch.object(gen, "fetch_base_from_cdn", side_effect=AssertionError("CDN must not be called")):
            js = gen.load_base(None)
        self.assertIn("jsonLdGet: jsonLdGet,", js)

    def test_missing_explicit_path_falls_back_to_asset(self):
        with patch.object(gen, "fetch_base_from_cdn", side_effect=AssertionError("CDN must not be called")):
            js = gen.load_base(gen.Path("/nonexistent/initLogSignal.js"))
        self.assertIn("jsonLdGet: jsonLdGet,", js)

    def test_missing_asset_falls_back_to_cdn(self):
        with patch.object(gen, "_LOCAL_BASE_JS", gen.Path("/nonexistent/assets/initLogSignal.js")), \
             patch.object(gen, "fetch_base_from_cdn", return_value=_FAKE_BASE) as cdn:
            js = gen.load_base(None)
        cdn.assert_called_once()
        self.assertIn("jsonLdGet: jsonLdGet,", js)

    def test_missing_explicit_path_and_missing_asset_fall_back_to_cdn(self):
        with patch.object(gen, "_LOCAL_BASE_JS", gen.Path("/nonexistent/assets/initLogSignal.js")), \
             patch.object(gen, "fetch_base_from_cdn", return_value=_FAKE_BASE) as cdn:
            js = gen.load_base(gen.Path("/nonexistent/other/initLogSignal.js"))
        cdn.assert_called_once()
        self.assertIn("jsonLdGet: jsonLdGet,", js)

    def test_asset_matches_reviewed_hash(self):
        import hashlib
        digest = hashlib.sha256(gen._LOCAL_BASE_JS.read_bytes()).hexdigest()
        self.assertEqual(
            digest, gen.INIT_LOG_SIGNAL_SHA256,
            "assets/initLogSignal.js changed: follow 'Updating assets/initLogSignal.js' in RELEASING.md",
        )

    def test_invalid_asset_falls_back_to_cdn(self):
        with tempfile.TemporaryDirectory() as d:
            bad = gen.Path(d) / "initLogSignal.js"
            bad.write_text("<html>not the file</html>", encoding="utf-8")
            with patch.object(gen, "_LOCAL_BASE_JS", bad), \
                 patch.object(gen, "fetch_base_from_cdn", return_value=_FAKE_BASE) as cdn:
                js = gen.load_base(None)
        cdn.assert_called_once()
        self.assertIn("jsonLdGet: jsonLdGet,", js)


# ---------------------------------------------------------------------------
# Live-run fixes (2026-12-07): gtag pushes, windowGlobal source, search result count,
# click-triggered signals matched on the clicked element.
# Synthetic fixture only (Acme Retail) — this file is ported to a public repo.
# ---------------------------------------------------------------------------
import copy  # noqa: E402
import difflib  # noqa: E402
import json  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402

_NODE = shutil.which("node")


def _acme_profile():
    return {
        "customer": {"name": "Acme Retail", "productionDomain": "www.acmeretail.com",
                     "appKey": "TEST_APP_KEY", "collectorUrl": "https://collector.example.com",
                     "dataLayerName": "dataLayer"},
        "settings": {"mode": "test", "implementationMode": "guided", "emailCapture": "disabled",
                     "searchParameter": "q"},
        "inspection": {"dataLayerAvailable": True,
                       "ecommerceEventMap": {"productView": "view_item", "addToCart": "add_to_cart",
                                             "order": "purchase"}},
        "signals": {
            "pageView": {"enabled": True, "triggerType": "load"},
            "productView": {"enabled": True, "triggerType": "dataLayer"},
            "addToCart": {"enabled": True, "triggerType": "dataLayer"},
            "order": {"enabled": True, "triggerType": "dataLayer"},
            "onSiteSearch": {"enabled": True, "triggerType": "load"},
        },
    }


def _configure(profile):
    with redirect_stderr(io.StringIO()):
        base = gen.load_base(None)
        return gen.configure_init_log_signal(base, profile)


def _changed_lines(a, b):
    return [ln for ln in difflib.unified_diff(a.splitlines(), b.splitlines(), lineterm="", n=0)
            if ln[:1] in "+-" and not ln.startswith(("+++", "---"))]


def _run_node(js):
    out = subprocess.run([_NODE, "-e", js], capture_output=True, text=True, timeout=30)
    if out.returncode != 0:
        raise AssertionError(out.stderr)
    return json.loads(out.stdout.strip().splitlines()[-1])


class TestGtagSchema(unittest.TestCase):
    def _gtag(self):
        p = _acme_profile()
        p["inspection"]["ecommerceSchema"] = "gtag"
        return p

    def test_normaliser_injected_for_gtag(self):
        js = _configure(self._gtag())
        self.assertIn("function normaliseGtagPush(arg)", js)
        self.assertIn("arg = normaliseGtagPush(arg);", js)
        self.assertIn("window.__tempDataLayer.map(normaliseGtagPush).forEach", js)
        self.assertIn('arg[0] === "event" && typeof arg[1] === "string"', js)

    def test_enhance_reads_params_from_index_2(self):
        js = _configure(self._gtag())
        self.assertIn("const ec = _gtagData.ecommerce || _gtagData[2] || {};", js)
        self.assertIn("signal.orderId = actionField?.id || ec?.transaction_id || null;", js)
        self.assertIn("{ id: ec?.transaction_id, revenue: ec?.value, currency: ec?.currency, tax: ec?.tax, shipping: ec?.shipping }", js)
        # triggers still match the event name, which the normaliser takes from index 1
        self.assertIn('"customEvent.data.event": "add_to_cart"', js)

    def test_gtag_search_reads_params(self):
        p = self._gtag()
        p["signals"]["onSiteSearch"]["triggerType"] = "dataLayer"
        p["inspection"]["ecommerceEventMap"]["onSiteSearch"] = "search"
        js = _configure(p)
        self.assertIn("help.webEvent?.customEvent?.data?.ecommerce || help.webEvent?.customEvent?.data?.[2]", js)

    def test_non_gtag_profiles_unchanged(self):
        for schema in (None, "ga4", "ua", "auto"):
            p = _acme_profile()
            if schema:
                p["inspection"]["ecommerceSchema"] = schema
            js = _configure(p)
            self.assertNotIn("normaliseGtagPush", js)
            self.assertNotIn("_gtagData", js)
            self.assertIn("    const ec = help.webEvent?.customEvent?.data?.ecommerce;", js)

    def test_gtag_differs_from_ga4_only_in_gtag_lines(self):
        ga4 = _acme_profile()
        ga4["inspection"]["ecommerceSchema"] = "ga4"
        changed = _changed_lines(_configure(ga4), _configure(self._gtag()))
        self.assertTrue(changed)
        for ln in changed:
            self.assertRegex(ln, r"gtag|Gtag|__tempDataLayer|const ec =|actionField = |^\+\s*$|^\+\s*(//|try|if|&&|return|\}|\} catch)",
                             f"unexpected change: {ln}")

    @unittest.skipUnless(_NODE, "node not installed")
    def test_normaliser_handles_arguments_and_arrays(self):
        src = gen._GTAG_NORMALISER_SRC
        js = src + """
function gtagArgs() { return arguments; }
const a = normaliseGtagPush(gtagArgs('event', 'add_to_cart', {items: [{item_id: 'ACME-1'}], value: 9.5, currency: 'GBP'}));
const b = normaliseGtagPush(['event', 'purchase', {transaction_id: 'T1', value: 20}]);
const c = normaliseGtagPush({event: 'view_item', ecommerce: {items: []}});
const d = normaliseGtagPush(gtagArgs('config', 'G-TEST'));
console.log(JSON.stringify({a, b, c, d: d[0]}));
"""
        r = _run_node(js)
        self.assertEqual(r["a"], {"event": "add_to_cart", "gtag": True,
                                  "ecommerce": {"items": [{"item_id": "ACME-1"}], "value": 9.5, "currency": "GBP"}})
        self.assertEqual(r["b"]["event"], "purchase")
        self.assertEqual(r["b"]["ecommerce"]["transaction_id"], "T1")
        self.assertEqual(r["c"], {"event": "view_item", "ecommerce": {"items": []}})
        self.assertEqual(r["d"], "config")


class TestWindowGlobalSource(unittest.TestCase):
    def test_expression(self):
        expr = gen._source_expr({"source": "windowGlobal", "path": "universal_variable.product.id"})
        self.assertEqual(
            expr, "(function(){try{return window?.universal_variable?.product?.id;}catch(e){return undefined;}})()")
        self.assertEqual(gen._source_expr({"source": "windowGlobal", "path": "window.acme.items.0.sku"}),
                         "(function(){try{return window?.acme?.items?.[0]?.sku;}catch(e){return undefined;}})()")

    def test_unsafe_path_rejected(self):
        with redirect_stderr(io.StringIO()):
            self.assertIsNone(gen._source_expr({"source": "windowGlobal", "path": "a.b);alert(1"}))
            self.assertIsNone(gen._source_expr({"source": "windowGlobal", "path": ""}))

    def test_validator_flags_bad_path(self):
        import validate_profile as vp
        p = _acme_profile()
        p["signals"]["productView"]["fields"] = {"productId": {"source": "windowGlobal", "path": "x[0]"}}
        errors, _ = vp.validate(p)
        self.assertTrue(any("windowGlobal" in e for e in errors))
        p["signals"]["productView"]["fields"] = {"productId": {"sources": [{"source": "windowGlobal", "path": "acme.product.id"}]}}
        errors, _ = vp.validate(p)
        self.assertFalse(any("windowGlobal" in e for e in errors))

    def test_validator_ecommerce_schema(self):
        import validate_profile as vp
        p = _acme_profile()
        p["inspection"]["ecommerceSchema"] = "gtag"
        _, warnings = vp.validate(p)
        self.assertFalse(any("ecommerceSchema" in w for w in warnings))
        p["inspection"]["ecommerceSchema"] = "ga3"
        _, warnings = vp.validate(p)
        self.assertTrue(any("ecommerceSchema" in w for w in warnings))

    @unittest.skipUnless(_NODE, "node not installed")
    def test_missing_global_yields_undefined(self):
        expr = gen._source_expr({"source": "windowGlobal", "path": "universal_variable.product.id"})
        r = _run_node(
            "globalThis.window = {};"
            f"const missing = {expr};"
            "window.universal_variable = {product: {id: 'ACME-42'}};"
            f"const found = {expr};"
            "Object.defineProperty(window, 'universal_variable', {get() { throw new Error('boom'); }});"
            f"const thrown = {expr};"
            "console.log(JSON.stringify({missing: missing === undefined, found, thrown: thrown === undefined}));"
        )
        self.assertEqual(r, {"missing": True, "found": "ACME-42", "thrown": True})


_OLD_SEARCH_COUNT = (
    "    const resultsEl = document.querySelector('[data-result-count],[data-total-results],[data-count]');\n"
    "    signal.numberOfResults = resultsEl\n"
    "        ? parseInt(resultsEl.dataset.resultCount || resultsEl.dataset.totalResults || resultsEl.dataset.count || 0)\n"
    "        : null;\n"
)


class TestSearchResultCount(unittest.TestCase):
    def test_default_unchanged(self):
        js = _configure(_acme_profile())
        self.assertIn(_OLD_SEARCH_COUNT, js)
        self.assertNotIn("_countEl", js)

    def test_selector_used_with_default_fallback(self):
        p = _acme_profile()
        p["signals"]["onSiteSearch"]["resultCountSelector"] = "span.result-count"
        js = _configure(p)
        self.assertNotIn(_OLD_SEARCH_COUNT, js)
        self.assertIn('document.querySelector("span.result-count") || '
                      'document.querySelector("[data-result-count],[data-total-results],[data-count]")', js)

    def test_selector_on_datalayer_path_only_when_count_missing(self):
        p = _acme_profile()
        p["signals"]["onSiteSearch"]["triggerType"] = "dataLayer"
        p["inspection"]["ecommerceEventMap"]["onSiteSearch"] = "search"
        before = _configure(p)
        self.assertNotIn("_countEl", before)
        p["signals"]["onSiteSearch"]["resultCountSelector"] = "span.result-count"
        after = _configure(p)
        self.assertIn("    if (signal.numberOfResults === null) {", after)
        for ln in _changed_lines(before, after):
            self.assertTrue(ln.startswith("+"), f"existing line removed: {ln}")

    @unittest.skipUnless(_NODE, "node not installed")
    def test_count_parsing(self):
        body = "\n".join(gen._result_count_from_dom_lines("span.result-count", target="out[i]"))
        js = (
            "const texts = ['1,234 Products', '0 results', '57', '1.234 Artikel', '12 345 items', 'Showing 1–24 of 1,234', 'no count', null];\n"
            "const out = [];\n"
            "for (let i = 0; i < texts.length; i++) {\n"
            "  const document = { querySelector: (s) => s === 'span.result-count' && texts[i] !== null\n"
            "      ? { dataset: {}, textContent: texts[i] } : null };\n"
            "  (function () {\n" + body + "\n  })();\n"
            "}\n"
            "console.log(JSON.stringify(out));"
        )
        # 'Showing 1–24 of 1,234' gives 1, not the total: the first number wins, which is why the
        # docs say to point resultCountSelector at the element holding only the total.
        self.assertEqual(_run_node(js), [1234, 0, 57, 1234, 12345, 1, None, None])


class TestClickTargetMatch(unittest.TestCase):
    def _profile(self, click_info):
        p = _acme_profile()
        p["signals"]["productConfiguration"] = {
            "enabled": True, "triggerType": "click", "clickInfo": click_info,
            "fields": {"productId": {"source": "jsonLd", "path": "0.sku"}},
        }
        return p

    def test_matches_clicked_element(self):
        js = _configure(self._profile({"targetSelector": "button.size-option"}))
        self.assertIn('_clickedEl.closest("button.size-option")', js)
        self.assertIn("help.getNodeFromXpath(_clicked.id)", js)
        self.assertNotIn("document.querySelector('button.size-option')", js)
        self.assertIn('"event.type": "click"', js)

    def test_no_target_selector_unchanged(self):
        js = _configure(self._profile({}))
        self.assertNotIn("_clickedEl", js)
        self.assertIn("signal.productId = help.jsonLdGet('0.sku');", js)

    @unittest.skipUnless(_NODE, "node not installed")
    def test_only_matching_click_fires(self):
        enhance = gen._enhance_from_click("productConfiguration", {"targetSelector": "button.size-option"},
                                          {"configurationType": {"source": "fallback", "value": "size"}})
        js = (
            "const els = {\n"
            "  'size-m': { closest: (s) => s === 'button.size-option' ? {id: 'size-m'} : null },\n"
            "  'logo':   { closest: () => null },\n"
            "};\n"
            "const document = { getElementById: (id) => els[id] || null, querySelector: () => null };\n"
            "function enhance(signal, help) {\n" + enhance + "\n}\n"
            "const mk = (target) => ({ webEvent: { target }, getNodeFromXpath: (x) => els[JSON.parse(x)[0][0]] || null,\n"
            "  retrieve: () => ({}) });\n"
            "const r = [\n"
            "  enhance({}, mk({ id: 'size-m', idType: -1 })),\n"
            "  enhance({}, mk({ id: 'logo', idType: -1 })),\n"
            "  enhance({}, mk({ id: '[[\"size-m\"]]', idType: -2 })),\n"
            "  enhance({}, mk({ id: 'missing', idType: -1 })),\n"
            "  enhance({}, mk({})),\n"
            "];\n"
            "console.log(JSON.stringify(r.map((x) => x ? x.configurationType : false)));"
        )
        self.assertEqual(_run_node(js), ["size", False, "size", False, False])

    @unittest.skipUnless(_NODE, "node not installed")
    def test_generated_sample_parses(self):
        p = self._profile({"targetSelector": "button.size-option"})
        p["inspection"]["ecommerceSchema"] = "gtag"
        p["signals"]["onSiteSearch"]["resultCountSelector"] = "span.result-count"
        p["signals"]["productView"]["fields"] = {
            "productId": {"sources": [{"source": "windowGlobal", "path": "universal_variable.product.id"}]}}
        js = _configure(p)
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "acme.js"
            f.write_text(gen.build_full_sdk(js, p), encoding="utf-8")
            out = subprocess.run([_NODE, "--check", str(f)], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)


# ---------------------------------------------------------------------------
# loggedIn audience block: the generated SDK Config must parse (2026-12-11: the
# audience block was appended after richMediaInteraction with no comma)
# ---------------------------------------------------------------------------
def _logged_in_profile():
    p = _acme_profile()
    p["settings"]["emailCapture"] = "enabled"
    # Stored profile key is "identification"; it configures the loggedIn signal.
    p["signals"]["identification"] = {"enabled": True, "triggerType": "change",
                                      "selector": "input#username", "pageUrl": "/my-account/"}
    return p


class TestAudienceInjection(unittest.TestCase):
    def _bundle(self):
        p = _logged_in_profile()
        js = gen._inject_audience_signal(_configure(p), p)
        return gen._update_privacy_targets(gen.build_full_sdk(js, p), p)

    def test_audience_block_injected_once(self):
        self.assertEqual(self._bundle().count('signalType: "audience"'), 1)

    def test_comma_rules(self):
        p = _logged_in_profile()
        tail = "\n        }\n    };"
        for head, expected in (("signals: { a: { x: 1 }\n            }", "},\n"),
                               ("signals: { a: { x: 1 }\n            },", "},\n"),
                               ("signals: {", "{\n")):
            with self.subTest(head=head):
                out = gen._inject_audience_signal("var cfg = { " + head + tail, p)
                self.assertIn(expected + "            // ----", out)
                self.assertNotIn(",,", out.replace(" ", "").replace("\n", ""))

    @unittest.skipUnless(_NODE, "node not installed")
    def test_bundle_with_audience_parses(self):
        self.assertIsNone(gen.check_js_syntax(self._bundle()))

    @unittest.skipUnless(_NODE, "node not installed")
    def test_syntax_check_reports_error(self):
        self.assertIsNotNone(gen.check_js_syntax("var cfg = { a: {} b: {} };"))


# ---------------------------------------------------------------------------
# Tampermonkey @require URL is percent-encoded (spaces in "Acoustic SDK Configs")
# ---------------------------------------------------------------------------
class TestTampermonkeyRequireUrl(unittest.TestCase):
    def test_spaces_encoded(self):
        self.assertEqual(gen.file_url("/Users/x/Acoustic SDK Configs/acme/a.js"),
                         "file:///Users/x/Acoustic%20SDK%20Configs/acme/a.js")

    def test_windows_path(self):
        self.assertEqual(gen.file_url("C:\\Users\\x\\Acoustic SDK Configs\\a.js"),
                         "file:///C:/Users/x/Acoustic%20SDK%20Configs/a.js")

    def test_userscript_header(self):
        tm = gen.build_tampermonkey(_acme_profile(), "a.js", "/Users/x/Acoustic SDK Configs/acme/a.js")
        self.assertIn("// @require      file:///Users/x/Acoustic%20SDK%20Configs/acme/a.js", tm)
        self.assertIn("file:///Users/x/Acoustic%20SDK%20Configs/acme/*", tm)
        self.assertNotIn("Acoustic SDK Configs", tm)


if __name__ == "__main__":
    unittest.main()
