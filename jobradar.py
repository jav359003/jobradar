#!/usr/bin/env python3
"""jobradar - watch tech company career boards for internships, new grad, and PM roles.

Pure stdlib. No pip install. Hits the same public JSON APIs the career pages use.

  python3 jobradar.py                      # early-career roles across every company
  python3 jobradar.py --role intern --new  # only postings you haven't seen before
  python3 jobradar.py --tag ai,quant --loc "new york|remote"
  python3 jobradar.py --watch 900 --new --webhook <discord-or-slack-url>
"""

import argparse
import csv
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_DIR = os.path.expanduser("~/.jobradar")
STATE_FILE = os.path.join(STATE_DIR, "seen.json")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
TIMEOUT = 30

# ---------------------------------------------------------------- role matching

ROLE_PATTERNS = {
    "intern": r"\bintern(ship|s)?\b|\bco-?op\b|\bsummer 20\d\d\b|\bwinter 20\d\d\b|\bfall 20\d\d\b|\bspring 20\d\d\b|\bapprentice",
    "newgrad": r"\bnew ?grad(uate)?\b|\buniversity grad|\bearly career\b|\bcampus\b|\bentry[ -]level\b|\bgrad(uate)? (program|rotation|engineer|analyst)\b|\bassociate (software|product|data|research) \b|\b20(2[5-9]) grad",
    "pm": r"\bproduct manager\b|\bproduct management\b|\bassociate product manager\b|\bAPM\b|\btechnical program manager\b|\bTPM\b|\bproduct owner\b",
    "swe": r"\bsoftware engineer\b|\bsoftware development engineer\b|\bSDE\b|\bbackend\b|\bfront[ -]?end\b|\bfull[ -]?stack\b|\bmobile engineer\b|\biOS engineer\b|\bandroid engineer\b|\binfrastructure engineer\b|\bplatform engineer\b",
    "ml": r"\bmachine learning\b|\bML engineer\b|\bresearch (scientist|engineer)\b|\bdata scientist\b|\bAI engineer\b|\bapplied scientist\b|\bdeep learning\b",
    "data": r"\bdata (analyst|engineer|scientist)\b|\banalytics\b|\bbusiness intelligence\b",
    "quant": r"\bquant(itative)? (researcher|trader|developer|analyst)\b|\btrader\b|\btrading\b",
    "design": r"\bproduct designer\b|\bUX\b|\bUI designer\b|\bdesign (intern|engineer)\b|\bbrand designer\b",
    "security": r"\bsecurity engineer\b|\bappsec\b|\bapplication security\b|\bdetection engineer\b",
    "hardware": r"\bhardware engineer\b|\belectrical engineer\b|\bmechanical engineer\b|\bfirmware\b|\bASIC\b|\bFPGA\b",
}
# Titles that are never early-career, used when --early is on (the default).
SENIOR_RE = re.compile(
    r"\b(senior|staff|principal|lead|director|vp|vice president|head of|manager,|manager\b|architect|distinguished|fellow|"
    r"sr\.?|ii+|iv|l[4-9]\b|level [4-9]|executive|chief)\b",
    re.I,
)
EARLY_RE = re.compile(ROLE_PATTERNS["intern"] + "|" + ROLE_PATTERNS["newgrad"], re.I)
# "Campus Recruiter" and friends match the early-career words but are full-time recruiting jobs.
RECRUITING_RE = re.compile(r"\brecruit(er|ing|ment)\b|\btalent acquisition\b|\buniversity relations\b", re.I)


def compile_roles(roles):
    if not roles:
        return None
    missing = [r for r in roles if r not in ROLE_PATTERNS]
    if missing:
        sys.exit("unknown role(s): %s\nknown: %s" % (", ".join(missing), ", ".join(ROLE_PATTERNS)))
    return re.compile("|".join(ROLE_PATTERNS[r] for r in roles), re.I)


# ---------------------------------------------------------------- http

def http(url, data=None, headers=None, retries=2):
    hdrs = {"User-Agent": UA, "Accept": "application/json"}
    if data is not None:
        hdrs["Content-Type"] = "application/json"
    hdrs.update(headers or {})
    last = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, data=data, headers=hdrs)
            with urllib.request.urlopen(req, timeout=TIMEOUT) as fh:
                return json.loads(fh.read().decode("utf-8", "replace"))
        except Exception as exc:  # noqa: BLE001 - one bad board must not kill the run
            last = exc
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
    raise last


def iso(value):
    """Normalize the many date shapes boards return into YYYY-MM-DD."""
    if value in (None, "", 0):
        return ""
    if isinstance(value, (int, float)):
        secs = value / 1000.0 if value > 1e11 else float(value)
        try:
            return dt.datetime.fromtimestamp(secs, dt.timezone.utc).strftime("%Y-%m-%d")
        except (ValueError, OSError, OverflowError):
            return ""
    text = str(value)
    match = re.search(r"(\d{4})-(\d{2})-(\d{2})", text)
    if match:
        return match.group(0)
    match = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", text)
    if match:
        return "%s-%02d-%02d" % (match.group(3), int(match.group(1)), int(match.group(2)))
    # Workday style: "Posted 3 Days Ago" / "Posted Today"
    match = re.search(r"(\d+)\+? days? ago", text, re.I)
    if match:
        return (dt.date.today() - dt.timedelta(days=int(match.group(1)))).isoformat()
    if re.search(r"posted today", text, re.I):
        return dt.date.today().isoformat()
    return ""


# ---------------------------------------------------------------- providers
# Each returns a list of {id,title,location,url,posted,dept}.

def fetch_greenhouse(c):
    data = http("https://boards-api.greenhouse.io/v1/boards/%s/jobs" % c["token"])
    out = []
    for j in data.get("jobs", []):
        out.append({
            "id": str(j.get("id")),
            "title": j.get("title", ""),
            "location": (j.get("location") or {}).get("name", ""),
            "url": j.get("absolute_url", ""),
            "posted": iso(j.get("first_published") or j.get("updated_at")),
            "dept": "",
        })
    return out


def fetch_lever(c):
    data = http("https://api.lever.co/v0/postings/%s?mode=json" % c["token"])
    out = []
    for j in data:
        cat = j.get("categories") or {}
        out.append({
            "id": str(j.get("id")),
            "title": j.get("text", ""),
            "location": cat.get("location", ""),
            "url": j.get("hostedUrl", ""),
            "posted": iso(j.get("createdAt")),
            "dept": cat.get("team", ""),
        })
    return out


def fetch_ashby(c):
    data = http("https://api.ashbyhq.com/posting-api/job-board/%s?includeCompensation=false" % c["token"])
    out = []
    for j in data.get("jobs", []):
        if j.get("isListed") is False:
            continue
        out.append({
            "id": str(j.get("id")),
            "title": j.get("title", ""),
            "location": j.get("location", "") or ", ".join(j.get("secondaryLocations", []) or []),
            "url": j.get("jobUrl", "") or j.get("applyUrl", ""),
            "posted": iso(j.get("publishedAt") or j.get("updatedAt")),
            "dept": j.get("department", "") or j.get("team", ""),
        })
    return out


def fetch_smartrecruiters(c):
    out, offset = [], 0
    while True:
        url = "https://api.smartrecruiters.com/v1/companies/%s/postings?limit=100&offset=%d" % (c["token"], offset)
        data = http(url)
        batch = data.get("content", [])
        for j in batch:
            loc = j.get("location") or {}
            city = ", ".join(x for x in [loc.get("city"), loc.get("region"), loc.get("country")] if x)
            out.append({
                "id": str(j.get("id")),
                "title": j.get("name", ""),
                "location": city,
                "url": "https://jobs.smartrecruiters.com/%s/%s" % (c["token"], j.get("id")),
                "posted": iso(j.get("releasedDate")),
                "dept": (j.get("department") or {}).get("label", ""),
            })
        offset += len(batch)
        if len(batch) < 100 or offset >= data.get("totalFound", offset) or offset > 2000:
            return out


EARLY_FACET_RE = re.compile(r"intern|new college|new grad|graduate|academic|apprentice", re.I)


def fetch_workday(c):
    """Workday caps limit at 20 and only reports `total` on the first page.

    Boards like NVIDIA's carry 2000+ roles, so instead of paging through all of them we apply
    the board's own `workerSubType` facet (Intern / New College Graduate), discovered at runtime.
    """
    host, tenant, site = c["host"], c["tenant"], c["site"]
    base = "https://%s/wday/cxs/%s/%s/jobs" % (host, tenant, site)

    first = http(base, data=json.dumps({"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": ""}).encode())
    facets = {}
    for f in first.get("facets", []):
        if f.get("facetParameter") == "workerSubType":
            ids = [v["id"] for v in f.get("values", []) if EARLY_FACET_RE.search(v.get("descriptor", ""))]
            if ids:
                facets["workerSubType"] = ids

    out, offset = [], 0
    while offset < c.get("max", 400):
        payload = json.dumps({"appliedFacets": facets, "limit": 20, "offset": offset, "searchText": ""})
        data = http(base, data=payload.encode())
        posts = data.get("jobPostings", [])
        for j in posts:
            path = j.get("externalPath", "")
            out.append({
                "id": str(j.get("bulletFields", [path])[0] if j.get("bulletFields") else path),
                "title": j.get("title", ""),
                "location": j.get("locationsText", ""),
                "url": "https://%s/%s%s" % (host, site, path),
                "posted": iso(j.get("postedOn", "")),
                "dept": "",
            })
        offset += 20
        if len(posts) < 20:  # `total` is 0 on every page after the first, so page size is the signal
            break
    return out


def fetch_eightfold(c):
    """Eightfold ignores num> 10, so page in 10s. Sorted newest-first, so page 1 holds new drops."""
    host = c["host"]
    out, start = [], 0
    while start < c.get("max", 300):
        url = "https://%s/api/apply/v2/jobs?domain=%s&start=%d&num=10&sort_by=timestamp" % (host, c["token"], start)
        data = http(url)
        positions = data.get("positions", [])
        for j in positions:
            loc = j.get("location") or ", ".join(j.get("locations", []) or [])
            out.append({
                "id": str(j.get("id")),
                "title": j.get("name", ""),
                "location": loc,
                "url": j.get("canonicalPositionUrl") or "https://%s/careers/job/%s" % (host, j.get("id")),
                "posted": iso(j.get("t_create") or j.get("t_update")),
                "dept": j.get("department", ""),
            })
        start += len(positions)
        if len(positions) < 10:
            break
    return out


def fetch_amazon(c):
    out, offset = [], 0
    query = c.get("search", "")
    while offset < c.get("max", 600):
        url = ("https://www.amazon.jobs/en/search.json?base_query=%s&result_limit=100&offset=%d&sort=recent"
               % (urllib.parse.quote(query), offset))
        data = http(url, headers={"Accept": "application/json", "Referer": "https://www.amazon.jobs/en/search"})
        jobs = data.get("jobs", [])
        for j in jobs:
            out.append({
                "id": str(j.get("id_icims") or j.get("id")),
                "title": j.get("title", ""),
                "location": j.get("normalized_location") or j.get("location", ""),
                "url": "https://www.amazon.jobs" + (j.get("job_path") or ""),
                "posted": iso(j.get("posted_date")),
                "dept": j.get("business_category", ""),
            })
        offset += len(jobs)
        if len(jobs) < 100 or offset >= data.get("hits", 0):
            break
    return out


PROVIDERS = {
    "greenhouse": fetch_greenhouse,
    "lever": fetch_lever,
    "ashby": fetch_ashby,
    "smartrecruiters": fetch_smartrecruiters,
    "workday": fetch_workday,
    "eightfold": fetch_eightfold,
    "amazon": fetch_amazon,
}


# ---------------------------------------------------------------- core

def load_companies(path, only=None, tags=None, skip=None):
    with open(path) as fh:
        rows = json.load(fh)["companies"]
    if only:
        want = {x.strip().lower() for x in only}
        rows = [c for c in rows if c["key"].lower() in want or c["name"].lower() in want]
    if tags:
        want = {x.strip().lower() for x in tags}
        rows = [c for c in rows if want & {t.lower() for t in c.get("tags", [])}]
    if skip:
        drop = {x.strip().lower() for x in skip}
        rows = [c for c in rows if c["key"].lower() not in drop]
    return rows


def fetch_all(companies, workers=12, verbose=False):
    jobs, errors = [], []

    def one(c):
        fn = PROVIDERS.get(c["provider"])
        if not fn:
            return c, [], "unknown provider %s" % c["provider"]
        try:
            return c, fn(c), None
        except Exception as exc:  # noqa: BLE001
            return c, [], "%s: %s" % (type(exc).__name__, exc)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for c, rows, err in pool.map(one, companies):
            if err:
                errors.append((c["name"], err))
                continue
            for r in rows:
                r["company"] = c["name"]
                r["company_key"] = c["key"]
                r["tags"] = c.get("tags", [])
            jobs.extend(rows)
            if verbose:
                print("  %-22s %4d roles" % (c["name"], len(rows)), file=sys.stderr)
    return jobs, errors


def filter_jobs(jobs, role_re, early, query, loc, since_days):
    cutoff = ""
    if since_days:
        cutoff = (dt.date.today() - dt.timedelta(days=since_days)).isoformat()
    query_re = re.compile(query, re.I) if query else None
    loc_re = re.compile(loc, re.I) if loc else None
    out = []
    for j in jobs:
        title = j["title"]
        if role_re and not role_re.search(title):
            continue
        if early:
            if not EARLY_RE.search(title):
                continue
            if RECRUITING_RE.search(title):
                continue
            if SENIOR_RE.search(title) and not re.search(r"intern|co-?op|new ?grad", title, re.I):
                continue
        if query_re and not query_re.search(title):
            continue
        if loc_re and not loc_re.search(j.get("location") or ""):
            continue
        if cutoff and j.get("posted") and j["posted"] < cutoff:
            continue
        out.append(j)
    return out


def job_key(j):
    return "%s:%s" % (j["company_key"], j["id"])


def load_state():
    try:
        with open(STATE_FILE) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def save_state(state):
    os.makedirs(STATE_DIR, exist_ok=True)
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(state, fh)
    os.replace(tmp, STATE_FILE)


# ---------------------------------------------------------------- output

def render_table(jobs):
    if not jobs:
        return "no matches"
    lines = []
    for company in sorted({j["company"] for j in jobs}):
        rows = [j for j in jobs if j["company"] == company]
        lines.append("\n\033[1m%s\033[0m (%d)" % (company, len(rows)))
        for j in sorted(rows, key=lambda r: (r.get("posted") or "", r["title"]), reverse=True):
            loc = (j.get("location") or "")[:34]
            posted = j.get("posted") or "     -    "
            lines.append("  %s  %-62s  %-34s\n      %s" % (posted, j["title"][:62], loc, j["url"]))
    return "\n".join(lines)


def render_markdown(jobs):
    lines = ["| Company | Role | Location | Posted | Link |", "|---|---|---|---|---|"]
    for j in sorted(jobs, key=lambda r: (r["company"], r["title"])):
        lines.append("| %s | %s | %s | %s | [apply](%s) |"
                     % (j["company"], j["title"].replace("|", "/"), j.get("location", ""), j.get("posted", ""), j["url"]))
    return "\n".join(lines)


def write_csv(jobs, path):
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["company", "title", "location", "posted", "url", "company_key", "id"])
        w.writeheader()
        for j in jobs:
            w.writerow({k: j.get(k, "") for k in w.fieldnames})


def notify_webhook(url, jobs, limit=20):
    if not jobs:
        return
    head = "%d new early-career posting%s" % (len(jobs), "" if len(jobs) == 1 else "s")
    body = "\n".join("• %s — %s (%s)\n%s" % (j["company"], j["title"], j.get("location", "?"), j["url"])
                     for j in jobs[:limit])
    if len(jobs) > limit:
        body += "\n…and %d more" % (len(jobs) - limit)
    if "hooks.slack.com" in url:
        payload = {"text": "*%s*\n%s" % (head, body)}
    elif "discord.com" in url or "discordapp.com" in url:
        payload = {"content": ("**%s**\n%s" % (head, body))[:1900]}
    else:
        payload = {"title": head, "text": body, "jobs": jobs[:limit]}
    try:
        http(url, data=json.dumps(payload).encode(), retries=1)
    except Exception as exc:  # noqa: BLE001 - webhooks often 204 with empty body
        if not isinstance(exc, ValueError):
            print("webhook failed: %s" % exc, file=sys.stderr)


def notify_desktop(jobs):
    if not jobs or sys.platform != "darwin":
        return
    first = jobs[0]
    msg = "%s — %s" % (first["company"], first["title"])
    if len(jobs) > 1:
        msg += " (+%d more)" % (len(jobs) - 1)
    subprocess.run(
        ["osascript", "-e", 'display notification %s with title "jobradar"' % json.dumps(msg)],
        check=False,
    )


# ---------------------------------------------------------------- cli

def run_once(args, role_re):
    companies = load_companies(
        args.config,
        only=args.company.split(",") if args.company else None,
        tags=args.tag.split(",") if args.tag else None,
        skip=args.exclude.split(",") if args.exclude else None,
    )
    if not companies:
        sys.exit("no companies matched those filters")
    if not args.quiet:
        print("scanning %d boards…" % len(companies), file=sys.stderr)

    jobs, errors = fetch_all(companies, workers=args.workers, verbose=args.verbose)
    matches = filter_jobs(jobs, role_re, args.early, args.query, args.loc, args.since)

    state = load_state()
    if args.new:
        fresh = [j for j in matches if job_key(j) not in state]
    else:
        fresh = matches
    if args.new:
        now = dt.datetime.now().isoformat(timespec="seconds")
        for j in matches:
            state.setdefault(job_key(j), now)
        save_state(state)

    if args.json:
        print(json.dumps(fresh, indent=2))
    elif args.markdown:
        print(render_markdown(fresh))
    else:
        print(render_table(fresh))
    if args.csv:
        write_csv(fresh, args.csv)
        print("\nwrote %s" % args.csv, file=sys.stderr)

    if not args.quiet:
        print("\n%d/%d roles matched across %d companies%s"
              % (len(fresh), len(jobs), len(companies), " (new only)" if args.new else ""), file=sys.stderr)
    if errors and not args.quiet:
        print("boards that failed (%d): %s" % (len(errors), ", ".join("%s [%s]" % e for e in errors[:8])), file=sys.stderr)

    if args.webhook:
        notify_webhook(args.webhook, fresh)
    if args.desktop:
        notify_desktop(fresh)
    return fresh


def main():
    p = argparse.ArgumentParser(description="watch tech career boards for internships / new grad / PM roles")
    p.add_argument("--config", default=os.path.join(HERE, "companies.json"))
    p.add_argument("--role", default="", help="comma list: %s (default: any early-career title)" % ",".join(ROLE_PATTERNS))
    p.add_argument("--all-levels", dest="early", action="store_false",
                   help="do not restrict to intern/new-grad titles")
    p.add_argument("--company", default="", help="comma list of company keys")
    p.add_argument("--tag", default="", help="comma list of tags e.g. ai,fintech,quant,bigtech")
    p.add_argument("--exclude", default="", help="comma list of company keys to skip")
    p.add_argument("--query", default="", help="regex the title must match")
    p.add_argument("--loc", default="", help="regex the location must match e.g. 'new york|remote'")
    p.add_argument("--since", type=int, default=0, help="only postings from the last N days")
    p.add_argument("--new", action="store_true", help="only postings not seen on a previous run")
    p.add_argument("--watch", type=int, metavar="SECONDS", help="re-scan on an interval, forever")
    p.add_argument("--webhook", default=os.environ.get("JOBRADAR_WEBHOOK", ""), help="Slack or Discord webhook URL")
    p.add_argument("--desktop", action="store_true", help="macOS notification for new roles")
    p.add_argument("--json", action="store_true")
    p.add_argument("--markdown", action="store_true")
    p.add_argument("--csv", default="", help="also write results to this CSV path")
    p.add_argument("--workers", type=int, default=24)
    p.add_argument("--list-companies", action="store_true")
    p.add_argument("--verbose", action="store_true")
    p.add_argument("--quiet", action="store_true")
    p.set_defaults(early=True)
    args = p.parse_args()

    if args.list_companies:
        for c in load_companies(args.config):
            print("%-18s %-26s %-16s %s" % (c["key"], c["name"], c["provider"], ",".join(c.get("tags", []))))
        return

    role_re = compile_roles([r for r in args.role.split(",") if r.strip()]) if args.role else None

    if args.watch:
        print("watching every %ds — ctrl-c to stop" % args.watch, file=sys.stderr)
        while True:
            try:
                run_once(args, role_re)
            except KeyboardInterrupt:
                return
            except Exception as exc:  # noqa: BLE001 - keep the watcher alive
                print("scan failed: %s" % exc, file=sys.stderr)
            time.sleep(args.watch)
    else:
        run_once(args, role_re)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
