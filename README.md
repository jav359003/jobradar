# jobradar

Watches 112 tech company career boards and tells you the minute an internship, new-grad, or PM role drops.

**[Full company list, per-board counts, and honest latency limits → COVERAGE.md](COVERAGE.md)**

No scraping of HTML, no Selenium, no API keys, no `pip install`. It calls the same public JSON endpoints the companies' own careers pages call (Greenhouse, Lever, Ashby, SmartRecruiters, Workday, Eightfold, amazon.jobs). Full sweep of every board: **19 seconds**.

```bash
python3 jobradar.py                       # every early-career role, all companies
python3 jobradar.py --new                 # only what you haven't seen before
python3 jobradar.py --tag ai --loc "san francisco|new york|remote"
python3 jobradar.py --role intern --since 3
python3 jobradar.py --company notion,stripe,ramp
```

## The thing you actually want: alerts the moment a role posts

```bash
python3 jobradar.py --watch 600 --new --quiet \
  --webhook https://discord.com/api/webhooks/...
```

Re-scans every 10 minutes, pings your Discord/Slack only with roles that were not there last time. `--desktop` gives you a macOS notification instead. Or run it from cron every 15 min:

```
JOBRADAR_WEBHOOK=https://discord.com/api/webhooks/...

*/15 * * * * cd $HOME/dev/jobradar && mkdir -p $HOME/.jobradar && /usr/bin/python3 jobradar.py --new --quiet --webhook "$JOBRADAR_WEBHOOK" >> $HOME/.jobradar/log 2>&1
```

Set the webhook **inside the crontab** as shown. Cron does not read `.zshrc` or `.bash_profile`, so a
variable exported in your shell is empty here and the job posts nowhere. The `mkdir -p` matters too:
the log redirect is set up before Python starts, so a missing `~/.jobradar` kills the job silently on
the first run. Check `~/.jobradar/log` if nothing arrives.

Seen-role state lives in `~/.jobradar/seen.json`. Delete it to reset.

## Filters

| Flag | What it does |
|---|---|
| `--role` | `intern, newgrad, pm, swe, ml, data, quant, design, security, hardware` (comma list) |
| `--tag` | `ai, fintech, quant, bigtech, consumer, devtools, data, robotics, security, health, saas, enterprise, defense` |
| `--company` / `--exclude` | company keys, comma list (`--list-companies` to see them) |
| `--loc` | regex on location — `"new york\|remote"` |
| `--query` | regex on title — `"backend\|infra"` |
| `--since N` | posted in the last N days |
| `--new` | only postings unseen on a prior run |
| `--all-levels` | turn OFF the intern/new-grad restriction (search senior roles too) |

Output: pretty table by default, or `--json`, `--markdown` (for posting a roundup), `--csv out.csv`.

## A browsable page

```bash
python3 jobradar.py --html board.html && open board.html
```

Writes a self-contained page — searchable, filterable by tag, sortable, roles from the last 7 days
highlighted. No server, no dependencies; the results are embedded straight into the file.

It is a **snapshot of that sweep**, and the page says so at the top. Re-run the same command to
overwrite it with whatever is open at that moment, then reload the browser. Anyone you send the
file to sees the results from the sweep that produced it, frozen — they need to run it themselves
(or you re-send it) to get current postings.

By default every result is filtered to early-career titles, so `--role pm` means *early-career PM roles*. Add `--all-levels` for the full board.

## Adding a company

Open `companies.json`, copy a line, swap the token:

```json
{"key": "acme", "name": "Acme", "provider": "ashby", "token": "acme", "tags": ["ai"]}
```

To find the token, open the company's careers page and look at where the listings load from:

| You see | provider | token |
|---|---|---|
| `boards.greenhouse.io/foo` | `greenhouse` | `foo` |
| `jobs.lever.co/foo` | `lever` | `foo` |
| `jobs.ashbyhq.com/foo` | `ashby` | `foo` |
| `jobs.smartrecruiters.com/Foo` | `smartrecruiters` | `Foo` |
| `foo.wd5.myworkdayjobs.com/Bar` | `workday` | needs `host`, `tenant`, `site` — copy the NVIDIA entry |

Verify it in one line before adding:

```bash
curl -s https://api.ashbyhq.com/posting-api/job-board/acme | head -c 200
```

## Known gaps

Google, Apple, Microsoft, and Meta gate their job APIs behind CSRF tokens or browser checks, so they are not in the registry — everything else on this list is a plain public JSON endpoint. Amazon, NVIDIA, Salesforce, Netflix, and ByteDance all work.

## Be polite

Full sweep is ~150 HTTP requests. Every 10–15 minutes is fine and nobody will care. Every 10 seconds will get you rate-limited and is pointless — boards do not update that fast.
