---
name: local-lead-website-pitch
description: Find local businesses (any city, any niche) that have no website or a weak one, score them as leads, build each one a free personalised one-page preview site, and write the outreach message that links to it. Use when a freelancer or agency wants web-design clients, asks for leads in a city, or wants a pitch that gets replies instead of cold spam.
---

# Local lead finder + website pitch

Cold messages get ignored. A message that says **"I made this for your business - here's the link"**
gets opened, because the owner sees their own name on a finished page. This skill finds the businesses
that need a site, builds that preview, and writes the message.

## 1. Brief

Ask: target city/area (or several), niches (e.g. dentists, roofers, salons, restaurants, tutors), how many
leads, the user's price, and how they will contact owners (email, contact form, directory message, DM).

## 2. Find leads (web search; public business listings only)

For each niche + city, search public sources: Google Maps/Business listings, Yelp, Angi, Thumbtack,
Checkatrade, NHS/health directories, Facebook pages, local chambers of commerce. For every business
record: name, niche, city, phone, public email (if listed), listing URL, website (if any), rating and
review count, and a one-line note.

**Score** each lead (the script does this): no website = hot; website that is broken, not mobile-friendly,
not HTTPS or clearly outdated = warm; modern site = skip. Good reviews (4.0+ with 10+ reviews) mean the
business is real and busy, so it ranks higher.

Save to `leads.csv` with columns:
`name,niche,city,phone,email,listing_url,website,rating,reviews,notes`

Run `python scripts/leads.py score leads.csv` to dedupe and rank. It writes `leads_ranked.csv`.

**Always tell the user to double-check each lead on Google Maps before contacting it.** Directories are
out of date, and pitching a site to someone who just got one wastes everyone's time.

## 3. Build previews

`python scripts/leads.py previews leads_ranked.csv --top 10 --out previews/`
makes one mobile-friendly HTML page per hot/warm lead: business name, niche-specific hero line and
services, rating, click-to-call phone, opening-hours placeholder, map link and a contact section. Open a
few and improve the copy for that niche. Then deploy the folder free (Netlify Drop, Vercel or GitHub Pages)
so each lead has its own link.

## 4. Write the outreach

For each lead write three messages in the user's voice, with the preview link:
- **Email** (subject ≤ 50 chars, body ≤ 120 words): what you noticed (no site / site not working on
  phones), the link, what going live includes, one price, no pressure.
- **Short version** for contact forms and directory messages (≤ 400 chars).
- **Follow-up** 3-4 days later (≤ 60 words).

Rules: one message per business, personally addressed; no bulk blasting, no WhatsApp cold messages
(numbers get banned), honour opt-outs, include the sender's real name and how to reach them, and follow
anti-spam law (CAN-SPAM in the US, PECR/GDPR in the UK/EU: business addresses, clear identity, easy opt-out).

## 5. Getting paid (tell the user)

50% before starting and 50% before the site goes live on the client's domain; keep it on the user's own
hosting until paid; send a simple invoice; refuse overpayment/"refund the difference" requests (a common
scam). Suggest a monthly maintenance add-on for recurring income.
