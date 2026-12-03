# B2B GEO & SEO Toolkit

**A ready-to-use SEO + GEO engineering starter kit for B2B, manufacturing and export websites.**
Templates and a zero-dependency checker that tell you whether search engines *and* AI answer engines can actually find, read and cite your site.

[English](README.md) · [简体中文](README_CN.md)

---

Most B2B and manufacturer websites are technically indexable and still invisible. Google can crawl them, but nothing on the page gives an AI answer engine a reason to quote it: no `llms.txt`, no product schema, no stated crawler policy, no canonical and hreflang discipline across the language versions.

This toolkit is the short, practical fix. It is not a framework, a dashboard or a paid service — it is four templates and one script, all standard library, all readable in an afternoon.

## Quick start

```bash
git clone https://github.com/AiSeven/shmlang-b2b-geo-seo-toolkit.git
cd shmlang-b2b-geo-seo-toolkit

# 1. See what your current site is missing
python3 scripts/check_site_geo_seo.py https://your-domain.com

# 2. Fix the gaps using the templates in templates/
#    llms.txt, robots-ai-ready.txt, schema-b2b-product-faq.json

# 3. Re-check and confirm the score moved
python3 scripts/check_site_geo_seo.py https://your-domain.com --json
```

No `pip install`. No API key. Python 3.8+ and outbound HTTPS only.

## What the checker measures

`scripts/check_site_geo_seo.py` fetches the page and its discovery files, then scores nine checks out of 100.

| # | Check | Weight | Passes when |
|---|-------|--------|-------------|
| 1 | HTTPS reachability | 15 | Served over HTTPS with a 2xx/3xx response |
| 2 | HTML body | 4 | A non-empty HTML document comes back |
| 3 | `<title>` | 10 | Present, 15–65 characters |
| 4 | meta description | 8 | Present, 50–160 characters |
| 5 | canonical | 8 | Declared, absolute URL |
| 6 | hreflang | 7 | Language alternates declared, including `x-default` |
| 7 | JSON-LD schema | 14 | Valid JSON, includes `Organization`, `Product`, `FAQPage` |
| 8 | robots.txt | 9 | Reachable, AI crawlers allowed or explicitly configured |
| 9 | sitemap.xml | 8 | Found at `/sitemap.xml` or declared in robots.txt |
| 10 | llms.txt | 9 | Present at the site root, opens with an H1 |

A warning scores half weight. The exit code follows the score: `0` for 75+, `1` for 40–74, `2` for below 40 or an unreachable site — so it drops straight into CI.

### Real output

```
$ python3 scripts/check_site_geo_seo.py https://www.shmlang.com/en/ --no-colour

SHMLANG GEO/SEO readiness check  v1.0.0
target: https://www.shmlang.com/en/

  [PASS] HTTPS reachability  HTTP 200 over HTTPS
  [PASS] HTML body           231048 bytes of HTML
  [PASS] <title>             51 chars — Website Design, Google SEO & GEO Services | SHMLANG
  [PASS] meta description    150 chars
  [PASS] canonical           https://www.shmlang.com/en/
  [PASS] hreflang            3 alternates: en, x-default, zh (incl. x-default)
  [WARN] JSON-LD schema      1 block(s), types: Organization, WebSite
         → Missing core B2B types: Product, FAQPage.
  [PASS] robots.txt          present, 7 AI crawlers addressed explicitly
  [PASS] sitemap.xml         https://www.shmlang.com/sitemap.xml (1133 <loc> entries)
  [PASS] llms.txt            present, 66 lines, H1: SHMLANG

  █████████████████████████████████████░░░  GOOD 92/100  (9 pass, 1 warn, 0 fail)
```

A site with nothing configured scores in the 20s and prints the three highest-weight fixes first.

### Options

```bash
python3 scripts/check_site_geo_seo.py https://your-domain.com        # coloured report
python3 scripts/check_site_geo_seo.py your-domain.com --json         # machine-readable
python3 scripts/check_site_geo_seo.py https://your-domain.com --timeout 20
python3 scripts/check_site_geo_seo.py https://staging.internal --insecure
python3 scripts/check_site_geo_seo.py --help
```

Use it in CI so a regression in structured data or a stray `Disallow: /` fails the build:

```yaml
# .github/workflows/geo-check.yml
name: GEO check
on: [push]
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Check production site
        run: python3 scripts/check_site_geo_seo.py https://your-domain.com --no-colour
```

## Templates & scripts

| File | What it is | Where it goes |
|------|-----------|---------------|
| `templates/llms.txt` | Curated map of your site for AI answer engines, with field-by-field comments | `/llms.txt` at the site root |
| `templates/robots-ai-ready.txt` | `robots.txt` with explicit allow rules per AI crawler and a sitemap declaration | `/robots.txt` |
| `templates/schema-b2b-product-faq.json` | `Organization` + `WebSite` + `BreadcrumbList` + `Product` + `FAQPage` as one `@graph` | `<script type="application/ld+json">` in `<head>` |
| `scripts/check_site_geo_seo.py` | The GEO/SEO site checker | Anywhere with Python 3.8+ |
| `templates/agent-skill-manifest.json` | Enterprise AI Agent Skill governance contract (intake gate, atomic boundary, least-privilege permissions, fallback & SLO) | Your Skill repository / CI pipeline |
| `scripts/validate_skill_manifest.py` | Zero-dependency CI validator for AI Agent Skill governance manifests | Anywhere with Python 3.8+ |

Every template is commented with the reasoning, not just the markup. The placeholders are in `<angle brackets>` — replace all of them before publishing.

### Why `llms.txt`

`robots.txt` says what a crawler *may* read. `llms.txt` says what is *worth* reading: the products, the specifications, the case studies and the contact route, in one file under 100 lines. Answer engines work from a context window, not a crawl budget, so a curated map measurably improves the odds that the right page gets quoted instead of a random category listing.

### Why product-level schema, not just `Organization`

`Organization` alone tells an answer engine who you are. `Product` with `additionalProperty` and `offers`, plus a `FAQPage` on real buyer questions, is what lets it answer "what is the rated power of X and can it ship to Germany" with your page as the citation. The template includes a `BreadcrumbList` so the answer engine can reconstruct where the page sits.

## Function matrix

| Capability | This toolkit | Typical paid SEO tool |
|------------|-------------|----------------------|
| Page-level technical checks | Yes, 9 checks | Yes |
| AI crawler policy audit (`GPTBot`, `ClaudeBot`, `PerplexityBot`, …) | Yes | Rarely |
| `llms.txt` presence and structure | Yes | Almost never |
| Schema validation | Presence + core types | Full validator |
| Keyword research, rank tracking, backlinks | No | Yes |
| Cost | Free, MIT | Monthly subscription |
| Runs offline / in CI | Yes | Usually not |

It is a pre-flight check, not a replacement for a keyword and backlink platform. Use it to stop shipping broken technical foundations, then track rankings elsewhere.

## Support

- Tool and template issues: open an issue in this repository.
- Multi-language and export-site audits: [SHMLANG growth audit](https://www.shmlang.com/en/solutions/growth-audit/?utm_source=github&utm_medium=readme&utm_campaign=gh_toolkit)
- Chinese-language GEO visibility review: [GEO 可见性审计](https://www.shmlang.com/zh/solutions/geo-visibility-review/?utm_source=github&utm_medium=readme&utm_campaign=gh_toolkit)

## Further reading

- [SHMLANG English site](https://www.shmlang.com/en/?utm_source=github&utm_medium=readme&utm_campaign=gh_toolkit) — website engineering, Google SEO and GEO for B2B and export manufacturers.
- [SHMLANG 中文站](https://www.shmlang.com/zh/?utm_source=github&utm_medium=readme&utm_campaign=gh_toolkit) — 站内 500+ 篇双语技术洞察。
- [Enterprise AI Agent & Skill Governance (ZH)](https://www.shmlang.com/zh/note/enterprise-ai-agent-skill-governance/?utm_source=github&utm_medium=readme&utm_campaign=gh_toolkit) — permissions, versioning, approval gates, and fallback SLOs for production Agent Skills.

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 SHMLANG.

Contributions welcome: new crawler names as providers change them, additional schema patterns, and platform-specific checks all make the tool better for everyone.
