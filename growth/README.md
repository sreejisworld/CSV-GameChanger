# Growth agents

Two agents that share one brain: a JSON state store on disk, so
work carries from one morning to the next.

```
growth/
  core/      store.py (durable state)  scoring.py (ranking)  brief.py
  business/  config.yaml  seed.py  agent.py  content.py
  movie/     config.yaml  festivals.yaml  agent.py
  state/     business.json  movie.json      <- gitignored
  briefs/    YYYY-MM-DD.md                  <- gitignored
  daily_brief.py
```

## How the pieces fit

Three cloud tasks already run before dawn and do research:

| Time (PT) | Task | Output |
|---|---|---|
| 4:55 | Evolv Beta Prospects | 5 SD-LA companies + outreach drafts |
| 5:55 | Morning Job Hunt | 5 matching roles + cover note |

Those are **scouts**. They have no memory, so what they find is
lost unless it is written down. This layer is the **commander**:
it remembers, scores, and tells you what to do today.

Python decides what is deterministic (ranking, rotation, decay,
deadlines). The morning agent run does what needs judgment
(research, writing, verification). Never the other way round.

## Daily use

```powershell
python -m streamlit run growth/dashboard.py --server.port 8513
```

That is the page: read the ranked work, log with buttons, queue a
freeform note for tomorrow. See OPERATING.md for the daily loop.

Underneath it:

```powershell
python growth/daily_brief.py collect   # everything as JSON
python growth/daily_brief.py render    # write today's brief
```

### Business

```powershell
python growth/business/agent.py brief
python growth/business/agent.py find "Crinetics"
python growth/business/agent.py add "Acme Bio" --region "san diego" --size startup
python growth/business/agent.py signal "Acme Bio" fda_483 --source fda.gov
python growth/business/agent.py enrich "Acme Bio" --stage clinical
python growth/business/agent.py touch "Eve Kwan" linkedin_dm --summary "intro"
python growth/business/agent.py stage "Acme Bio" proposal --value 85000 --due 2027-01-15
python growth/business/agent.py pipeline
```

Signals decay: full value for 14 days, nothing after 90. An
account touched in the last 4 days drops 40 points, so the agent
will not have you chase the same person twice in a week.

### Film

```powershell
python growth/movie/agent.py brief
python growth/movie/agent.py film "Bring out the Colors in You" --released 2026-12-07
python growth/movie/agent.py verify runway_aiff --deadline 2027-04-05
python growth/movie/agent.py submit runway_aiff "Bring out the Colors in You"
python growth/movie/agent.py result runway_aiff selected
python growth/movie/agent.py pitch openart --stage contacted --note "asked about paid work"
python growth/movie/agent.py revenue "Brand X spot" 35000 brand_commercial
```

## The honesty rules baked in

- A festival deadline from an aggregator is marked
  `verified: false` and the brief shouts about it. Ten of the
  sixteen entries came from search results on 2026-12-08, not from
  the festivals' own pages. Verify before paying a fee.
- Nothing is ever sent on your behalf. Every message is a draft.
- Scoring is arithmetic, not model output, so two runs on the same
  state rank the same work in the same order.
