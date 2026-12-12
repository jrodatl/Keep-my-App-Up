"""Website acceptance checks for keepmyappup.com.

Run: python3 website/tests/check_site.py
Exit code 0 means every check passed.
"""
import pathlib
import re
import sys
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parents[1] / "public"
INDEX = (ROOT / "index.html").read_text(encoding="utf-8")
failures = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f": {detail}"))
    if not ok:
        failures.append(name)


class Collector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.hrefs, self.stack, self.errors = set(), [], [], []
        self.void = {"meta", "link", "br", "img", "input", "hr", "source", "area", "base", "col", "wbr", "path", "circle"}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            if a["id"] in self.ids:
                self.errors.append(f"duplicate id {a['id']}")
            self.ids.add(a["id"])
        if tag == "a":
            self.hrefs.append(a.get("href", ""))
        if tag not in self.void:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in self.void:
            return
        if not self.stack or self.stack[-1] != tag:
            self.errors.append(f"unbalanced </{tag}> (open: {self.stack[-3:]})")
            if tag in self.stack:
                while self.stack and self.stack.pop() != tag:
                    pass
        else:
            self.stack.pop()


p = Collector()
p.feed(INDEX)
check("HTML tags balanced, ids unique", not p.errors and not p.stack, "; ".join(p.errors[:5]) + str(p.stack))

# 1. Every in-page link points at a real section; every local file exists.
broken = []
for h in p.hrefs:
    if h.startswith("#"):
        if h[1:] not in p.ids:
            broken.append(h)
    elif h.startswith(("mailto:", "tel:", "https://")):
        continue
    elif h.startswith("/"):
        if h != "/" and not (ROOT / h.lstrip("/")).exists():
            broken.append(h)
    else:
        broken.append(h)
check("No broken links", not broken, ", ".join(broken))

# 2. Each plan shows its approved price and included items, and old prices are gone.
text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", INDEX))
plans = re.findall(r'<article class="plan[^"]*">(.*?)</article>', INDEX, re.S)
plan_text = {}
for block in plans:
    name = re.search(r"<h3>(.*?)</h3>", block).group(1)
    plan_text[name] = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", block))
expected = {
    "Just Keep It Up": ["$49 a month", "$99", "Setup $49 one time", "Hosting for one app", "add $29 a month"],
    "Keep It Running": ["$199 a month", "1 engineer hour", "Setup Free", "Unlimited small fixes", "one always on server",
                        "App down Within 4 business hours"],
    "Grow": ["$599 a month", "50 conversations", "3 engineer hours", "roll over for up to 3 months", "Setup Free",
             "unlimited small fixes", "Up to $25 of cloud usage", "App down Within 1 hour, 7 AM to 11 PM ET, every day"],
    "Scale": ["$1,499 a month", "150 conversations", "8 engineer hours", "roll over for up to 3 months", "Setup Free",
              "Up to $50 of cloud usage", "around the clock once our night shift starts"],
}
check("Exactly four plans", sorted(plan_text) == sorted(expected), str(sorted(plan_text)))
for name, items in expected.items():
    for item in items:
        check(f"{name} shows '{item}'", item in plan_text.get(name, ""), "missing")
for price in ["$0 free fit screen", "$125 an hour", "$99 for each 25", "Setup on Just Keep It Up $49 one time",
              "we warn you at 75%", "cost plus 3%", "What counts as a small fix?", "Your agent builds it. We keep it up."]:
    check(f"Price '{price}' shown", price in text, "missing")
for old in [r"\$499\b", r"\$1,299\b", r"about \$125", r"\$399", r"Go-Live", r"Within 2 hours",
            r"goes down \(around the clock on Scale\)", r"Bricolage"]:
    check(f"Old wording {old} absent", not re.search(old, text), "still on the page")

# 2b. Fit screen facts, and nothing undecided about setup.
for fact in ["Results within 48 hours", "reviewed by a real person", "ready-to-paste Lovable or Bolt prompt",
             "one fixed price for us to fix it all", "We fix nothing until you approve the price"]:
    check(f"Fit screen shows '{fact}'", fact in text, "missing")
check("Just Keep It Up does not say Setup Free", "Setup Free" not in plan_text.get("Just Keep It Up", ""), "found")
check("No refund terms on the page", "refund" not in text.lower(), "found")
check("No old #go-live anchor", "go-live" not in INDEX, "found")

# 2c. AI tools named in the chips, FAQ and description (J-Rod, 2026-11-28).
tools = ["Lovable", "Bolt", "Replit", "v0", "Base44", "Claude", "ChatGPT", "Cursor", "Windsurf"]
chips = re.findall(r'<span class="chip">(.*?)</span>', INDEX)
check("Builder chips list every AI tool", chips == tools, str(chips))
desc = re.search(r'name="description" content="([^"]+)"', INDEX).group(1)
faq = re.search(r"Which AI tools do you support\?</summary>\s*<p>(.*?)</p>", INDEX, re.S).group(1)
for where, txt in [("description", desc), ("FAQ", faq)]:
    missing = [x for x in tools if x not in txt]
    check(f"{where} names every AI tool", not missing, str(missing))
    check(f"{where} keeps 'and similar AI tools'", "and similar AI tools" in txt, "missing")

PAGES = {f.name: f.read_text(encoding="utf-8") for f in ROOT.glob("*.html")}

# 3. No leftover draft or placeholder wording on any page (any letter case).
for fname, html in PAGES.items():
    low = html.lower()
    for bad in ["placeholder", "draft", "[confirm", "tbd", "lorem", "claude:"]:
        check(f"{fname}: no '{bad}'", bad not in low, "found")
    # 4. No em or en dash characters (house style).
    check(f"{fname}: no em or en dashes", not re.search("[\u2013\u2014\u2015]", html), "found")
    # 7. No payment links and no scripts.
    check(f"{fname}: no scripts", "<script" not in low, "found a script tag")
    for host in ["stripe.com", "paypal", "squareup", "square.link", "venmo", "cash.app", "checkout"]:
        check(f"{fname}: no payment host '{host}'", host not in low, "found")
    # Only allowed outside hosts in href/src.
    for url in re.findall(r'(?:href|src)="(https?://[^"]+)"', html):
        ok = url.startswith(("https://keepmyappup.com", "https://fonts.googleapis.com", "https://fonts.gstatic.com"))
        check(f"{fname}: allowed outside link {url}", ok, "not on the allowed list")

# 5. Contact details present in full.
for item in ["support@keepmyappup.com", "Monday to Friday, 9 AM to 6 PM Eastern", "GoPiPER, LLC"]:
    check(f"Contact detail '{item}'", item in text, "missing")
# J-Rod, 2026-12-11: no public phone number or mailing address on any page.
for fname, html in PAGES.items():
    for gone in ["877-467-4737", "tel:", "Bells Ferry", "30144"]:
        check(f"{fname}: no '{gone}'", gone not in html, "found")

# 6. Search basics.
check("Title present", "<title>Keep My App Up</title>" in INDEX)
check("Meta description present", 'name="description"' in INDEX)
check("Canonical link present", 'rel="canonical"' in INDEX)
for f in ["404.html", "robots.txt", "sitemap.xml", "favicon.svg"]:
    check(f"File {f} exists", (ROOT / f).exists())

print()
print(f"{len(failures)} failures")
sys.exit(1 if failures else 0)
