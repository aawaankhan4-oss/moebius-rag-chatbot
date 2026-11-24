# RAG Knowledge Agent — Progress Log

A running record of what's been built on this project, session by session. I update this file each time we make meaningful progress — ask me to add to it any time.

---

## Phase 1 — Foundation (late July)

**Goal: get a working retrieval pipeline end to end.**

- Read through the original build plan and set up the project (`Documents\rag-knowledge-agent`), including a Python virtual environment.
- Designed the SQLite schema: `sources` (one row per document), `chunks` (one row per text chunk, with page/timestamp), and an FTS5 full-text search index.
- Built `ingest.py` — extracts text from PDFs (`pdfplumber`), splits it into ~300-word chunks with slight overlap so answers aren't cut off mid-thought.
- Hit a real snag: the first two test PDFs turned out to be **scanned images**, not real text. Installed **Tesseract OCR** and added an automatic fallback — if a page has no extractable text, it gets OCR'd instead.
- Fixed a duplicate-ingestion bug: re-running the ingester used to re-insert PDFs that were already in the database. Now it skips anything already ingested.
- Built `query.py` — keyword search over the chunks using SQLite's FTS5.
- Built a visual **Knowledge Base Inspector** (published as a shareable page) to browse what actually landed in the database, with a live search filter.
- First attempt at answer generation used the **Anthropic API**, but the account had no billing credit. Explained token-based pricing, then explored free alternatives: Google Gemini was blocked in-region, so switched to **Groq** (free, fast, no credit card).
- Built `ask.py` — the core pipeline: search the database → hand the top chunks to the model → get an answer with citations. **First fully working question-answering test.**

---

## Phase 2 — A real interface, and a growing knowledge base (~August 1)

**Goal: something presentable, and easier to keep up to date.**

- Built a full **web chat interface** (`app.py` + `templates/index.html`) — dark-themed, with a live "Sources" panel showing exactly which document excerpts were used for each answer, starter question chips, and a typing indicator.
- You dropped a second document in (`MOEBIUS Company Profile_v1.0.pdf`) — confirmed it needed a manual re-run of the ingester to show up.
- Removed that manual step: built `watcher.py`, a background file watcher that automatically ingests any new PDF the moment it's dropped into the `pdfs/` folder, waiting for the file to finish copying before reading it.

---

## Phase 3 — Making it trustworthy and production-ready (~August 4–5)

**Goal: close the gap between "cool demo" and "something a company could actually rely on."**

- **Live web search fallback.** Added a free **Tavily** search integration — the bot checks your documents first, and only reaches out to the internet if the documents genuinely don't have the answer. Sources are now color-coded: amber for your documents, blue for the web, with clickable links.
- **Login protection.** Added a password gate (hashed, never stored in plain text) so the chatbot and its documents aren't visible to anyone who can reach the server.
- **Smarter search.** Added **hybrid search** — a local, free embeddings model (`sentence-transformers`) runs alongside the existing keyword search, so paraphrased questions ("who are the customers?" vs. the document's actual wording) still find the right chunk. Verified this catches real cases keyword-only search missed.
- **Graceful error handling.** Checked the *actual* exception types Groq and Tavily raise (rather than guessing) and mapped each one — rate limits, invalid keys, service outages — to a plain-English message instead of a raw crash. Added per-user rate limiting (20 questions/minute, 10 login attempts/minute) so one person can't burn through the free-tier quota or brute-force the password.

---

## Phase 4 — Video and audio support (~August 5)

**Goal: extend the knowledge base beyond PDFs.**

- Built video/audio ingestion using **Groq's hosted Whisper model** — reuses the existing Groq key, no new signup. Transcribes speech into timestamped text, then chunks it by time window (~75 seconds), the audio equivalent of the PDF chunker.
- Extended the folder watcher to also monitor a new `videos/` folder — drop a file in, it transcribes and indexes itself automatically.
- **Caught a real production issue live**: Groq had quietly retired the chat model (`llama-3.3-70b-versatile`) since it was first wired up. The graceful error handling from Phase 3 caught it cleanly instead of crashing; queried Groq's live model list, verified a replacement (`openai/gpt-oss-120b`) actually worked, and swapped it in.
- **Chunk overlap for video**, matching the PDF chunker — the last sentence of one chunk carries into the next so context isn't lost at a boundary.
- **Installed ffmpeg** and now extract just the audio track before transcribing. Two wins: it unlocked video formats Groq doesn't accept directly (`.mov`, `.mkv`, `.avi`, `.wmv`, `.flv`), and it shrinks the upload size for long recordings.
- **Clickable, playable citations.** A video source in the Sources panel now includes an inline player that jumps straight to the cited moment — click it, and you can watch/listen to the exact clip the answer came from. Verified the file-serving route requires login and safely blocks path-traversal attempts.

---

## Phase 5 — Word, PowerPoint, and text notes (current)

**Goal: cover the other document types a real company actually has lying around.**

- Built `ingest_docs.py`, covering three more formats via a new `documents/` folder the watcher now also monitors:
  - **Word (`.docx`)** — extracts both paragraph text and **table cell contents** (verified with a real test file: a question about a fact that only existed inside a table cell was answered correctly).
  - **PowerPoint (`.pptx`)** — extracts each slide's text, keeping **real slide numbers** as the citation, the same way PDFs keep real page numbers.
  - **Plain text / Markdown (`.txt`, `.md`)** — read directly, chunked the same way as everything else.
- Word and plain text files don't store page boundaries the way a PDF does, so rather than fabricate a fake page number, citations for those show **"part N"** (their position in the document) — honest about what the format actually supports. PowerPoint citations correctly say **"slide N"**.
- All three formats share the exact same search, hybrid ranking, and citation pipeline as PDFs and videos — no separate code path for the chatbot itself, only for extracting the raw text.

---

## Phase 6 — A second, independent chatbot for a school (current)

**Goal: reuse everything built so far for a completely different audience.**

- Created a **separate, standalone project** — `Documents\school-knowledge-agent` — a full copy of this chatbot adapted for a school. Confirmed beforehand that none of the backend code had anything Moebius-specific hardcoded in it, so the entire pipeline (ingestion, search, error handling, everything) copied over unchanged.
- Reused the same Groq and Tavily API keys (same account, no new signups) and copied the `venv` folder directly instead of reinstalling — skipped re-downloading ~2GB of ML packages.
- Gave it its own identity: new branding ("School Info Assistant," a 🎓 mark), school-relevant starter questions, its own login password and Flask secret key, and its own empty database — completely independent from the original, and able to run at the same time on a different port (`5001` instead of `5000`).
- Tuned the system prompt for the school context: answers in a warmer tone appropriate for students/parents/staff, and — important for trust — when it falls back to a web search, it now explicitly warns that general internet results **may not reflect this specific school's actual policies**. Verified this live: asked about school start times with an empty database, and it correctly caveated the web-sourced answer instead of presenting generic info as fact.
- **Found and fixed a real bug in the process**: asking a question on a completely fresh install (before any file had ever been ingested) crashed with a database error, because the schema was only ever created by the ingestion scripts, not by the web server itself. Fixed in **both** projects — `app.py` now creates the database schema on startup if it doesn't already exist, so a fresh install degrades gracefully (falls back to web search) instead of erroring.
- Verified the whole thing end to end with a real generated school handbook document — auto-ingested by the folder watcher, answered correctly with a "part 1" citation, then cleaned out of the database.

---

## Phase 7 — Cloud storage for the original files (current)

**Goal: stop a large knowledge base from filling up local disk.**

- Split "the knowledge base" into its two real pieces: the **searchable index** (SQLite text + embeddings — stays tiny, tens of MB even at scale) and the **raw source files** (PDFs, and especially videos — genuinely large). Only the second one needed to move.
- Added `cloud_storage.py` — an optional layer using **Backblaze B2** (free 10GB tier, no card required). After a file is fully processed and its chunks are safely committed to the database, the original gets uploaded to the bucket and the local copy deleted — but only *after* the upload actually succeeds, so a failed upload never loses data. Entirely backward compatible: with no B2 credentials configured, every function is a no-op and nothing changes.
- Added a proper database migration (`ALTER TABLE`) for the new `cloud_key` column, since editing `schema.sql` alone doesn't touch a database that already exists.
- Video citations still work the same way — the `/media` route now checks whether a file lives in the cloud and transparently redirects to a short-lived signed URL instead of serving from disk.
- **Found and fixed a real bug**: Backblaze B2 only accepts newer AWS Signature Version 4, but boto3's default presigned-URL signing used the older V2 format, which B2 flatly rejects (401). Fixed by explicitly forcing SigV4 and passing the region parsed out of the endpoint hostname.
- Verified for real, not just in theory: uploaded an actual document and an actual video through the live server, confirmed the local copies were deleted, confirmed the files genuinely exist in the bucket (fetched them back via signed URL), confirmed question-answering still works correctly for cloud-stored sources, and confirmed a video citation's "click to play" link follows all the way through to the real Backblaze host. Cleaned up every test file from both the database and the bucket afterward.
- Applied to both projects — currently configured and tested on the school project; the original project has the code ready but needs its own separate bucket + key to actually enable it (kept deliberately separate so the two knowledge bases don't share storage).

---

## Phase 8 — Website ingestion via sitemap (school project only, current)

**Goal: pull the school's own website into the knowledge base, not just uploaded files.**

- Built `ingest_web.py`: reads a `SITEMAP_URL` from `.env`, resolves it (including a sitemap-of-sitemaps, the common WordPress/Yoast pattern), and crawls every page it lists — same idea as ingesting a folder of documents, except the "files" live on a live website. Since there's no local file for the watcher to notice, this is a script you run by hand (or re-run any time the site changes) rather than something that fires automatically.
- Checked the target site's `robots.txt` first to confirm crawling was actually allowed, and added a small delay between page fetches so the crawl doesn't hammer the site.
- Deliberately excluded a few sitemap sections by default: category and author archive pages (structural listings, no real content) and the news/blog feed (600+ time-sensitive articles — too much noise for a reference chatbot, easy to re-include later).
- **Found and fixed two real extraction bugs**, both only visible once real pages were actually searched, not just fetched:
  - The site's navigation menu wasn't wrapped in a semantic `<nav>` tag the way most sites do it — it was a plain `<ul>`/`<li>` list identified only by a WordPress-style `menu-item` class. The first version of the scraper missed this, so every page's indexed text was dominated by hundreds of repeated menu links, drowning out the actual page content.
  - Some pages (its FAQ answers, especially) render their real content client-side and leave it sitting in an HTML comment as a fallback — invisible to a plain fetch, since that never runs JavaScript. Fixed by specifically parsing HTML-shaped comments back out and including their text.
- **Found a subtler search-quality bug via a real failing question**: asking "How do I apply for Year 1?" fell back to the web even though the exact FAQ answer was sitting in the database — because the answer text itself ("You can apply online...") never repeats words like "Year 1" or "admission"; that context only exists in the page's title. Fixed by prepending each page's title to its own indexed text, so short answer-only pages become self-contained and searchable. Re-crawled and confirmed the same question now answers correctly from the school's own site, with the right page cited.
- Reuses the existing "web" source type end to end — the citation UI already built for the live web-search fallback (clickable title, badge, shown URL) needed zero changes to also handle these now-indexed website pages; only the backend had to learn to say "this source's location is its real URL" instead of a page/slide/part number.
- If cloud storage is configured, each crawled page's extracted text is archived to the bucket as a snapshot (there's no original local file to back up the way there is for a PDF or video, so one is written just long enough to reuse the same upload-then-delete path). Verified on a real 219-page crawl of a live school website: zero fetch errors, every page correctly archived and locally cleaned up, and spot-checked questions answered correctly with accurate citations back to the live pages.

---

## Phase 9 — Fixing how answers actually read (both projects, current)

**Goal: answers should read like a person wrote them, not like copied text.**

- Diagnosed a real usability bug: the model was writing valid Markdown (bold, bullet lists, and — once — a whole citation table), but the chat UI displayed it as literal text, so `**bold**`, table pipes, and dashes showed up as raw symbols. That's what made answers look like a dump of copied text rather than a real response.
- Added a small, safe Markdown renderer to both chat UIs — escapes the raw text first, then turns `**bold**`, `-` bullet lists, and numbered lists into real HTML. Everything else (user input, error messages) stays as plain text, untouched.
- Tightened both system prompts to match what the renderer actually supports: explain the answer in your own words rather than quoting excerpts verbatim, use short paragraphs and bullet lists instead of tables, bold sparingly, and cite sources in one consistent plain-parenthesis style — e.g. `(Page Title, page 3)` or `(gov.uk)` for a web source — after the model tried an unsupported bracket style and a full citation table on a real test question.
- Verified against the live server for both projects with real questions (one grounded in each project's own documents, one that falls back to the web) — clean bullet lists, sparing bold, consistent citations, no more raw Markdown symbols or tables.

---

## Phase 10 — Pulling in moebiussoftware.com itself

**Goal: the company's own public website becomes part of the knowledge base, not just uploaded documents.**

- Ported `ingest_web.py` over from the school-knowledge-agent copy (it didn't exist in this project until now) — same sitemap-crawling approach, adjusted for `moebiussoftware.com`'s own sitemap (`sitemap_index.xml`, found via `robots.txt`).
- `ingest.py` needed two additions it was missing compared to the school copy: a `source_lastmod` column/migration (so a re-crawl can tell an unchanged page from a changed one) and a `delete_source()` function (so a removed or edited page can be cleanly re-ingested).
- **Verified with a real full crawl**: 387 pages checked, 386 successfully ingested (one page had no extractable text — a video embed page with nothing else on it).
- **Found and fixed a citation bug** while verifying: `doc_sources_from()` didn't special-case the "web" source type, so a crawled page's citation showed "page 3" instead of a real clickable link. Fixed to use the page's actual URL as its location, matching the pattern already working on the school project.
- Confirmed with a real question ("What does Moebius Software do?") — correctly cited both the crawled website and an existing PDF in the same answer.

---

## Phase 11 — Its own identity, and a reset password

**Goal: this copy should look and feel like its own thing, not an unbranded leftover.**

- Renamed the chatbot from the generic "Knowledge Assistant" to **"Moebius Prototype Chatbot"** in both `templates/index.html` and `templates/login.html` (title tag and visible heading).
- The original shared password was unknown (stored only as a one-way hash, same as the school project's admin account — genuinely unrecoverable, not just inconvenient). Generated a fresh random password and a new `APP_PASSWORD_HASH`, verified the new password actually logs in before handing it over.

---

## Phase 12 — Investigating the company's own training videos

**Goal: find out whether the site's extensive `/video/` section (100+ training/webinar pages) could be transcribed the same way the school project's videos were.**

- Ported `ingest_site_videos.py` over too, plus the `youtube-transcript-api` dependency — same code, same approach, no changes needed to the logic itself.
- **Ran it and got zero videos found**, across the whole site — surprising, given the obvious video section. Verified the script itself wasn't broken by running the identical code against the school's website instead, where it correctly found and processed 2 self-hosted + 16 YouTube videos — confirming the zero result was specific to this site, not a bug.
- **Found the real cause**: the videos are gated behind a WordPress plugin (**"All-In-One Video Gallery"**) that returns "Sorry, but you do not have permission to view this video" to an anonymous visitor — its own JS references an `aiovg-email-captured` message, suggesting an email-capture gate rather than a full login wall, though this wasn't confirmed by actually testing the unlock flow.
- **Left unresolved, by design**: since this is the company's own gate on its own content, the decision on whether to loosen it (checking the plugin's admin settings, or finding an existing bypass) was left to the account holder rather than attempted from here.

---

## Phase 13 — An independent public domain (Fly.io)

**Goal: a permanent link that doesn't depend on this laptop or its own account credentials.**

- Reused the already-prepared Fly.io tooling from the school project's deployment (same `flyctl` install, same Fly account) rather than setting anything up from scratch.
- Added `Dockerfile`, `.dockerignore`, `fly.toml` (scale-to-zero from the start, having already learned on the school project that "works whenever opened" doesn't need an always-on machine) and the same `app.py` refactor — startup code (`init_db`, `start_watching`) moved to module level so gunicorn picks it up, since gunicorn imports the module directly rather than ever calling `app.run()`.
- Deployed to **`https://moebius-prototype-chatbot.fly.dev`**.
- **Hit the exact same database-corruption bug found on the school project**: restarting the Fly machine right after uploading the real database silently reset it back to an empty placeholder. Same fix applied — never restart after an upload, since SQLite reads the file fresh on every request regardless.
- Verified live, end to end, with a real login and a real question through the actual public URL.

---

## Phase 14 — Permanently removing live web search, and a Moebius-only scope guard

**Goal: by explicit request — the assistant should only ever answer from Moebius's own ingested material, and only ever discuss Moebius and its clients.**

- Removed the entire Tavily integration from `ask.py` (`call_web_search`, `answer_from_web`, `format_web_results`, `web_sources_from`, `WEB_SYSTEM_PROMPT`) — a permanent deletion, not a toggle. `ask_with_sources()` now has exactly one path: search the knowledge base, and say so honestly if nothing in it answers the question.
- **Added a scope guard this project never had** (the school project already had one; this one didn't): a cheap classification pass, run before any retrieval, that declines anything not plausibly about Moebius Software or its clients/industries (corporate service providers, legal/fiduciary firms, accounting/audit practices, financial institutions). Defaults to answering rather than blocking when in doubt.
- Cleaned up `tavily-python` from `requirements.txt`, `TAVILY_API_KEY` from `.env` and Fly's secrets, and the copy in `templates/index.html` that described live web search as a feature.
- **Verified live**, three real questions: an off-topic one ("capital of France") correctly declined, a real Moebius question answered correctly from the knowledge base, and an unrelated creative request ("write me a poem about cats") also correctly declined — all three with `used_web: False`, confirming nothing in the pipeline can reach the web even indirectly. Re-deployed and re-verified on the live Fly site too.

---

## Phase 15 — A real factual-accuracy bug, and the fix that came from it

**Goal: find out why the chatbot answers simple questions — like who owns the company — wrong.**

- **Root-caused a real failure**: asking "who is the owner of Moebius Software?" fell back to a (now-removed) web search and returned a messy answer mixing in an unrelated US company. The actual answer — "Paweł Adam Mandalian, Managing Director & Shareholder" — was sitting in the ingested Company Profile PDF the whole time, but never got retrieved.
- **Diagnosed precisely why**, through direct testing rather than guessing: the PDF's team-bio pages are tables with no blank lines, so each person's entire ~300-word bio (name, title, skills, education, achievements) collapsed into one unsplit chunk — the single relevant phrase ("Shareholder") was diluted by hundreds of unrelated words, and the page itself was almost exactly at the 300-word chunk-size boundary, so no "oversized paragraph" safety net ever triggered either.
- **Iterated through several fix attempts before landing on the real one**: first tried splitting an oversized paragraph by sentence (didn't help — this specific page was *under* the threshold so never qualified as oversized), then tried lowering the target size alone (still didn't help — the block simply has almost no sentence-ending punctuation, since its real structural unit is a "•" bullet, not a period). The fix that actually worked: splitting on bullet markers as well as sentence ends, accumulating by that finer unit and flushing the moment a chunk reaches the target word count, plus a hard word-count fallback so nothing can ever end up unboundedly large regardless of document structure.
- Also raised `TOP_N` (how many chunks get retrieved per question) from 8 to 12, since the knowledge base had grown substantially (387 website pages, several PDFs) and 8 was tight given how much of it is near-duplicate, low-content stub pages.
- **Verified fixed**, live, through the actual public Fly deployment: "Who is the owner of Moebius Software?" now correctly answers "Paweł Adam Mandalian... Managing Director & Shareholder" citing the real PDF page, `used_web: False`.
- This exact chunking bug and its fix were later reused directly on the school project, where the same "answer scattered across many chunks" problem turned up independently (see that project's own progress log, Phase 21).

---

## Current tech stack

| Piece | Tool | Cost |
|---|---|---|
| PDF text extraction | `pdfplumber` + Tesseract OCR (scanned pages) | Free |
| Word / PowerPoint / text extraction | `python-docx`, `python-pptx` | Free |
| Website ingestion via sitemap | `requests` + `beautifulsoup4` | Free |
| Website video ingestion | Self-hosted: Groq Whisper. YouTube: `youtube-transcript-api` — currently blocked on this site by a video-gating plugin (see Phase 12) | Free |
| Video/audio transcription | Groq Whisper (`whisper-large-v3-turbo`) | Free tier |
| Audio extraction | ffmpeg | Free |
| Search | SQLite FTS5 (keyword) + `sentence-transformers` (semantic), combined via reciprocal rank fusion, top 12 chunks per question | Free, runs locally |
| Answer generation | Groq (`openai/gpt-oss-120b`) | Free tier |
| Live web fallback | None — removed by design; the assistant only answers from ingested material, and only about Moebius and its clients | — |
| Web interface | Flask, session-based login (single shared password), rate limiting | — |
| Auto-ingestion | `watchdog` (watches `pdfs/`, `videos/`, and `documents/`) | — |
| Cloud storage for source files (optional) | Backblaze B2 (S3-compatible) — not currently configured for this project | Free tier (10GB) |
| Public deployment | Fly.io, scale-to-zero (`moebius-prototype-chatbot.fly.dev`) | ~free (idle most of the time) |

**Project folder:** `Documents\rag-knowledge-agent`
**To run it locally:** `.\venv\Scripts\python.exe app.py`, then open `http://127.0.0.1:5000`
**Live public link:** `https://moebius-prototype-chatbot.fly.dev`

**Also exists — a school-branded copy:** `Documents\school-knowledge-agent` (same original stack, own database and login, runs on port `5001`; see its own `README.md` and progress log — the two projects have since diverged in places, e.g. this one has no web search or cloud storage currently configured, and has a different `TOP_N`)
