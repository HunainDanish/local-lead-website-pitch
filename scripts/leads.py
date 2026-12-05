"""Score local-business leads and build a personalised preview page for each.

  python leads.py score leads.csv                      -> leads_ranked.csv
  python leads.py previews leads_ranked.csv --top 10 --out previews/
"""
import argparse
import csv
import html
import re
from pathlib import Path

FIELDS = ["name", "niche", "city", "phone", "email", "listing_url", "website", "rating", "reviews", "notes"]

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
    if not site:
        s += 50; why.append("no website")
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
            name=e["name"], city=e["city"] or "your area", niche_label=e["niche"].title() or "Local business",
            hero=hero, phone=e["phone"] or "[phone]", tel=re.sub(r"[^\d+]", "", r.get("phone") or ""),
            rating_html=rating, color=COLORS[i % len(COLORS)],
            cards="".join(f'<div class="card"><b>{html.escape(s)}</b><p>[One line about this service]</p></div>' for s in services),
            map_q=html.escape(f'{r.get("name", "")} {r.get("city", "")}'.replace(" ", "+")),
        )
        slug = re.sub(r"[^a-z0-9]+", "-", (r.get("name") or f"lead-{i}").lower()).strip("-")
        (out / slug).mkdir(exist_ok=True)
        (out / slug / "index.html").write_text(page, encoding="utf-8")
        print(f"{out / slug / 'index.html'}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("score"); s.add_argument("csv")
    p = sub.add_parser("previews"); p.add_argument("csv"); p.add_argument("--top", type=int, default=10)
    p.add_argument("--out", default="previews")
    a = ap.parse_args()
    {"score": cmd_score, "previews": cmd_previews}[a.cmd](a)


if __name__ == "__main__":
    main()
