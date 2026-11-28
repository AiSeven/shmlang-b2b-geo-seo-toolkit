#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
check_site_geo_seo.py — a zero-dependency GEO + SEO readiness checker for B2B website teams.

What it does
------------
Give it any URL. It fetches the page and its discovery files, then prints a
scored report answering one question: *is this site ready to be found by
search engines and cited by AI answer engines?*

Checks
  1. HTTP/HTTPS reachability and final status code
  2. <title>            (present, 15-65 chars)
  3. meta description   (present, 50-160 chars)
  4. canonical          (present, absolute)
  5. hreflang           (multi-language signals, incl. x-default)
  6. robots.txt         (present, AI crawlers not blocked)
  7. sitemap.xml        (declared in robots.txt or present at /sitemap.xml)
  8. llms.txt           (present at site root, has an H1)
  9. JSON-LD schema     (valid JSON blocks, Organization / Product / FAQPage / BreadcrumbList)

Only the Python 3 standard library is used. No pip install, no API key, no network
service of its own. Tested on Python 3.8+.

Usage
-----
    python3 check_site_geo_seo.py https://example.com
    python3 check_site_geo_seo.py https://example.com --json
    python3 check_site_geo_seo.py https://example.com/en/ --timeout 15 --insecure
    python3 check_site_geo_seo.py --help

Exit codes
    0  score >= 75  (good)
    1  score 40-74  (needs work)
    2  score < 40   (critical) or the site could not be fetched

License: MIT — Copyright (c) 2026 SHMLANG
"""

from __future__ import annotations

import argparse
import json
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

VERSION = "1.0.0"
USER_AGENT = (
    "Mozilla/5.0 (compatible; SHMLANG-GEO-Checker/%s; +https://www.shmlang.com/en/)" % VERSION
)

MAX_BODY = 3 * 1024 * 1024  # 3 MB cap per document
DEFAULT_TIMEOUT = 12

# AI answer-engine crawlers that matter for GEO visibility.
AI_CRAWLERS = [
    "GPTBot",
    "OAI-SearchBot",
    "ChatGPT-User",
    "ClaudeBot",
    "anthropic-ai",
    "PerplexityBot",
    "Google-Extended",
    "CCBot",
    "Bytespider",
    "Applebot-Extended",
    "meta-externalagent",
]

SCHEMA_TYPES_OF_INTEREST = [
    "Organization",
    "Product",
    "FAQPage",
    "BreadcrumbList",
    "WebSite",
    "SoftwareApplication",
    "Article",
    "LocalBusiness",
]

C_GREEN = "\033[92m"
C_YELLOW = "\033[93m"
C_RED = "\033[91m"
C_DIM = "\033[2m"
C_BOLD = "\033[1m"
C_CYAN = "\033[96m"
C_RESET = "\033[0m"


# --------------------------------------------------------------------------- #
# HTTP helpers
# --------------------------------------------------------------------------- #

def make_opener(insecure: bool):
    handlers = []
    if insecure:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        handlers.append(urllib.request.HTTPSHandler(context=ctx))
    return urllib.request.build_opener(*handlers)


class Fetcher:
    def __init__(self, timeout: int = DEFAULT_TIMEOUT, insecure: bool = False, delay: float = 0.0):
        self.timeout = timeout
        self.opener = make_opener(insecure)
        self.delay = delay
        self.cache = {}

    def fetch(self, url: str):
        """Return (status, final_url, headers_dict, body_text_or_None, error_str_or_None)."""
        if url in self.cache:
            return self.cache[url]
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,text/plain;q=0.8,*/*;q=0.5",
                "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8",
            },
        )
        status, final_url, headers, body, err = 0, url, {}, None, None
        try:
            with self.opener.open(req, timeout=self.timeout) as resp:
                status = resp.getcode()
                final_url = resp.geturl()
                headers = {k.lower(): v for k, v in resp.headers.items()}
                raw = resp.read(MAX_BODY)
                charset = resp.headers.get_content_charset() or "utf-8"
                try:
                    body = raw.decode(charset, errors="replace")
                except LookupError:
                    body = raw.decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            status = exc.code
            final_url = exc.geturl() or url
            headers = {k.lower(): v for k, v in (exc.headers or {}).items()}
            try:
                raw = exc.read(MAX_BODY)
                charset = (exc.headers.get_content_charset() if exc.headers else None) or "utf-8"
                body = raw.decode(charset, errors="replace")
            except Exception:  # noqa: BLE001 — body of an error page is optional
                body = None
            err = "HTTP %s" % exc.code
        except urllib.error.URLError as exc:
            err = "connection failed: %s" % (exc.reason,)
        except (TimeoutError, OSError, ssl.SSLError) as exc:
            err = "request failed: %s" % (exc,)
        except Exception as exc:  # noqa: BLE001 — a checker must never crash on one URL
            err = "unexpected error: %s" % (exc,)

        if self.delay:
            time.sleep(self.delay)
        result = (status, final_url, headers, body, err)
        self.cache[url] = result
        return result


# --------------------------------------------------------------------------- #
# Parsing helpers
# --------------------------------------------------------------------------- #

def strip_tags(text: str) -> str:
    text = re.sub(r"<script\b.*?</script>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<style\b.*?</style>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"&nbsp;", " ", text)
    text = re.sub(r"&amp;", "&", text)
    text = re.sub(r"&quot;", '"', text)
    text = re.sub(r"&#39;", "'", text)
    return re.sub(r"\s+", " ", text).strip()


def find_meta(html: str, attr: str, value: str):
    pattern = re.compile(
        r'<meta\b[^>]*?\b%s\s*=\s*["\']%s["\'][^>]*>' % (attr, re.escape(value)),
        re.I,
    )
    m = pattern.search(html)
    if not m:
        return None
    content = re.search(r'content\s*=\s*["\'](.*?)["\']', m.group(0), re.I | re.S)
    return content.group(1).strip() if content else None


def find_link(html: str, rel: str):
    """Return list of dicts of attributes for every <link rel="..."> matching rel."""
    out = []
    for tag in re.findall(r"<link\b[^>]*>", html, re.I):
        rels = re.search(r'\brel\s*=\s*["\'](.*?)["\']', tag, re.I)
        if not rels:
            continue
        rel_tokens = [t.strip().lower() for t in re.split(r"[\s,]+", rels.group(1)) if t.strip()]
        if rel.lower() not in rel_tokens:
            continue
        attrs = {}
        for k, v in re.findall(r'(\w[\w:-]*)\s*=\s*["\'](.*?)["\']', tag, re.I | re.S):
            attrs[k.lower()] = v.strip()
        out.append(attrs)
    return out


def extract_jsonld(html: str):
    """Return (list_of_objects, block_count, invalid_block_count)."""
    objs, blocks, invalid = [], 0, 0
    for raw in re.findall(
        r'<script\b[^>]*type\s*=\s*["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html,
        re.I | re.S,
    ):
        blocks += 1
        text = raw.strip()
        if not text:
            continue
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            # try to repair the most common breakage: trailing commas
            try:
                data = json.loads(re.sub(r",(\s*[}\]])", r"\1", text))
            except json.JSONDecodeError:
                invalid += 1
                continue
        objs.extend(flatten_jsonld(data))
    return objs, blocks, invalid


def flatten_jsonld(data) -> list:
    """Flatten @graph / arrays / nested items into a flat list of typed nodes."""
    flat = []

    def walk(node, depth=0):
        if depth > 6 or node is None:
            return
        if isinstance(node, list):
            for item in node:
                walk(item, depth + 1)
            return
        if isinstance(node, dict):
            if "@graph" in node and isinstance(node["@graph"], list):
                for item in node["@graph"]:
                    walk(item, depth + 1)
            if "@type" not in node:
                # a bare container: walk common nested keys
                for key in ("mainEntity", "itemListElement", "hasPart", "offers"):
                    if key in node:
                        walk(node[key], depth + 1)
                return
            types = node["@type"]
            if isinstance(types, str):
                types = [types]
            for t in types:
                if isinstance(t, str):
                    flat.append(t.split("/")[-1])
            # nested entities worth counting
            for key in ("mainEntity", "itemListElement", "hasPart"):
                if key in node:
                    walk(node[key], depth + 1)

    walk(data)
    return flat


def normalise_url(url: str) -> str:
    url = url.strip()
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    return url


def site_root(netloc: str, scheme: str) -> str:
    return "%s://%s" % (scheme, netloc)


def parse_robots(text: str):
    """Return dict with 'sitemaps' list, 'rule_groups' {ua: [(allow, path)]}, 'raw'."""
    sitemaps, groups, current = [], {}, []
    agents, rules = [], []
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, _, value = line.partition(":")
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent":
            if rules:
                for a in agents:
                    groups.setdefault(a.lower(), []).extend(rules)
                agents, rules = [], []
            agents.append(value)
        elif key in ("allow", "disallow"):
            rules.append((key == "allow", value))
        elif key == "sitemap":
            sitemaps.append(value)
    if rules:
        for a in agents:
            groups.setdefault(a.lower(), []).extend(rules)
    return {"sitemaps": sitemaps, "groups": groups, "raw": text}


def robots_blocks_crawler(robots: dict, agent: str, path: str = "/") -> bool:
    """True if the robots.txt group for `agent` disallows crawling `path` (site root by default).

    Implements the standard longest-match rule with Allow winning ties, evaluated
    against the specific path — not simply "the longest rule in the file", which
    would let a narrower `Disallow: /api/` mask a site-wide `Allow: /`.
    """
    ua = agent.lower()
    rules = robots["groups"].get(ua)
    if rules is None:
        rules = robots["groups"].get("*", [])
    best_len, verdict = -1, False
    for allow, rule_path in rules:
        if rule_path == "":
            continue
        pattern = re.escape(rule_path.rstrip("*"))
        if rule_path.endswith("*"):
            matched = path.startswith(rule_path[:-1])
        elif rule_path.endswith("$"):
            pattern = re.escape(rule_path[:-1]) + "$"
            matched = re.match(pattern, path) is not None
        else:
            matched = path.startswith(rule_path)
        if not matched:
            continue
        length = len(rule_path)
        if length > best_len or (length == best_len and allow):
            best_len, verdict = length, (not allow)
    return verdict if best_len >= 0 else False


# --------------------------------------------------------------------------- #
# Checks
# --------------------------------------------------------------------------- #

class Report:
    def __init__(self, url: str):
        self.url = url
        self.items = []  # list of dicts: name, status, weight, detail, hint

    def add(self, name, status, weight, detail, hint=""):
        self.items.append(
            {"name": name, "status": status, "weight": weight, "detail": detail, "hint": hint}
        )

    @property
    def score(self):
        total = sum(i["weight"] for i in self.items)
        if total == 0:
            return 0
        got = sum(i["weight"] for i in self.items if i["status"] == "pass")
        part = sum(i["weight"] * 0.5 for i in self.items if i["status"] == "warn")
        return int(round((got + part) * 100.0 / total))

    def counts(self):
        out = {"pass": 0, "warn": 0, "fail": 0}
        for i in self.items:
            out[i["status"]] += 1
        return out


def run_checks(target: str, fetcher: Fetcher, verbose: bool = False) -> Report:
    url = normalise_url(target)
    rep = Report(url)

    # ---- 1. fetch page ---------------------------------------------------- #
    status, final_url, headers, body, err = fetcher.fetch(url)
    parsed = urllib.parse.urlparse(final_url)
    root = site_root(parsed.netloc, parsed.scheme) if parsed.netloc else site_root(
        urllib.parse.urlparse(url).netloc, urllib.parse.urlparse(url).scheme
    )

    if err and body is None:
        rep.add("HTTPS reachability", "fail", 15, err, "Make sure the site is reachable over HTTPS from the public internet.")
        _skip_rest(rep)
        return rep

    scheme_ok = final_url.lower().startswith("https://")
    redirect_note = ""
    if urllib.parse.urlparse(url).netloc.lower() != parsed.netloc.lower() or url.rstrip("/") != final_url.rstrip("/"):
        redirect_note = " (redirected to %s)" % final_url
    if scheme_ok and 200 <= status < 400:
        rep.add("HTTPS reachability", "pass", 15, "HTTP %s over HTTPS%s" % (status, redirect_note),
                "")
    elif not scheme_ok:
        rep.add("HTTPS reachability", "fail", 15, "served over plain HTTP%s" % redirect_note,
                "Serve every page over HTTPS and redirect http:// to https:// with 301.")
    else:
        rep.add("HTTPS reachability", "warn", 15, "HTTP %s%s" % (status, redirect_note),
                "A 2xx response is required before crawlers can read the page.")

    html = body or ""
    if not html.strip():
        rep.add("HTML body", "fail", 4, "empty response body", "Return indexable HTML, not an empty shell.")
        _skip_rest(rep, skip_fetchable=True)
        _check_discovery(rep, fetcher, root, html, verbose)
        return rep
    rep.add("HTML body", "pass", 4, "%d bytes of HTML" % len(html), "")

    # ---- 2. title --------------------------------------------------------- #
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    title = strip_tags(m.group(1)) if m else ""
    if not title:
        rep.add("<title>", "fail", 10, "missing", "Every page needs a unique, descriptive <title> (15-65 characters).")
    elif 15 <= len(title) <= 65:
        rep.add("<title>", "pass", 10, "%d chars — %s" % (len(title), _shorten(title)), "")
    else:
        rep.add("<title>", "warn", 10, "%d chars — %s" % (len(title), _shorten(title)),
                "Aim for 15-65 characters; front-load the primary keyword and brand.")

    # ---- 3. meta description --------------------------------------------- #
    desc = (
        find_meta(html, "name", "description")
        or find_meta(html, "property", "og:description")
    )
    if not desc:
        rep.add("meta description", "fail", 8, "missing", 'Add <meta name="description" content="..."> (50-160 chars).')
    elif 50 <= len(desc) <= 160:
        rep.add("meta description", "pass", 8, "%d chars" % len(desc), "")
    else:
        rep.add("meta description", "warn", 8, "%d chars" % len(desc), "Keep it between 50 and 160 characters.")

    # ---- 4. canonical ----------------------------------------------------- #
    canonicals = find_link(html, "canonical")
    if not canonicals:
        rep.add("canonical", "fail", 8, "missing", 'Add <link rel="canonical" href="..."> with the absolute preferred URL.')
    else:
        href = canonicals[0].get("href", "")
        absolute = bool(re.match(r"^https?://", href, re.I))
        if absolute:
            rep.add("canonical", "pass", 8, href, "")
        else:
            rep.add("canonical", "warn", 8, "relative: %s" % href, "Use an absolute URL in the canonical tag.")

    # ---- 5. hreflang ------------------------------------------------------ #
    hreflangs = find_link(html, "alternate")
    hl = [a for a in hreflangs if a.get("hreflang")]
    if not hl:
        rep.add("hreflang", "warn", 7, "none declared",
                "Multi-language B2B sites should declare hreflang pairs plus x-default.")
    else:
        langs = sorted({a["hreflang"].lower() for a in hl})
        has_xdefault = any(l in ("x-default",) for l in langs)
        detail = "%d alternates: %s" % (len(langs), ", ".join(langs[:8]))
        if has_xdefault:
            rep.add("hreflang", "pass", 7, detail + " (incl. x-default)", "")
        else:
            rep.add("hreflang", "warn", 7, detail, "Add an x-default hreflang for the fallback page.")

    # ---- 9. JSON-LD (page-level) ----------------------------------------- #
    check_jsonld(rep, html)

    # ---- discovery files -------------------------------------------------- #
    _check_discovery(rep, fetcher, root, html, verbose)
    return rep


def _shorten(text, n=70):
    return text if len(text) <= n else text[: n - 1] + "…"


def _skip_rest(rep, skip_fetchable=False):
    for name, weight in [
        ("<title>", 10),
        ("meta description", 8),
        ("canonical", 8),
        ("hreflang", 7),
        ("JSON-LD schema", 14),
    ]:
        rep.add(name, "fail", weight, "not evaluated — page not readable", "")


def check_jsonld(rep: Report, html: str):
    types, blocks, invalid = extract_jsonld(html)
    if blocks == 0:
        rep.add("JSON-LD schema", "fail", 14, "no application/ld+json blocks",
                "Add JSON-LD for Organization, Product and FAQPage (see templates/schema-b2b-product-faq.json).")
        return
    wanted = [t for t in SCHEMA_TYPES_OF_INTEREST if t in types]
    missing_core = [t for t in ("Organization", "Product", "FAQPage") if t not in types]
    detail = "%d block(s), types: %s" % (blocks, ", ".join(sorted(set(types))) or "none")
    if invalid:
        detail += " — %d invalid block(s)" % invalid
    if invalid and not wanted:
        rep.add("JSON-LD schema", "fail", 14, detail, "Fix the JSON syntax in your ld+json blocks.")
    elif missing_core:
        rep.add("JSON-LD schema", "warn", 14, detail,
                "Missing core B2B types: %s." % ", ".join(missing_core))
    else:
        rep.add("JSON-LD schema", "pass", 14, detail, "")


def _check_discovery(rep: Report, fetcher: Fetcher, root: str, html: str, verbose: bool):
    # ---- 6. robots.txt ---------------------------------------------------- #
    r_status, r_final, _r_headers, r_body, r_err = fetcher.fetch(root + "/robots.txt")
    robots = None
    if r_err and r_body is None:
        rep.add("robots.txt", "fail", 9, "not reachable (%s)" % r_err,
                "Serve /robots.txt with a 200 status and a Sitemap: line.")
    else:
        robots = parse_robots(r_body or "")
        if r_status != 200 or not (r_body or "").strip():
            rep.add("robots.txt", "fail", 9, "HTTP %s, empty or missing" % r_status,
                    "Serve /robots.txt with a 200 status and a Sitemap: line.")
        else:
            blocked = [a for a in AI_CRAWLERS if robots_blocks_crawler(robots, a)]
            declared = [a for a in AI_CRAWLERS if a.lower() in robots["groups"]]
            if blocked:
                rep.add("robots.txt", "warn", 9,
                        "AI crawlers blocked: %s" % ", ".join(blocked),
                        "Blocking AI crawlers removes the site from AI answers. Allow them deliberately.")
            elif declared:
                rep.add("robots.txt", "pass", 9,
                        "present, %d AI crawlers addressed explicitly" % len(declared), "")
            else:
                rep.add("robots.txt", "warn", 9, "present, no AI crawler rules",
                        "Opt in explicitly per AI crawler so the policy is intentional (see templates/robots-ai-ready.txt).")

    # ---- 7. sitemap.xml --------------------------------------------------- #
    sitemap_urls = []
    if robots:
        sitemap_urls = list(robots["sitemaps"])
    if not sitemap_urls:
        sitemap_urls = [root + "/sitemap.xml"]
    found_sitemap = None
    sm_detail = ""
    for su in sitemap_urls[:3]:
        s_status, _f, _h, s_body, s_err = fetcher.fetch(su)
        if s_err is None and s_status in (200, 304) and s_body and "<urlset" in s_body.lower() + "<sitemapindex":
            found_sitemap = su
            locs = len(re.findall(r"<loc>", s_body, re.I))
            sm_detail = "%s (%d <loc> entries)" % (su, locs)
            break
        elif s_err is None and s_status in (200, 304) and s_body and "<sitemapindex" in s_body.lower():
            found_sitemap = su
            locs = len(re.findall(r"<loc>", s_body, re.I))
            sm_detail = "%s (index with %d child sitemaps)" % (su, locs)
            break
    if found_sitemap:
        declared = bool(robots and robots["sitemaps"])
        rep.add("sitemap.xml", "pass", 8, sm_detail + ("" if declared else " — not declared in robots.txt"), "" if declared else
                "Add a Sitemap: line to robots.txt.")
    else:
        rep.add("sitemap.xml", "fail", 8, "not found at %s" % ", ".join(sitemap_urls[:2]),
                "Publish /sitemap.xml and reference it from robots.txt.")

    # ---- 8. llms.txt ------------------------------------------------------ #
    l_status, _lf, _lh, l_body, l_err = fetcher.fetch(root + "/llms.txt")
    if l_err and l_body is None:
        rep.add("llms.txt", "fail", 9, "not present", "Add /llms.txt (see templates/llms.txt).")
    elif l_status == 200 and l_body and l_body.strip():
        first = next((ln.strip() for ln in l_body.splitlines() if ln.strip()), "")
        if first.startswith("#"):
            n = len([ln for ln in l_body.splitlines() if ln.strip()])
            rep.add("llms.txt", "pass", 9, "present, %d lines, H1: %s" % (n, _shorten(first.lstrip("# ").strip(), 50)), "")
        else:
            rep.add("llms.txt", "warn", 9, "present but starts without an H1 heading",
                    "Start llms.txt with '# <Site or company name>' followed by a one-line summary.")
    else:
        rep.add("llms.txt", "fail", 9, "HTTP %s or empty" % l_status, "Add /llms.txt (see templates/llms.txt).")


# --------------------------------------------------------------------------- #
# Rendering
# --------------------------------------------------------------------------- #

def colour(text: str, code: str, enabled: bool):
    return "%s%s%s" % (code, text, C_RESET) if enabled else text


def status_label(status: str, use_colour: bool):
    if status == "pass":
        return colour("PASS", C_GREEN, use_colour)
    if status == "warn":
        return colour("WARN", C_YELLOW, use_colour)
    return colour("FAIL", C_RED, use_colour)


def render(rep: Report, use_colour: bool = True, show_hints: bool = True):
    lines = []
    lines.append("")
    lines.append(colour("SHMLANG GEO/SEO readiness check", C_BOLD, use_colour) + "  v" + VERSION)
    lines.append(colour("target: " + rep.url, C_DIM, use_colour))
    lines.append("")
    width = max(len(i["name"]) for i in rep.items) if rep.items else 20
    for i in rep.items:
        lines.append(
            "  [%s] %-*s  %s" % (status_label(i["status"], use_colour), width, i["name"], i["detail"])
        )
        if show_hints and i["status"] != "pass" and i["hint"]:
            lines.append(colour("         → " + i["hint"], C_DIM, use_colour))
    lines.append("")
    score = rep.score
    c = rep.counts()
    if score >= 75:
        grade, code_ = "GOOD", C_GREEN
    elif score >= 40:
        grade, code_ = "NEEDS WORK", C_YELLOW
    else:
        grade, code_ = "CRITICAL", C_RED
    bar_len = 40
    filled = int(round(bar_len * score / 100.0))
    bar = "█" * filled + "░" * (bar_len - filled)
    lines.append(
        "  %s  %s %d/100  %s" % (
            colour(bar, code_, use_colour),
            colour(grade, code_, use_colour),
            score,
            colour("(%d pass, %d warn, %d fail)" % (c["pass"], c["warn"], c["fail"]), C_DIM, use_colour),
        )
    )
    lines.append("")
    if score < 100:
        worst = sorted([i for i in rep.items if i["status"] == "fail"], key=lambda x: -x["weight"])
        if worst:
            lines.append(colour("  Fix first:", C_BOLD, use_colour))
            for i in worst[:3]:
                lines.append("    • %s — %s" % (i["name"], i["hint"] or i["detail"]))
            lines.append("")
    lines.append(colour(
        "  Templates for llms.txt, robots.txt and JSON-LD: "
        "https://github.com/AiSeven/shmlang-b2b-geo-seo-toolkit/tree/main/templates",
        C_DIM, use_colour))
    lines.append(colour(
        "  Want a human review of the full site? "
        "https://www.shmlang.com/en/solutions/growth-audit/?utm_source=github&utm_medium=script&utm_campaign=gh_toolkit",
        C_DIM, use_colour))
    lines.append("")
    return "\n".join(lines)


def as_json(rep: Report) -> str:
    return json.dumps(
        {
            "tool": "shmlang-b2b-geo-seo-toolkit/check_site_geo_seo",
            "version": VERSION,
            "url": rep.url,
            "score": rep.score,
            "grade": "good" if rep.score >= 75 else ("needs_work" if rep.score >= 40 else "critical"),
            "counts": rep.counts(),
            "checks": rep.items,
        },
        ensure_ascii=False,
        indent=2,
    )


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def build_parser():
    p = argparse.ArgumentParser(
        prog="check_site_geo_seo.py",
        description="Zero-dependency GEO + SEO readiness check for any public URL "
                    "(title, meta, canonical, hreflang, robots.txt, sitemap.xml, llms.txt, JSON-LD).",
        epilog="Examples:\n"
               "  python3 check_site_geo_seo.py https://example.com\n"
               "  python3 check_site_geo_seo.py example.com --json\n"
               "  python3 check_site_geo_seo.py https://example.com/en/ --timeout 15 --insecure",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("url", nargs="?", help="site or page URL, e.g. https://example.com/en/")
    p.add_argument("--json", action="store_true", help="print a machine-readable JSON report")
    p.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, help="per-request timeout in seconds (default: %d)" % DEFAULT_TIMEOUT)
    p.add_argument("--insecure", action="store_true", help="skip TLS certificate verification (testing only)")
    p.add_argument("--no-colour", "--no-color", dest="no_colour", action="store_true", help="disable ANSI colours")
    p.add_argument("--no-hints", action="store_true", help="hide the fix hint under each failed check")
    p.add_argument("--version", action="version", version="%(prog)s " + VERSION)
    return p


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.url:
        parser.print_help()
        print("\nError: a URL is required, e.g. python3 check_site_geo_seo.py https://example.com")
        return 2

    use_colour = (not args.no_colour) and sys.stdout.isatty() and not args.json
    fetcher = Fetcher(timeout=args.timeout, insecure=args.insecure)
    rep = run_checks(args.url, fetcher)

    if args.json:
        print(as_json(rep))
    else:
        print(render(rep, use_colour=use_colour, show_hints=not args.no_hints))

    if rep.score >= 75:
        return 0
    if rep.score >= 40:
        return 1
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\ninterrupted", file=sys.stderr)
        sys.exit(130)
