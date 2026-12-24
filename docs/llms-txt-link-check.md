# Does llms.txt point to pages that still exist?

llms.txt is a plain Markdown file at the site root that lists the pages you want AI tools to read first. The [template in this repo](../templates/llms.txt) gives the structure. The problem shows up later: the file gets written once, the site changes, and some of the links in it point to pages that were moved, renamed or removed.

A list of dead links isn't much help to anything reading it.

## How the links go stale

- A page is renamed during a redesign, and the old URL now redirects or returns 404.
- A product is discontinued and its page is deleted, but it stays in the "Primary offerings" list.
- The site moves from `http` to `https`, or from `www` to the bare domain, and llms.txt still uses the old form.
- Language versions change paths, for example `/en/` is added, and the file keeps the old paths.
- Links were copied from a staging site.

## Check it with curl

Save the links from your llms.txt into a file, one per line:

```bash
curl -s https://example.com/llms.txt \
  | grep -oE 'https?://[^) ]+' \
  | sort -u > llms-links.txt
```

Then check each one and print its status and redirect target:

```bash
while read -r url; do
  curl -s -o /dev/null -L --max-redirs 5 \
    -w "%{http_code} %{num_redirects} %{url_effective}  <- $url\n" "$url"
done < llms-links.txt
```

How to read the output:

- `200` with `0` redirects: fine.
- `200` with one or more redirects: the link works, but it points to an old URL. Replace it with the final URL (`url_effective`).
- `404` or `410`: the page is gone. Remove the entry or point it to the replacement page.
- `403`: the page exists but blocks the request. Check whether crawlers are blocked too, for example by robots.txt or a firewall rule.
- `000`: no response. Check the domain spelling and DNS.

## Also check the content behind each link

A link that returns 200 can still be the wrong page. Open each linked page and confirm:

1. It is the page the description in llms.txt says it is.
2. The product or service is still offered.
3. Names, specifications and dates match what the rest of the site says.
4. The page isn't a thin placeholder or a "coming soon" page.

## Keep llms.txt in the release checklist

When pages are moved or removed, update llms.txt in the same change. Rerun the link check after each deploy, and keep a note of what changed, as with [robots.txt checks](robots-txt-ai-search-check.md).

More on GEO visibility checks: [SHMLANG](https://shmlang.com/en/solutions/geo-visibility/)
