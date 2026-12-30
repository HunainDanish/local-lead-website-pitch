"""Check, score and build a personalised preview page for local-business leads.

  python leads.py check leads.csv                      -> leads_checked.csv (dead, parked or hijacked domains)
  python leads.py score leads.csv                      -> leads_ranked.csv
  python leads.py previews leads_ranked.csv --top 10 --out previews/
"""
import argparse
import csv
import html
import re
import socket
import ssl
import string
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

FIELDS = ["name", "niche", "city", "phone", "email", "listing_url", "website", "rating", "reviews", "notes",
          "business_type", "site_status", "site_note"]

NICHE = {
    "dentist": ("Gentle, modern dental care for the whole family",
                ["Check-ups & cleaning", "Teeth whitening", "Emergency appointments", "Implants & crowns"]),
    "roof": ("Roof repairs and replacements you can count on",
             ["Leak repair", "Full roof replacement", "Storm damage", "Free inspections"]),
    "plumb": ("Fast, reliable plumbing - day and night",
              ["Emergency call-outs", "Leaks & blocked drains", "Boilers & water heaters", "Bathroom fitting"]),
    "salon": ("Look and feel your best", ["Cuts & styling", "Colour", "Treatments", "Bridal & events"]),
    "restaurant": ("Fresh food, made with love", ["Dine in", "Takeaway", "Catering", "Private events"]),
    "tutor": ("Results-focused tutoring", ["One-to-one lessons", "Exam preparation", "Online sessions", "Free trial lesson"]),
    "clean": ("Spotless homes and offices", ["Regular cleaning", "Deep cleaning", "End of tenancy", "Office cleaning"]),
    "mechanic": ("Honest car repairs at fair prices", ["Servicing", "Diagnostics", "Brakes & tyres", "MOT / inspections"]),
}
DEFAULT = ("Trusted local service, done right", ["Our services", "Free quotes", "Experienced team", "Fast response"])


def norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def score(row):
    s, why = 0, []
    site = (row.get("website") or "").strip().lower()
    note = (row.get("notes") or "").lower()
    status = (row.get("site_status") or "").strip().lower()
    if not site:
        s += 50; why.append("no website")
    elif status in ("dead", "parked"):
        s += 45; why.append(f"website is {status}")
    elif status == "suspicious":
        s += 40; why.append("domain may be hijacked - check by hand")
    elif status == "bad certificate":
        s += 30; why.append("security certificate error")
    elif any(k in note for k in ("broken", "not mobile", "outdated", "old site", "no https", "slow")):
        s += 30; why.append("weak website")
    elif site.startswith("http://"):
        s += 20; why.append("no https")
    else:
        s -= 20; why.append("has a website")
    try:
        r, n = float(row.get("rating") or 0), int(float(row.get("reviews") or 0))
    except ValueError:
        r, n = 0, 0
    if r >= 4.0 and n >= 10:
        s += 20; why.append(f"{r}* from {n} reviews")
    elif n >= 3:
        s += 8
    if row.get("email"):
        s += 10; why.append("public email")
    if row.get("phone"):
        s += 5
    tier = "hot" if s >= 60 else "warm" if s >= 30 else "skip"
    return s, tier, "; ".join(why)


PARKED = re.compile(r"domain (?:name )?(?:is|may be) for sale|buy this domain|this domain (?:is parked|has expired)|"
                    r"parked (?:free|domain)|domain has expired|sedoparking|parkingcrew|hugedomains|"
                    r"dan\.com/buy-domain|renew (?:this|your) domain", re.I)
SPAM = re.compile(r"\b(?:online casino|casino bonus|slot gacor|judi|togel|sportsbook|sports betting|viagra|cialis|"
                  r"payday loans?|escorts?|porn|replica watches)\b", re.I)
GENERIC = {"the", "and", "ltd", "limited", "llp", "llc", "inc", "co", "company", "services", "service", "group"}


def host_of(url):
    try:
        h = (urllib.parse.urlsplit(url).hostname or "").lower()
    except ValueError:
        return ""
    return h[4:] if h.startswith("www.") else h


def check_site(url, name):
    """-> (status, note). Reads one page as text; nothing on it is run."""
    if "://" not in url:
        url = "http://" + url
    if not url.lower().startswith(("http://", "https://")) or not host_of(url):
        return "unknown", "not a web address"
    try:
        socket.getaddrinfo(host_of(url), 443)
    except (socket.gaierror, UnicodeError):
        try:
            socket.getaddrinfo("www." + host_of(url), 443)
        except (socket.gaierror, UnicodeError):
            return "dead", "domain does not resolve (expired, or mistyped in the listing)"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; site-check)"})
    try:
        with urllib.request.urlopen(req, timeout=15) as res:
            final, body = res.geturl(), res.read(400_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code in (404, 410) or e.code >= 500:
            return "dead", f"home page returns error {e.code} - open it by hand to confirm"
        return "unknown", f"site refused the check ({e.code}) - open it by hand"
    except (urllib.error.URLError, OSError, ValueError) as e:
        if isinstance(getattr(e, "reason", e), ssl.SSLError):
            return "bad certificate", "browser will show a security warning"
        return "unknown", "no answer - try it by hand"
    except Exception:
        return "unknown", "could not read the page - open it by hand"
    title = re.search(r"<title[^>]*>(.*?)</title>", body, re.I | re.S)
    title = html.unescape(re.sub(r"\s+", " ", title.group(1))).strip()[:80] if title else ""
    text = html.unescape(re.sub(r"<script\b.*?</script>|<style\b.*?</style>|<[^>]+>", " ", body, flags=re.I | re.S))
    words = [w for w in re.findall(r"[a-z0-9]+", (name or "").lower().replace("'", "")) if len(w) > 2 and w not in GENERIC]
    flat = norm(text + title + host_of(final))
    named = not words or any(w in flat for w in words)
    if PARKED.search(title) or (PARKED.search(body) and len(text.split()) < 400):
        return "parked", f"parking or for-sale page: '{title}'"
    spam = SPAM.search(title) or (SPAM.search(text) if not named else None)
    if spam:
        return "suspicious", f"unrelated content ('{spam.group(0).lower()}') - do not send anyone this link"
    if not named:
        moved = f", redirects to {host_of(final)}" if host_of(final) != host_of(url) else ""
        return "unknown", f"business name not found on the page{moved} - open it by hand"
    return "ok", ""


def cmd_check(a):
    try:
        socket.getaddrinfo("example.com", 443)
    except socket.gaierror:
        raise SystemExit("No internet connection, so every site would look dead. Nothing was written.")
    rows = list(csv.DictReader(open(a.csv, encoding="utf-8-sig")))
    sites = [(r.get("website") or "").strip() for r in rows]
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda x: check_site(x[0], x[1].get("name")) if x[0] else ("", ""), zip(sites, rows)))
    counts = {}
    for r, site, (r["site_status"], r["site_note"]) in zip(rows, sites, results):
        if site:
            counts[r["site_status"]] = counts.get(r["site_status"], 0) + 1
            print(f"{r['site_status']:16s} {(r.get('name') or '')[:32]:32s} {site}  {r['site_note']}")
    dest = Path(a.csv).with_name(Path(a.csv).stem + "_checked.csv")
    with open(dest, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
    print(f"-> {dest}  {counts}")


def cmd_score(a):
    rows = list(csv.DictReader(open(a.csv, encoding="utf-8-sig")))
    seen, out = set(), []
    for r in rows:
        key = (norm(r.get("name")), norm(r.get("phone")) or norm(r.get("city")))
        if key in seen:
            continue
        seen.add(key)
        r["score"], r["tier"], r["why"] = score(r)
        out.append(r)
    out.sort(key=lambda r: -r["score"])
    dest = Path(a.csv).with_name(Path(a.csv).stem + "_ranked.csv")
    with open(dest, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS + ["score", "tier", "why"], extrasaction="ignore")
        w.writeheader(); w.writerows(out)
    counts = {t: sum(r["tier"] == t for r in out) for t in ("hot", "warm", "skip")}
    print(f"{len(rows)} rows, {len(rows) - len(out)} duplicates removed -> {dest}  {counts}")


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{name} | {city}</title>
<style>
:root{{--c:{color}}}*{{box-sizing:border-box}}body{{margin:0;font-family:system-ui,Segoe UI,Arial,sans-serif;color:#1d232a;line-height:1.55}}
header{{background:linear-gradient(135deg,var(--c),#111);color:#fff;padding:64px 20px 72px;text-align:center}}
h1{{font-size:clamp(2rem,6vw,3.2rem);margin:.2em 0}}.tag{{opacity:.9;font-size:1.15rem;margin:0 auto 1.4em;max-width:36em}}
.btn{{display:inline-block;background:#fff;color:var(--c);padding:14px 26px;border-radius:999px;font-weight:700;text-decoration:none;margin:4px}}
.btn.alt{{background:transparent;color:#fff;border:2px solid #fff}}section{{max-width:960px;margin:auto;padding:48px 20px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px}}.card{{border:1px solid #e3e6ea;border-radius:14px;padding:20px}}
.card b{{color:var(--c)}}.stars{{color:#f5a623;font-size:1.3rem}}footer{{background:#f4f6f8;text-align:center;padding:28px;font-size:.9rem;color:#5b6570}}
</style></head><body>
<header><div>{niche_label} in {city}</div><h1>{name}</h1><p class="tag">{hero}</p>
<a class="btn" href="tel:{tel}">Call {phone}</a><a class="btn alt" href="#contact">Get a free quote</a>
{rating_html}</header>
<section><h2>What we do</h2><div class="grid">{cards}</div></section>
<section><h2>Why {city} chooses us</h2><div class="grid">
<div class="card"><b>Local & trusted</b><p>Serving {city} with care and honest prices.</p></div>
<div class="card"><b>Fast response</b><p>Call or message and we get back to you the same day.</p></div>
<div class="card"><b>Easy booking</b><p>Book by phone or with the form below, on any device.</p></div></div></section>
<section id="contact"><h2>Contact</h2><p>Phone: <a href="tel:{tel}">{phone}</a><br>Area: {city}<br>Opening hours: [add hours]</p>
<p><a class="btn" style="background:var(--c);color:#fff" href="https://www.google.com/maps/search/{map_q}">Find us on the map</a></p></section>
<footer>Sample homepage prepared for {name}. Photos, hours and wording can all be changed.</footer>
</body></html>"""

COLORS = ["#0b6bcb", "#0f8a5f", "#b4442a", "#6a3fb5", "#c2185b", "#00838f", "#ad6800"]


def cmd_previews(a):
    rows = [r for r in csv.DictReader(open(a.csv, encoding="utf-8-sig")) if r.get("tier", "hot") != "skip"]
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    for i, r in enumerate(rows[: a.top]):
        niche = (r.get("niche") or "").lower()
        hero, services = next((v for k, v in NICHE.items() if k in niche), DEFAULT)
        e = {k: html.escape(r.get(k) or "") for k in FIELDS}
        rating = ""
        if r.get("rating"):
            rating = f'<p class="stars">★ {e["rating"]} <small style="color:#fff">({e["reviews"]} reviews)</small></p>'
        page = PAGE.format(
            name=e["name"], city=e["city"] or "your area", niche_label=html.escape(string.capwords(r.get("niche") or "")) or "Local business",
            hero=hero, phone=e["phone"] or "[phone]", tel=re.sub(r"[^\d+]", "", r.get("phone") or ""),
            rating_html=rating, color=COLORS[i % len(COLORS)],
            cards="".join(f'<div class="card"><b>{html.escape(s)}</b><p>[One line about this service]</p></div>' for s in services),
            map_q=urllib.parse.quote_plus(f'{r.get("name") or ""} {r.get("city") or ""}'.strip()),
        )
        slug = re.sub(r"[^a-z0-9]+", "-", (r.get("name") or f"lead-{i}").lower()).strip("-")
        (out / slug).mkdir(exist_ok=True)
        (out / slug / "index.html").write_text(page, encoding="utf-8")
        print(f"{out / slug / 'index.html'}")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check"); c.add_argument("csv")
    s = sub.add_parser("score"); s.add_argument("csv")
    p = sub.add_parser("previews"); p.add_argument("csv"); p.add_argument("--top", type=int, default=10)
    p.add_argument("--out", default="previews")
    a = ap.parse_args()
    {"check": cmd_check, "score": cmd_score, "previews": cmd_previews}[a.cmd](a)


if __name__ == "__main__":
    main()
