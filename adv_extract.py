# From advertools 0.18.0 spider.py, MIT, see LICENSE-advertools.txt
def _extract_content(resp, **tags_xpaths):
    d = {}
    for tag, xpath in tags_xpaths.items():
        if not tag.startswith("h"):
            value = "@@".join(resp.xpath(xpath).getall())
            if value:
                d.update({tag: value})
        else:
            value = "@@".join([h.root.text_content() for h in resp.xpath(xpath)])
            if value:
                d.update({tag: value})
    return d
