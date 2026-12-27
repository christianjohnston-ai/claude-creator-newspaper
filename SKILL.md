---
name: creator-newspaper
description: Use when the person says "make my newspaper", "morning paper", "my paper", "what did my creators post", "set up my newspaper", "add a creator to my newspaper", "what are the top 10 posts I should film today", "what should I film", "what is crowded in my niche", or asks for a digest of the new reels from the Instagram or TikTok creators they follow. Pulls each creator's new public reels through Apify (cost shown and capped by a monthly limit before every run), downloads and transcribes each video on this computer, pulls frames and a contact sheet that Claude looks at, measures each reel at 3 days against that creator's median views, adds the industry news of the last 48 hours, marks topics that are already crowded, and prints one offline HTML newspaper per edition with nothing repeated between editions. Then answers questions from everything it saved. First run interviews the person and sets everything up.
---

# Creator Newspaper

Every night: pull the new reels from the creators the person follows, watch them (transcript,
frames, contact sheet), and measure how each one did against that creator's usual numbers. In
the morning: Claude reads it all and writes one newspaper the person reads instead of scrolling.

The scripts do the counting and the files. Claude does the reading and the writing. Never type a
number into the paper by hand: every number comes from the saved data, and `render.py` refuses to
print a paper whose numbers or quotes do not match it.

## Where everything lives

All paths are relative to this skill folder (the folder holding this SKILL.md), called HOME below.
Run every script from HOME: `cd <HOME> && python3 scripts/<name>.py`.

| Path | What it is |
|---|---|
| `config.json` | the person's niche, creators, budget and prices (from `config.example.json`) |
| `.env` | `APIFY_TOKEN=...`, chmod 600. Never print it, never `cat` it, never commit it |
| `data/` | `reels.json`, `readings.json` (every reading with its time), `labels.json` (frozen labels), `history.json`, `spend.json`, `state.json` |
| `runs/<date>/` | one fetch: `raw/` actor output, `videos/`, `watch/<reel>/` (transcript, frames, contact sheet), `measure.json`, `editorial.json` |
| `editions/<date>.html` | the printed papers |
| `ideas/<date>.md` | the "what should I film" answers |

## First run: set up (when there is no config.json or no .env)

Go one step at a time. The person may not be technical: say exactly what to click or paste, and
wait for them to say it worked before the next step. Plain words, no long dashes.

### 1. Play fair (say this, ask them to confirm they read it)
- This reads PUBLIC posts only, through Apify (apify.com), a service that collects public web data.
  Follow each platform's terms. The paper is for their own reading: do not repost or share other
  creators' videos.
- Apify costs money after its free monthly credit. Before every pull the skill estimates the cost
  and stops if it would pass the monthly limit they choose. Apify also stops each run at that limit.
- Their API token stays in one private file on their computer. Claude never prints it, never puts it
  in a URL and never writes it anywhere else.

### 2. Interview (one question at a time, then a short summary to confirm)
1. Their niche, and what they want to learn from these videos (hooks, formats, topics, editing).
2. Platforms: Instagram, TikTok, or both.
3. Monthly Apify limit. First check today's prices on the actors' own pages,
   https://apify.com/apify/instagram-reel-scraper and https://apify.com/clockworks/tiktok-scraper
   (Pricing). If a price changed, update `prices_usd` and `checked_on` in config.json. Then write the
   limit into config.json and run `python3 scripts/fetch.py --budget` and show them the math: how many
   reel readings that buys a month, and about how many creators it covers. Each reel is read twice
   (when new, then at 3 days), and a new creator's last 30 reels are read once as the baseline.
4. Which creators, within that number (handles, or profile links; `@` is fine). Aim for 15 to 25 who are winning in the
   niche right now. If they gave fewer, search the web for more, show each with a link and one line on why, and add only
   the ones they pick.
5. Industry news: 3 to 6 search words for their niche (product names, companies, the topic), into `news.topics`. News is
   free and does not touch the Apify budget.
6. How far back the first paper goes (suggest 3 days): `first_window_days`.
7. Confirm where the skill lives: `~/.claude/skills/creator-newspaper` works in every project;
   `.claude/skills/creator-newspaper` inside one project works only there. Their data stays beside it.
Copy `config.example.json` to `config.json`, fill it in, and show it to them. Test: they say it is right.

### 3. The Apify token
1. They make a free account at apify.com (the free plan needs no card), open Apify Console >
   Settings > API & Integrations, copy the token, paste it into a new plain text file, and save it.
   Tell them NOT to paste the token into the chat. Ask only for the file's path.
2. Tell them the original file will be deleted after the copy is checked, then run:
   `python3 scripts/check_token.py import "<path>" --delete-original`
   It writes `.env` (chmod 600), compares the copy by SHA-256 without showing it, and deletes the original.
3. `python3 scripts/check_token.py verify` prints only the Apify username, plan and this month's usage.
If the person pastes a token into the chat anyway: do not repeat it, tell them to make a new token in
Apify Console (and delete the pasted one there), and start this step again.

### 4. Tools (check first, explain each install before running it)
1. `python3 --version`: 3.9 or newer (the one that comes with macOS is fine).
2. `ffmpeg -version`. Missing on a Mac: `brew install ffmpeg` (Homebrew from brew.sh if needed).
3. Speech to text, in a private Python environment inside HOME so nothing else on the computer changes:
   - Apple Silicon Mac (`uname -m` says arm64): `python3 -m venv .venv && .venv/bin/pip install mlx-whisper`
   - anything else: `python3 -m venv .venv && .venv/bin/pip install faster-whisper`
   The first transcription downloads the speech model (about 1.6 GB for mlx-whisper's default
   whisper-large-v3-turbo; faster-whisper's default "small" is about 500 MB). Say so before it starts.
4. `python3 scripts/watch.py --check` must name the engine.
5. Test clip (Mac): `say -o /tmp/np_test.aiff "This is a test of my morning newspaper"` then
   `ffmpeg -y -i /tmp/np_test.aiff -ar 16000 -ac 1 /tmp/np_test.wav` then
   `.venv/bin/python scripts/transcribe_one.py /tmp/np_test.wav /tmp/np_test.json` and show the text.
   Elsewhere, skip the clip; the first real reel is the test.

### 5. First pull
`python3 scripts/fetch.py --dry-run` shows every request and the estimate. Show the estimate, get
their OK, then make the first paper with the steps below.

## Make the newspaper ("make my newspaper", "morning paper")

1. **Fetch.** `python3 scripts/fetch.py --if-older-than 6`. If the night shift already ran, this skips
   (no charge). Otherwise it plans the calls, prints the estimate, refuses if the month's limit would
   be passed (exit code 3: tell them the numbers and the three ways forward), runs, and prints a table
   and the real cost. Problems print as `PROBLEM:` lines; tell the person about each in plain words.
2. **Watch.** `python3 scripts/watch.py` downloads each new video right away (scraper links expire),
   transcribes it, pulls frames (every 0.5 s in the first 3 s, then about every 2 s, plus scene
   changes) and makes one contact sheet per reel.
3. **Measure.** `python3 scripts/measure.py` labels every reel that has its 3-day reading and prints
   each label with the median it was compared with and how many reels that came from.
4. **News.** `python3 scripts/news.py` collects the last 48 hours of stories on `news.topics` (free). Then use web search
   for what people in the niche are posting on X in the same two days: search each topic with `site:x.com`, open what you
   find, and keep a post only if you can read it and its date. X has no free feed, so say so if nothing opened.
5. **Brief.** `python3 scripts/brief.py` lists every reel in the coming edition with its numbers, label,
   transcript start and the paths of its contact sheet, tile map and hook frame, and writes
   `runs/<run>/editorial_template.json`.
6. **Look and read.** Open every contact sheet with the Read tool (it is an image) and read its tile
   map (`contact_sheet.txt`: which tile is which second). For each Breakout also open the hook frame
   at full size. Read the transcripts (`brief.py --full` prints them whole).
7. **Write** `runs/<run>/editorial.json` from the template. Rules:
   - `headline` and `lead_story`: the most important thing that happened in their niche since the
     last paper, and why it matters for what they want to learn. Blank lines split paragraphs.
     `lead_reel_keys` lists the reels the story is about.
   - `industry_news`: the 3 to 6 stories this niche should talk about today, biggest first. Skip listicles, stock news and
     anything that would not make a video. Each has `headline`, `what_happened` (1 or 2 plain sentences), `why_film` (the
     angle for this person's audience) and `covered_by` (keys of saved reels that already talk about it, `[]` when none:
     check, it is the most useful line in the paper). From the feed: add its `news_id`. Found by web search or on X:
     leave `news_id` out and add `source_name`, `source_url`, `published_at` (YYYY-MM-DD) and `source_quote`, one
     sentence copied from the page that backs the story. If nothing matters today, leave the list empty and say why in
     `news_skipped`.
   - `breakouts`: one per Breakout key. `hook_quote` is the first spoken words, copied word for word
     from the transcript (the template pre-fills its first 14 words; trim, never reword).
     `why_it_worked`: 1 to 3 sentences on the mechanism you can see or hear (the opening picture, the
     claim in the first second, the pattern break, the payoff), never "great content" or "high energy".
   - `themes`: ideas two or more creators landed on. Each has `name`, `summary`, `reel_keys` (from two
     or more creators) and `angles` (one line per reel on how that creator's angle differs). A theme with 3 or more creators
     is printed as already crowded, so put every reel on that idea in its `reel_keys`. Set
     `"returning": true` only when an earlier edition had a theme with the same name. With one
     creator, or no shared idea, leave `themes` empty: the paper says so.
   - `reel_notes`: for every watched new reel, at least `hook` (first words and first picture) and
     `format` (talking head, screen recording, green screen, skit, slides, b-roll voiceover). Add
     `on_screen_text`, `visuals` (animations, screens, apps shown) and `cta` when present. Only write
     what is in the frames or the transcript.
   - `since_last`: optional lines about earlier stories (a theme that came back). Label arrivals for
     earlier reels are printed by the script itself.
   - Numbers: copy them from the brief. Anything you cannot trace to a reading, label, transcript or
     caption will be refused. No long dashes anywhere (use commas, periods or hyphens).
8. **Check, then print.** `python3 scripts/render.py --check` lists every problem; fix them in
   editorial.json and check again. Then `python3 scripts/render.py` prints `editions/<date>.html`.
9. **Tell them** the file path first, then 2 or 3 lines: the headline, how many new reels, any
   Breakouts, and the Apify cost of the runs in this edition. On a Mac, `open "<path>"` opens it.

The first time, ask what they would change about the paper and adjust the writing until they like it.

## Answer questions from the paper ("what are the top 10 posts that I should film today, and why?")

1. If the newest edition is not from today, say so and offer to make today's paper first. Answer from what is saved if
   they would rather not wait.
2. `python3 scripts/ask.py` prints everything saved in one read: the news and who covered it, the crowded topics, every
   recent reel with how it did against its creator's usual, and ideas already suggested. `--days 30` goes further back;
   `--reel KEY` prints one reel in full. Read the full transcript of every reel you lean on.
3. Rank ideas by, in this order: proof (a reel that beat its creator's usual on the same idea), timing (news from the last
   48 hours that few or none of their creators have covered), room (not a crowded topic, or a crowded one with an angle
   nobody took), and fit with their niche. An idea with no proof and no news behind it does not make the list. If fewer
   than 10 pass, give fewer and say so.
4. For each idea: a title, the first line they say on camera, the proof (link and numbers from `ask.py`, or the news
   source), why today, and the angle nobody has taken. Numbers are copied, never estimated. Never promise views.
5. Save it to the `ideas/<date>.md` path `ask.py` prints, one `## ` heading per idea, and give them the path.

Any other question ("what hooks are working", "who covered this first") works the same way: run `ask.py`, answer from it,
and link the reel or source behind each claim.

## Add or remove a creator
Edit `creators` in config.json. A new creator gets its 30-reel baseline on the next fetch (the
estimate shows the cost first). Removing a creator keeps its saved data; it just stops being pulled.

## When something breaks
| What they see | What it means | What to do |
|---|---|---|
| `Apify did not accept your token` (HTTP 401) | token mistyped, revoked or expired | new token in Apify Console, then setup step 3 again |
| `Apify got a request with no token` (HTTP 401/402) | `.env` missing or has no APIFY_TOKEN | setup step 3 |
| `cannot pay for this run` (HTTP 402) | the Apify account is out of monthly credit | wait for the new month, or a paid Apify plan |
| `NOT RUNNING: this run would cost about $X` (exit 3) | the monthly limit in config.json would be passed | raise `budget.monthly_limit_usd`, remove creators, or lower `max_new_per_creator_per_run` |
| `PROBLEM: ... no reels came back` | account private, renamed, no new reels, or the scraper was blocked | check the handle on the platform; try again next night |
| reels saved but numbers or captions empty | the actor changed its output fields | open `runs/<run>/raw/*.json`, compare with the actor's page on apify.com, update `norm_instagram` / `norm_tiktok` in `scripts/fetch.py` |
| `could not download the video` | the video link expired or was removed | the 3-day re-read brings a fresh link; `watch.py` tries again then |
| `no speech-to-text tool installed` | `.venv` missing or the package not installed | setup step 4.3 |
| `NOT PRINTED. editorial.json has N problem(s)` | a number, quote or entry does not match the data | fix each listed line, run `render.py --check` again |

## Run it every morning by itself (only if the person asks)
On a Mac there are two ways. Make one paper together first, so they know what it looks like and what it costs.
- `python3 scripts/schedule.py install --at 04:30 --write`: the paper is printed and open when they wake up. After the
  collecting steps it starts Claude Code in the background on their own Claude plan, so it uses some of their plan's
  limit every night. In that run Claude can use this skill's scripts, read files, search the web and write inside
  this folder only.
- without `--write`: it runs fetch, watch, measure and news each night, and "make my newspaper" in the morning finds
  the work done and only writes and prints.
Both keep a log in `logs/nightly.log` and stay inside the monthly Apify limit. The Mac has to be on; if it is asleep at that time, macOS
runs the job when it wakes. Check it: `python3 scripts/schedule.py status`. Turn it off:
`python3 scripts/schedule.py remove`. Show them the off command when you set it up.

## Never
- Print, echo, `cat` or log the token, or put it in a URL. Scripts send it only as an
  `Authorization: Bearer` header, and only to api.apify.com.
- Invent a number, a quote, a transcript or a reel. If a step failed, the paper says so.
- Run a paid pull without the estimate on screen, or work around the monthly limit.
