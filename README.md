# ResearchBridge AI — paper discovery

A beginner enters an everyday question, chooses topic bubbles, and explores real
research records, source links, and background articles beside interactive maps.
Built for Shiney's paper-discovery branch in the STEM2Connect hackathon project.

## Clone and run

```bash
git clone --branch integration/combined-demo https://github.com/Tahia-Tabassom-RUHI/ResearchBridge-AI.git
cd ResearchBridge-AI
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Use Python 3.11 or newer. On Windows PowerShell, create and activate the
environment with `py -3.11 -m venv .venv` and `.venv\Scripts\Activate.ps1`.

Public-source search needs no credentials. For local AI summaries, install Ollama
for your operating system. On macOS, `brew install ollama` is available. Start the
local runtime in one terminal, download the model in another, then start the app:

```bash
# Terminal 1
./scripts/start_local_ai.sh

# Terminal 2
ollama pull qwen3:4b

# Terminal 3, with .venv activated
python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8504
```

Open http://127.0.0.1:8504. Ollama and `qwen3:4b` are free local software/model
downloads; no AI API key is needed for search. Without Ollama, source search still
works, but local summaries are unavailable.

The app does not load `.env` files. `.env.example` lists optional settings; use
shell environment variables or copy `.streamlit/secrets.toml.example` to the
ignored `.streamlit/secrets.toml` for supported provider secrets. Leave unused
values blank.

## What works without an account

- Live Crossref and Europe PMC searches in parallel, with source-specific failure
  recovery. Wikipedia provides optional background reading. Added website domains
  enable a targeted web search; broad public web search is not guaranteed.
  Europe PMC's coverage focuses on life sciences; Crossref is broader.
- Source normalization, DOI deduplication, merging available abstracts and links,
  publication-year filters, and retraction flags where supplied.
- Guided examples for food storage, plant health, and memory. Other questions
  gain topic bubbles from terms found in a live preview of source records.
  When source metadata is sparse, editable keyword search remains available.
  This path is labelled and does not claim to be AI.
- Initial topic bubbles sized by matching records in a small live preview sample.
  Teal indicates a closer wording match to the question; purple is a broader
  direction. Neither color nor size measures research quality.
- A split results view: reading type and bubble lens on the left, source-backed
  items on the right. Tapping a bubble filters the item list. Lenses include
  topics, authors, countries, institutions, venues, citations, reviews, and years.
  Result bubble color uses supporting records' wording match to the search.
- Plus adds an item to its combination's reading list, and Remove takes it out.
  Start here, Best match, Newest and Free text order results. About shows a short
  source excerpt. Preview opens a scrollable pane with a reading-mode button.
  Research papers show retrieved abstracts; Wikipedia background articles can
  show their full text with attribution and a link to the source. Original page
  can display within the app when its publisher allows embedding.
- Reading workspace and Tahia's guided reading prompts for research records.

The retrieval budget is two search phrases, each queried against Crossref and
Europe PMC, plus one optional OpenAlex request if configured. Requests time out,
results are cached for 15 minutes, and at most 80 unique records are shown. A DOI
is deduplicated; preprint and published versions with different DOIs remain distinct.
A scholarly record can be a review, article, preprint, chapter or other work: type
labels do not establish peer review. Missing metadata remains unknown.

## Optional hosted AI and credentials

No hosted credentials are required for public search, bubbles, the abstract
reading guide, or guided reflections. Search-group summaries use local
`qwen3:4b` through Ollama by default when it is available.

- For optional hosted discovery/abstract AI, configure either `HF_TOKEN` or
  `GEMINI_API_KEY`. Defaults are `Qwen/Qwen3-4B-Thinking-2507` and
  `gemini-2.5-flash-lite`. Free credits and quotas vary; billing-enabled accounts
  can incur charges.
- `OPENALEX_API_KEY` is optional and adds OpenAlex to public-source search.
- For Tahia's optional Learning Coach explanation packs, configure either
  Cloudflare (`CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN`) or Groq
  (`GROQ_API_KEY`). Their corresponding `*_FREE_PLAN_CONFIRMED` setting must be
  explicitly true. Use only an account whose current limits and billing settings
  you have verified; these providers and quotas can change.

Copy the example secrets file locally and fill only the providers you choose.
That file is ignored by Git. Tokens entered in the app stay in the Streamlit
session and are sent only to the selected provider when its feature is requested.
**Forget session key** clears a session-entered token, not a server-configured one.

- The selected AI provider proposes research directions, a clarification and concept
  definitions. It never supplies citation metadata.
- Paper-specific help is requested only with **Explain this abstract simply** on
  a retrieved record with an abstract. One short orientation is displayed with an
  exact source passage and reading suggestion, labelled as abstract-based AI help.
- Output validation rejects wrong fields, invented links, missing evidence quotes
  and unsupported numeric details. Quote presence is not a proof of entailment;
  a student still needs to check the original abstract and source.
- Input questions and selected abstracts are sent to the selected provider only when the
  corresponding AI feature is enabled and requested. Source text is treated as
  untrusted data. Calls are bounded and failures preserve ordinary paper search.

Google's free tier has account/model/region limits, and submitted content may be
used to improve its products. Use non-sensitive study questions. A key does not
itself guarantee zero charges if attached to a billing-enabled project; confirm
the project's tier and quota in AI Studio.

[Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing)
[Hugging Face pricing](https://huggingface.co/docs/inference-providers/pricing)
[API keys](https://aistudio.google.com/api-keys)
[Crossref API](https://www.crossref.org/documentation/retrieve-metadata/rest-api/)
[Europe PMC API](https://europepmc.org/RestfulWebService)

Optional `OPENALEX_API_KEY` supplements the public searches. It is not a
prerequisite. Provider access depends on each account's current model availability
and quota; tests do not require API keys or make hosted AI calls.

## Rehearse the demo

1. Enter “Why do I forget things I studied yesterday?”
2. Submit and choose the closest direction. Correct the wording if needed.
3. Select Find real papers; switch between reading types and bubble lenses.
4. Tap an author or topic bubble, preview an item, and add it to the combo list.
5. With Gemini enabled, request a simple abstract explanation and inspect the
   exact supporting passage. Explain that the full text was not analyzed.
6. Open the Vault to switch combinations. In reading mode, file items, link
   notes, and draw.

If the network fails, **Rehearsal & example tools** contains saved real searches
for food storage, memory and plant health. `sample_data/verified_searches.json`
contains 45 genuinely retrieved records with source metadata and timestamps.
Loaded snapshots are explicitly labelled as saved, not fresh searches.
The separate example map contains invented, visibly labelled interface data; do
not present that map as scientific evidence or as a live search.

## Research activity maps

Topic volume, authors, citation attention, reviews, recent activity, free-to-read
links, institutions and publication years describe only retrieved records.
Counts are deduplicated per record; overlapping groups do not add to the sample
size. Identity is based on source IDs or ORCID; unresolved names are not merged
as if verified people. Citation counts from providers have differing coverage.
No count establishes consensus or how strongly a claim is supported. Review type
does not mean systematic review. Bubble area uses a disclosed logarithmic scale;
exact values and source-record drilldowns are available.

## Integration with the learning coach

`st.session_state.selected_paper` keeps the normalized discovery record. The Learn
button also converts a record with a usable abstract into Tahia's shared `Paper`
model and opens her guided reading screen. Reflections stay in the Streamlit
session. The knowledge-check module and versioned Learning Coach contracts are
included locally. The Worker is a mock prototype, not a deployed AI agent.
Tahia's evidence-checked explanation pack is wired into the paper view when a
confirmed free Cloudflare or Groq provider is configured server-side; the existing
optional Gemini route remains available otherwise. No provider credentials are
bundled with the repository.

## Validation

```bash
.venv-runtime/bin/python -m pytest -q
.venv-runtime/bin/python -m pip check
```

Tests cover metadata normalization, DOI merges, independent provider failures,
missing evidence, AI contracts, source-quote validation, secret headers, guided
search, rankings, bubble geometry, map counts, identity, saving and handoff.
Tests do not require API keys or a live network.

## Assistance disclosure

The students own and review the project. Codex assisted with the initial starter,
discovery implementation, source adapters, optional AI adapters, UI, tests and
documentation. Check the event's disclosure requirements.

## Tablet workspace navigation

The app renders one step at a time: Question, Direction, Papers, Saved and
Sources. A slim icon strip stays visible. Each icon opens its own small floating
panel; the Vault icon lists saved topic combinations and opens a selected study
set. The theme button switches between dark and white/teal. Selected topic
circles slide to the right of one board. Up to 30 combinations can be saved,
renamed, removed and restored with Undo. The local app stores the vault under
`.researchbridge/`; its random URL token identifies the study sets. Bookmark
that page to return to them. A deployed version needs persistent server storage.

The results screen puts bubble lenses and reading types beside the item list.
Four items fit in the scrolling list at once. Counts describe only the retrieved
sample and are not scientific trust scores. Reading mode has folders, linked
note cards, pen drawing, Markdown note export, and an Original page tab when a
source link can be embedded. Notes and drawings stay in this browser; the app
does not download or annotate full PDFs. Combos and their reading lists survive
a new browser session when reopened through their vault URL.

## Free local search AI

Search now groups retrieved source text with a lightweight similarity algorithm, then uses **Qwen3 4B through Ollama on this Mac** only to write group descriptions.
No account, API key, or paid inference service is used. The runtime is bound to
127.0.0.1 and starts with cloud access disabled. Scholarly search still uses the
public source services; only the summarisation step is local.

1. Install Ollama from its official distribution or Homebrew (`brew install ollama`).
2. Run `./scripts/start_local_ai.sh` in one terminal.
3. Run `ollama pull qwen3:4b` once in another terminal (about 2.5 GB).
4. Start the Streamlit app normally. Settings → Local AI shows readiness.

Downloaded models live in the ignored `.researchbridge/models` directory. Keep
that directory on this computer; it is not included in GitHub. The app defaults
to local search summaries when the model is ready. The first request may take
longer while the model loads. A hosted deployment needs its own local model
runtime or a separately configured provider; localhost on a remote server does
not refer to this Mac.

Generated groups are validated against the supplied concept indices. Selecting
a group keeps the original source record IDs; the model never supplies paper
citations. AI labels can still be wrong, so source inspection remains available.
If local inference is unavailable or invalid, the app offers the full retrieved
sample without topic filtering and labels the summaries as unavailable. This local
integration currently covers search-group summaries, not every Learning Coach
feature.

### Enter-first discovery pipeline

Typing does not start network or AI work. Enter (or the small adjacent arrow)
submits a normal parallel source search. Source-text similarity forms groups;
the local model only writes descriptions of those fixed groups. Membership and
paper IDs remain controlled by the source layer, not generated by the model.
Three groups are described first; **More directions** describes the next batch
from the same retrieved sample without another source search. Unrelated source
groups are not forced together just to fit a checkbox limit. The exact group
results can be cached locally for one day; no API charges are incurred.
