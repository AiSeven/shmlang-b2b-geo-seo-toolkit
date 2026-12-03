# B2B GEO & SEO 工具箱

**面向 B2B、制造业与外贸出海官网的 SEO + GEO 工程起步套件。**
一套模板加一个零依赖检查脚本，帮你判断搜索引擎**和** AI 答案引擎到底能不能发现、读懂并引用你的网站。

[English](README.md) · [简体中文](README_CN.md)

---

大多数制造业与外贸官网处于一种尴尬状态：技术上能被收录，搜索里却查不到。Google 能爬到页面，但页面上没有任何东西给 AI 答案引擎一个引用它的理由——没有 `llms.txt`、没有产品结构化数据、没有明确的爬虫策略、多语言版本之间缺少 canonical 与 hreflang 规范。

这个工具箱就是那个短平快的解法。它不是框架、不是看板、也不卖服务：四个模板加一个脚本，全部标准库实现，一个下午就能读完。

## 快速开始

```bash
git clone https://github.com/AiSeven/shmlang-b2b-geo-seo-toolkit.git
cd shmlang-b2b-geo-seo-toolkit

# 1. 先看现有站点缺什么
python3 scripts/check_site_geo_seo.py https://your-domain.com

# 2. 用 templates/ 里的模板把坑补上
#    llms.txt、robots-ai-ready.txt、schema-b2b-product-faq.json

# 3. 复查，确认分数真的上去了
python3 scripts/check_site_geo_seo.py https://your-domain.com --json
```

不需要 `pip install`，不需要 API Key，Python 3.8+ 加可访问外网即可。

## 脚本检查哪些项

`scripts/check_site_geo_seo.py` 会抓取目标页面及其发现类文件，按九项检查给出百分制评分。

| # | 检查项 | 权重 | 通过条件 |
|---|-------|------|---------|
| 1 | HTTPS 可达性 | 15 | 走 HTTPS 且返回 2xx/3xx |
| 2 | HTML 正文 | 4 | 返回非空 HTML 文档 |
| 3 | `<title>` | 10 | 存在，长度 15–65 字符 |
| 4 | meta description | 8 | 存在，长度 50–160 字符 |
| 5 | canonical | 8 | 已声明，且为绝对地址 |
| 6 | hreflang | 7 | 声明了语言替代版本，含 `x-default` |
| 7 | JSON-LD 结构化数据 | 14 | JSON 合法，且含 `Organization`、`Product`、`FAQPage` |
| 8 | robots.txt | 9 | 可访问，未误封 AI 爬虫或已显式配置 |
| 9 | sitemap.xml | 8 | 在 `/sitemap.xml` 找到，或在 robots.txt 中声明 |
| 10 | llms.txt | 9 | 站点根目录存在，且以 H1 开头 |

警告项按半分计。退出码跟随分数：`0` 为 75 分以上，`1` 为 40–74，`2` 为 40 分以下或站点不可达——所以可以直接丢进 CI。

### 真实输出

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

一个完全没做配置的站点会跑到 20 多分，并按权重从高到低列出最该先修的三项。

### 常用参数

```bash
python3 scripts/check_site_geo_seo.py https://your-domain.com        # 彩色报告
python3 scripts/check_site_geo_seo.py your-domain.com --json         # 机器可读输出
python3 scripts/check_site_geo_seo.py https://your-domain.com --timeout 20
python3 scripts/check_site_geo_seo.py https://staging.internal --insecure
python3 scripts/check_site_geo_seo.py --help
```

放进 CI，结构化数据退化或误加一条 `Disallow: /` 会直接让构建失败：

```yaml
# .github/workflows/geo-check.yml
name: GEO check
on: [push]
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: 检查线上站点
        run: python3 scripts/check_site_geo_seo.py https://your-domain.com --no-colour
```

## 模板与校验脚本

| 文件 | 是什么 | 放哪里 |
|------|-------|--------|
| `templates/llms.txt` | 面向 AI 答案引擎的站点导读，带逐字段注释 | 站点根目录 `/llms.txt` |
| `templates/robots-ai-ready.txt` | 按 AI 爬虫逐一放行并声明 sitemap 的 `robots.txt` | `/robots.txt` |
| `templates/schema-b2b-product-faq.json` | `Organization` + `WebSite` + `BreadcrumbList` + `Product` + `FAQPage` 合成一个 `@graph` | `<head>` 内的 `<script type="application/ld+json">` |
| `scripts/check_site_geo_seo.py` | 站点 GEO/SEO 检查脚本 | 任意装有 Python 3.8+ 的地方 |
| `templates/agent-skill-manifest.json` | 企业 AI Agent Skill 治理声明模板（准入检查、原子边界、最小权限、降级与维护 SLO） | Skill 仓库 / CI 流水线 |
| `scripts/validate_skill_manifest.py` | 零依赖 AI Agent Skill 治理清单 CI 校验脚本 | 任意装有 Python 3.8+ 的地方 |

每个模板注释里写的是**为什么**这么写，不只是怎么写。占位符统一用 `<尖括号>`，发布前请全部替换。

### 为什么要 `llms.txt`

`robots.txt` 说的是爬虫**可以**读什么，`llms.txt` 说的是**值得**读什么：产品、规格、案例、联系方式，浓缩在一百行以内。答案引擎靠上下文窗口工作，不是靠抓取配额，一份精心整理的导读能明显提高"被引用的那一页是对的"的概率，而不是让它抓到某个随机分类页。

### 为什么产品级 schema 比只有 `Organization` 有用

只写 `Organization`，答案引擎只知道你是谁。补上带 `additionalProperty` 与 `offers` 的 `Product`，再加一个基于真实买家问题的 `FAQPage`，它才有能力回答"X 的额定功率是多少、能不能发德国"并把你的页面作为引用来源。模板里顺带给了 `BreadcrumbList`，让答案引擎能还原页面在站内的位置。

## 能力对照

| 能力 | 本工具箱 | 常见付费 SEO 工具 |
|------|---------|------------------|
| 页面级技术检查 | 是，9 项 | 是 |
| AI 爬虫策略审计（`GPTBot`、`ClaudeBot`、`PerplexityBot` 等） | 是 | 很少有 |
| `llms.txt` 存在性与结构 | 是 | 几乎没有 |
| Schema 校验 | 存在性 + 核心类型 | 完整校验器 |
| 关键词研究、排名追踪、外链分析 | 否 | 是 |
| 成本 | 免费，MIT | 月度订阅 |
| 可离线 / 可进 CI | 是 | 通常不行 |

它是一个起飞前检查清单，不替代关键词与外链平台。用它保证技术底座不出错，排名追踪交给别的工具。

## 支持

- 工具与模板问题：在本仓库提 issue。
- 多语言与出海站点整体诊断：[SHMLANG 增长审计](https://www.shmlang.com/zh/solutions/growth-audit/?utm_source=github&utm_medium=readme&utm_campaign=gh_toolkit)
- AI 搜索可见度专项：[GEO 可见性审计](https://www.shmlang.com/zh/solutions/geo-visibility-review/?utm_source=github&utm_medium=readme&utm_campaign=gh_toolkit)

## 延伸阅读

- [SHMLANG 中文站](https://www.shmlang.com/zh/?utm_source=github&utm_medium=readme&utm_campaign=gh_toolkit) —— 面向 B2B、外贸与制造业的网站工程、Google SEO 与 GEO。
- [SHMLANG English site](https://www.shmlang.com/en/?utm_source=github&utm_medium=readme&utm_campaign=gh_toolkit) —— 500+ bilingual technical notes on the same topics.
- [企业 AI Agent 与 Skill 治理：权限、版本和审批](https://www.shmlang.com/zh/note/enterprise-ai-agent-skill-governance/?utm_source=github&utm_medium=readme&utm_campaign=gh_toolkit) —— 生产级 Skill 封装、审批门禁与降级回滚规范。

## 许可证

MIT，详见 [LICENSE](LICENSE)。Copyright (c) 2026 SHMLANG。

欢迎贡献：AI 厂商调整爬虫名称后的补充、新的 Schema 模式、以及平台相关的检查项，都会让这个工具对所有人更有用。
