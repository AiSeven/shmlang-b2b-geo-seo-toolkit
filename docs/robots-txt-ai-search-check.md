# Does robots.txt block the pages you actually want AI search to read?

It happens more than people think. A site gets a robots.txt file during a redesign or a staging cleanup. Months later someone asks ChatGPT or Perplexity about the product, and the answer either skips the company or pulls an old third-party page instead. One of the first files worth opening is robots.txt.

## Staging rules that followed the site to production

A common one:

```
User-agent: *
Disallow: /
```

That's fine on a test server. If it ships with the launch, crawlers are told to stay out of the whole site. It's easy to miss because the pages still load fine in a browser.

## Rules written for one bot, copied to all of them

```
User-agent: *
Disallow: /products/
```

Maybe the plan was to keep one aggressive scraper away from the catalog. Written under `User-agent: *`, it applies to every crawler that reads the file, including search engines and AI search crawlers that respect robots.txt.

## Blocking files the page needs

```
User-agent: *
Disallow: /wp-content/
Disallow: /*.js$
Disallow: /*.css$
```

If scripts or styles are blocked, a crawler may not see the page the way a visitor does. Specs that load through a script can end up missing.

## A quick check

1. Open `https://example.com/robots.txt` in a browser. Read it top to bottom.
2. Write down each `Disallow` and which `User-agent` it sits under.
3. For each important page (product pages, spec pages, FAQ, About), check if any rule covers its path.
4. Check whether CSS, JS or image folders the pages depend on are blocked.
5. If the site has a sitemap, see that `Sitemap:` points to the current file and that the listed pages aren't disallowed.
6. After fixing, fetch robots.txt again and confirm the change is live, not cached from an old deploy.

## Keep a note of what changed

Write down the date, the old rule, the new rule and why. When someone asks later why AI answers changed, or didn't, you'll have something to look at besides guesses.

robots.txt is only one piece. A page can be crawlable and still be unclear, outdated or contradicted by another page. But if it's blocked here, the rest doesn't matter much.

More on GEO visibility checks: [SHMLANG](https://shmlang.com/en/solutions/geo-visibility/)
