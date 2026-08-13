# Coverage & latency

Every board jobradar watches, and an honest answer to "will I see a role the second it drops."
Numbers are from a real sweep on **12 Aug 2026**: 112 boards, 16,243 roles fetched, **252 early-career
roles found, 19 seconds**.

## Will I see it the second it drops?

**No — and no tool can promise that.** Here is the measured reality.

### The data is live, not a nightly mirror

jobradar calls the same JSON endpoints the companies' own careers pages call. Measured cache headers:

| Provider | Cache header | Lag behind the careers page |
|---|---|---|
| Greenhouse | `max-age=0, private, must-revalidate` | none — live read |
| Lever | none sent | none — live read |
| Ashby | `public, max-age=60, stale-while-revalidate=60` | up to ~2 min |
| SmartRecruiters / Workday / Eightfold / Amazon | varies | seconds to ~1 min |

There is no stale-database problem. When you fetch, you see what the site sees.

### Your real latency is your polling interval

`--watch 600` means worst case 10 minutes, average 5. Tighter is fine on a narrow list:

    python3 jobradar.py --watch 120 --new --company notion,stripe,figma,ramp --webhook <url>

A full 112-board sweep every 2 minutes is ~150 requests per cycle and will get you rate-limited.
Narrow the company list when you shorten the interval.

### Four things that will still beat you to it

1. **Recruiters share links before the req is public.** A role posted in a Discord or newsletter
   hours before it hits the board is invisible to any scraper.
2. **Google, Apple, Microsoft, and Meta are not covered.** Their job APIs sit behind CSRF tokens and
   browser checks. Excluded deliberately rather than faked with a scraper that breaks silently.
3. **Three boards are fetched newest-first, not exhaustively** (see caps below).
4. **Oddly-titled roles slip the filter.** It matches *intern*, *co-op*, *new grad*, *early career*,
   *university grad*, *campus*, *entry level*, `Summer/Winter/Fall 20XX`. Something like
   "Analyst Program, Cohort 12" will not match. Check a specific company with
   `--all-levels --company <key>`.

### What it does guarantee

Every public posting on the 112 boards below, seen within your polling interval, deduplicated so you
are told exactly once, with a direct application link.

## Pagination caps — the honest footnotes

Most boards return their entire listing in one request, so coverage is complete. Three do not:

| Board | Cap | Why it is still fine |
|---|---|---|
| Amazon | 600 most recent of ~10,000 | sorted `recent`, so anything newly posted is on page 1 |
| Netflix (Eightfold) | 300 most recent of 488 | API ignores page sizes above 10; sorted newest-first |
| NVIDIA, Salesforce (Workday) | early-career only | Workday caps pages at 20 rows and hides `total` after page 1. Instead of paging 2,000 roles, jobradar applies the board's own `workerSubType` facet (Intern / New College Graduate), discovered at runtime. `--all-levels` does **not** expand these two boards. |

## The 112 boards

"Roles fetched" is what the sweep pulled; "early-career now" is what the default filter surfaced on
12 Aug 2026. A dash means no intern/new-grad roles open right now — the board is still swept every run.

### Big tech (4)

| Company | `--company` key | Board | Roles fetched | Early-career now |
|---|---|---|---|---|
| Amazon | `amazon` | amazon.jobs | 600 | 3 |
| Netflix | `netflix` | explore.jobs.netflix.net | 300 | 2 |
| NVIDIA | `nvidia` | nvidia.wd5.myworkdayjobs.com | 81 | 9 |
| Salesforce | `salesforce` | salesforce.wd12.myworkdayjobs.com | 14 | 13 |

### AI labs & AI-native (28)

| Company | `--company` key | Board | Roles fetched | Early-career now |
|---|---|---|---|---|
| OpenAI | `openai` | jobs.ashbyhq.com/openai | 728 | — |
| Anthropic | `anthropic` | boards.greenhouse.io/anthropic | 413 | — |
| Harvey | `harvey` | jobs.ashbyhq.com/harvey | 385 | — |
| ElevenLabs | `elevenlabs` | jobs.ashbyhq.com/elevenlabs | 250 | — |
| xAI | `xai` | boards.greenhouse.io/xai | 215 | 1 |
| Scale AI | `scaleai` | boards.greenhouse.io/scaleai | 212 | 2 |
| Sierra | `sierra` | jobs.ashbyhq.com/Sierra | 189 | — |
| Cohere | `cohere` | jobs.ashbyhq.com/cohere | 147 | 3 |
| Decagon | `decagon` | jobs.ashbyhq.com/decagon | 129 | — |
| Cursor (Anysphere) | `cursor` | jobs.ashbyhq.com/cursor | 114 | — |
| Glean | `glean` | boards.greenhouse.io/gleanwork | 108 | — |
| LangChain | `langchain` | jobs.ashbyhq.com/langchain | 106 | 2 |
| Perplexity | `perplexity` | jobs.ashbyhq.com/perplexity | 98 | 4 |
| Cresta | `cresta` | boards.greenhouse.io/cresta | 96 | 6 |
| Cognition | `cognition` | jobs.ashbyhq.com/cognition | 84 | — |
| Baseten | `baseten` | jobs.ashbyhq.com/baseten | 70 | — |
| Lovable | `lovable` | jobs.ashbyhq.com/lovable | 69 | — |
| Abridge | `abridge` | jobs.ashbyhq.com/abridge | 43 | 1 |
| Gamma | `gamma` | jobs.ashbyhq.com/gamma | 33 | — |
| Modal | `modal` | jobs.ashbyhq.com/modal | 31 | 1 |
| Physical Intelligence | `physicalintelligence` | jobs.ashbyhq.com/physicalintelligence | 30 | — |
| Midjourney | `midjourney` | jobs.ashbyhq.com/midjourney | 16 | — |
| insitro | `insitro` | jobs.ashbyhq.com/insitro | 14 | — |
| Pika | `pika` | jobs.ashbyhq.com/pika | 10 | 1 |
| Browserbase | `browserbase` | jobs.ashbyhq.com/browserbase | 8 | 1 |
| World Labs | `worldlabs` | boards.greenhouse.io/worldlabs | 7 | — |
| OpenEvidence | `openevidence` | jobs.ashbyhq.com/openevidence | 7 | — |
| Runway | `runway` | jobs.ashbyhq.com/runway | 4 | — |

### Fintech & crypto (17)

| Company | `--company` key | Board | Roles fetched | Early-career now |
|---|---|---|---|---|
| Stripe | `stripe` | boards.greenhouse.io/stripe | 566 | 3 |
| Toast | `toast` | boards.greenhouse.io/toast | 325 | — |
| Brex | `brex` | boards.greenhouse.io/brex | 284 | — |
| Affirm | `affirm` | boards.greenhouse.io/affirm | 197 | — |
| Coinbase | `coinbase` | boards.greenhouse.io/coinbase | 168 | — |
| Ramp | `ramp` | jobs.ashbyhq.com/ramp | 136 | 1 |
| Robinhood | `robinhood` | boards.greenhouse.io/robinhood | 121 | 2 |
| Plaid | `plaid` | jobs.ashbyhq.com/plaid | 101 | — |
| Gusto | `gusto` | boards.greenhouse.io/gusto | 90 | 1 |
| Carta | `carta` | boards.greenhouse.io/carta | 60 | — |
| SoFi | `sofi` | boards.greenhouse.io/sofi | 59 | — |
| Chime | `chime` | boards.greenhouse.io/chime | 58 | — |
| Mercury | `mercury` | boards.greenhouse.io/mercury | 57 | — |
| Ridgeline | `ridgeline` | boards.greenhouse.io/ridgeline | 39 | — |
| Betterment | `betterment` | boards.greenhouse.io/betterment | 32 | — |
| Wealthfront | `wealthfront` | jobs.lever.co/wealthfront | 20 | — |
| Persona | `persona` | jobs.ashbyhq.com/persona | 18 | — |

### Quant & trading (4)

| Company | `--company` key | Board | Roles fetched | Early-career now |
|---|---|---|---|---|
| Jane Street | `janestreet` | boards.greenhouse.io/janestreet | 232 | — |
| Point72 | `point72` | boards.greenhouse.io/point72 | 232 | 16 |
| IMC Trading | `imc` | boards.greenhouse.io/imc | 165 | 18 |
| DRW | `drw` | boards.greenhouse.io/drweng | 164 | 21 |

### Data & dev tools (26)

| Company | `--company` key | Board | Roles fetched | Early-career now |
|---|---|---|---|---|
| Databricks | `databricks` | boards.greenhouse.io/databricks | 802 | 3 |
| Datadog | `datadog` | boards.greenhouse.io/datadog | 438 | — |
| Snowflake | `snowflake` | jobs.ashbyhq.com/snowflake | 385 | 9 |
| Cloudflare | `cloudflare` | boards.greenhouse.io/cloudflare | 302 | 10 |
| Elastic | `elastic` | boards.greenhouse.io/elastic | 255 | — |
| Fivetran | `fivetran` | boards.greenhouse.io/fivetran | 207 | — |
| GitLab | `gitlab` | boards.greenhouse.io/gitlab | 196 | — |
| ClickHouse | `clickhouse` | boards.greenhouse.io/clickhouse | 176 | — |
| Postman | `postman` | boards.greenhouse.io/postman | 105 | 1 |
| Vercel | `vercel` | boards.greenhouse.io/vercel | 83 | — |
| Replit | `replit` | jobs.ashbyhq.com/replit | 76 | — |
| Sigma Computing | `sigma` | boards.greenhouse.io/sigmacomputing | 67 | 1 |
| Supabase | `supabase` | jobs.ashbyhq.com/supabase | 56 | — |
| Sentry | `sentry` | jobs.ashbyhq.com/sentry | 46 | 2 |
| LaunchDarkly | `launchdarkly` | boards.greenhouse.io/launchdarkly | 44 | — |
| n8n | `n8n` | jobs.ashbyhq.com/n8n | 42 | — |
| Linear | `linear` | jobs.ashbyhq.com/Linear | 31 | — |
| Amplitude | `amplitude` | boards.greenhouse.io/amplitude | 31 | — |
| Confluent | `confluent` | jobs.ashbyhq.com/confluent | 30 | — |
| Hex | `hex` | jobs.ashbyhq.com/hex | 30 | — |
| Cockroach Labs | `cockroachlabs` | boards.greenhouse.io/cockroachlabs | 29 | — |
| Astronomer | `astronomer` | jobs.ashbyhq.com/astronomer | 25 | — |
| Redis | `redis` | jobs.ashbyhq.com/redis | 21 | — |
| Warp | `warp` | jobs.ashbyhq.com/warp | 15 | — |
| PlanetScale | `planetscale` | boards.greenhouse.io/planetscale | 9 | — |
| Neon | `neon` | jobs.ashbyhq.com/neon | 6 | — |

### Consumer & social (12)

| Company | `--company` key | Board | Roles fetched | Early-career now |
|---|---|---|---|---|
| Roblox | `roblox` | boards.greenhouse.io/roblox | 222 | 2 |
| Pinterest | `pinterest` | boards.greenhouse.io/pinterest | 215 | — |
| Airbnb | `airbnb` | boards.greenhouse.io/airbnb | 178 | — |
| Lyft | `lyft` | boards.greenhouse.io/lyft | 169 | — |
| Reddit | `reddit` | boards.greenhouse.io/reddit | 154 | — |
| Notion | `notion` | jobs.ashbyhq.com/notion | 127 | 3 |
| Instacart | `instacart` | boards.greenhouse.io/instacart | 115 | — |
| Duolingo | `duolingo` | boards.greenhouse.io/duolingo | 67 | — |
| Peloton | `peloton` | boards.greenhouse.io/peloton | 55 | — |
| Discord | `discord` | boards.greenhouse.io/discord | 50 | 1 |
| Strava | `strava` | jobs.ashbyhq.com/strava | 23 | — |
| Substack | `substack` | jobs.ashbyhq.com/substack | 13 | — |

### Robotics, AV & defense (8)

| Company | `--company` key | Board | Roles fetched | Early-career now |
|---|---|---|---|---|
| Shield AI | `shieldai` | jobs.lever.co/shieldai | 437 | 1 |
| Waymo | `waymo` | boards.greenhouse.io/waymo | 390 | 1 |
| Palantir | `palantir` | jobs.lever.co/palantir | 309 | 72 |
| Zoox | `zoox` | jobs.lever.co/zoox | 240 | — |
| Figure | `figureai` | boards.greenhouse.io/figureai | 125 | 8 |
| Skydio | `skydio` | jobs.ashbyhq.com/skydio | 113 | 5 |
| Nuro | `nuro` | boards.greenhouse.io/nuro | 107 | 2 |
| 1X | `1x` | jobs.ashbyhq.com/1x | 83 | 2 |

### Enterprise, SaaS & security (13)

| Company | `--company` key | Board | Roles fetched | Early-career now |
|---|---|---|---|---|
| Verkada | `verkada` | boards.greenhouse.io/verkada | 290 | 2 |
| Samsara | `samsara` | boards.greenhouse.io/samsara | 265 | 6 |
| Canva | `canva` | jobs.smartrecruiters.com/Canva | 247 | 6 |
| Twilio | `twilio` | boards.greenhouse.io/twilio | 164 | — |
| Figma | `figma` | boards.greenhouse.io/figma | 158 | 1 |
| Flexport | `flexport` | boards.greenhouse.io/flexport | 158 | 3 |
| Klaviyo | `klaviyo` | boards.greenhouse.io/klaviyo | 157 | — |
| Asana | `asana` | boards.greenhouse.io/asana | 137 | — |
| Vanta | `vanta` | jobs.ashbyhq.com/vanta | 92 | — |
| Benchling | `benchling` | jobs.ashbyhq.com/benchling | 51 | — |
| Attentive | `attentive` | boards.greenhouse.io/attentive | 39 | — |
| Dropbox | `dropbox` | boards.greenhouse.io/dropbox | 34 | — |
| Airtable | `airtable` | boards.greenhouse.io/airtable | 17 | — |

## Not covered, and why

| Company | Blocker |
|---|---|
| Google | `careers.google.com` API returns 404 to non-browser clients |
| Apple | `jobs.apple.com` search API needs a CSRF token minted by the page |
| Microsoft | `gcsservices.careers.microsoft.com` fails TLS hostname validation outside a browser |
| Meta | metacareers GraphQL needs a session-bound token |

Covering these means driving a headless browser: slow, fragile, silently broken after any redesign.

## Adding a company

Copy a line in `companies.json`, swap the token:

    {"key": "acme", "name": "Acme", "provider": "ashby", "token": "acme", "tags": ["ai"]}

Find the token on the company's careers page by seeing where listings load from —
`boards.greenhouse.io/<token>`, `jobs.lever.co/<token>`, `jobs.ashbyhq.com/<token>`. Verify first:

    curl -s https://api.ashbyhq.com/posting-api/job-board/acme | head -c 200
