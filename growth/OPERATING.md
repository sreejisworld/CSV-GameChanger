# The daily loop

Read this once. After that the whole thing takes 15 minutes a day.

## What runs, and when

Three jobs, all before you wake up. Times are Pacific.

| Time | Job | Where it runs | What lands |
|---|---|---|---|
| 4:55 | Evolv Beta Prospects | cloud | Email: 5 new SD-LA companies + outreach drafts |
| 5:55 | Morning Job Hunt | cloud | Email: 5 roles + recruiter replies owed + cover note |
| 6:07 | Morning Growth Brief | your laptop | Email + a file: the whole picture, ranked |

The first two are scouts. They go out, find things, and report. They
have no memory. The third is the one that remembers: it reads the
stored state, ranks everything against your 2027 targets, plans your
ten LinkedIn posts, and tells you the three things to actually do.

The 6:07 job runs on your machine, so it only fires if the laptop is
awake and Claude is open. If it was asleep, it runs when you next
open the app. The two cloud jobs run regardless.

## The dashboard

One page that shows everything and lets you log without typing a
command. Start it:

```powershell
python -m streamlit run growth/dashboard.py --server.port 8513
```

Then open http://localhost:8513. Six tabs:

| Tab | What it is for |
|---|---|
| Today | The ranked list, with Touched / Replied / Not a fit on each |
| Pipeline | Every live deal, and a form to move one |
| Accounts | All 367, searchable, plus add a buying signal |
| LinkedIn | Today's ten briefs, log each one as you post it |
| Film | Deadlines, submissions, revenue |
| Log | The freeform box, same as replying to the email |

Buttons write to disk the moment you click. The Log box queues a
note that tomorrow's 6am run reads and turns into state.

The one thing to understand: pressing **Touched** drops that
account 40 points, so it leaves the top of the list and comes back
in about two weeks. That is the point. If you never press it, the
same five companies sit there forever.

## Every morning: check one place

Your inbox. Open **"Morning Brief - <date>"**. That is the only one
you have to read. The other two emails are its raw material, there
if you want to check its work.

The brief is also saved on disk at:

```
growth\briefs\2026-12-08.md
```

Read it top to bottom once. It is ordered deliberately:

1. **Do these three today** - named person, named company, named
   action. If you only have ten minutes, this is the ten minutes.
2. **Overdue follow-ups** - things you said you would do and have not.
3. **Hot** - companies with a live, dated, sourced reason to call.
4. **In territory, no signal** - your warm LinkedIn network in SoCal.
5. **Open pipeline** - every live deal and its next step.
6. **Ten LinkedIn posts** - written, ready to paste.
7. **Film** - deadlines, which are verified, buyers to move.

## How you log back

This is the part that makes tomorrow smarter than today. Pick
whichever is least friction for you. All three work.

### Option 1: the dashboard Log tab, or reply to the email

Hit reply on the morning brief and write plain English. No format.

```
Called Eve Kwan at Crinetics, booked Thursday 2pm.
DMd Setara, no reply yet.
Posted 3 of the LinkedIn posts, the CSA one got 40 comments.
Submitted Colors to Chroma Awards.
Beren is a dead end, their QA is outsourced to a CRO.
```

Tomorrow's 6:07 run reads your reply and writes all of it into
state before it does anything else. Crinetics moves to a booked
call, Setara gets a touch logged so it stops nagging you, the
submission is recorded, Beren is marked lost and drops out.

### Option 2: tell me in chat

Open this project and say the same thing in plain English. I will
run the commands. Good when you want to think something through
rather than just record it.

### Option 3: run the commands yourself

Precise, and useful when you want to set a specific due date.

```powershell
python growth/business/agent.py touch "Eve Kwan" call --summary "booked Thu 2pm" --outcome call_booked
python growth/business/agent.py stage "Crinetics" conversation --service csa_transformation --value 90000 --next "send scope" --due 2026-12-15
python growth/business/agent.py signal "Acme Bio" fda_483 --source "https://fda.gov/..."
python growth/business/agent.py stage "Beren Therapeutics" lost
python growth/movie/agent.py submit chroma_awards "Bring out the Colors in You"
python growth/movie/agent.py revenue "Brand X spot" 35000 brand_commercial
```

## What happens if you log nothing

The brief still arrives, but it degrades. It will keep showing you
the same companies, because nothing told it you already called. The
value compounds only if you close the loop. Thirty seconds on a
reply email is enough.

## The weekly check, Monday

```powershell
python growth/business/agent.py pipeline
```

Shows every stage, the weighted forecast, and the gap to the 2027
target. This is the number that matters. If the forecast is not
moving week over week, the problem is upstream of the agents.

## When something looks wrong

A cloud job that says "succeeded" has not necessarily delivered.
Check the inbox, not the status. If an email did not arrive, tell
me and I will read the run log and find out why.

If the brief recommends something that makes no sense, the fix is
almost always in a config file, not the code:

- `growth/business/config.yaml` - targets, territory, services,
  prices, signal sources, guardrails, cadence
- `growth/movie/config.yaml` - revenue lines, buyer list, strategy
- `growth/movie/festivals.yaml` - the festival calendar

Edit them. The agents read them fresh every morning.
