# Does sitemap.xml list pages that redirect or return 404?

A sitemap.xml file tells search engines which URLs you want crawled and indexed. It is also one of the files AI crawlers and site checkers read when they look for the pages on a site. The trouble is that sitemaps are often generated once, or generated automatically from old records, and they keep listing URLs that now redirect, return 404, or point at pages you no longer want indexed.

A sitemap full of redirects and missing pages does not break the site. It does waste crawl attention, and it sends mixed signals about which URL is the current one.

## How bad URLs get into a sitemap

- A page was renamed or moved, and the sitemap still lists the old URL, which now redirects.
- A product was removed and its page returns 404 or 410, but the sitemap entry was never deleted.
- The sitemap lists URLs with the wrong host form, such as `http` instead of `https`, or `www` instead of the bare domain.
- A plugin includes tag pages, attachment pages, or filtered URLs that redirect or are marked noindex.
- Staging URLs were copied into the sitemap during a migration.

## Check every URL in the sitemap

Download the sitemap and pull out the URLs:

```bash
curl -s https://example.com/sitemap.xml \
  | grep -oE '<loc>[^<]+</loc>' \
  | sed -E 's#</?loc>##g' \
  | sort -u > sitemap-urls.txt
```

If the sitemap is an index that points to other sitemaps, download each listed sitemap and repeat the extraction.

Then request each URL without following redirects, so a redirect is visible instead of hidden:

```bash
while read -r url; do
  curl -s -o /dev/null --max-redirs 0 \
    -w "%{http_code} %{redirect_url}  <- $url\n" "$url"
done < sitemap-urls.txt
```

How to read the output:

- `200`: the URL is live. Keep it if the page should be indexed.
- `301`, `302`, `307` or `308`: the URL redirects. Replace it in the sitemap with the final destination, if that destination should be indexed.
- `404` or `410`: the page is gone. Remove the entry.
- `403`: the URL blocks the request. Check whether crawlers are blocked as well.
- `000`: no response. Check the host spelling and DNS.

## Also check what the live pages say about themselves

A URL that returns 200 can still be the wrong sitemap entry. For a sample of URLs, open the page and check:

1. The canonical tag points to this same URL, not to another page.
2. The page is not marked noindex.
3. The page is the current version of the product, article or service.
4. The URL uses the same host and protocol as the rest of the site.

## Keep the sitemap tied to publishing

When a page is moved or removed, update the sitemap in the same change. If the sitemap is generated automatically, check that the generator drops redirected and deleted URLs instead of keeping every URL it has ever seen. Rerun the check after each deploy, next to the [llms.txt link check](llms-txt-link-check.md) and the [robots.txt check](robots-txt-ai-search-check.md).

Reference: [What is sitemap.xml in SEO? A practical guide](https://shmlang.com/en/note/what-is-sitemap-xml-in-seo-a-practical-guide-1547/)

SHMLANG
