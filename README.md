# ResearchBridge AI

ResearchBridge AI is a **complete, end-to-end research-learning app** built for the STEM2Connect AI Hackathon Education track. It helps students turn an everyday question into a focused search, find a scholarly paper they can open at its source, and work through the paper at their own pace.

[Open the live demo](https://researchbridge-ai-izpjkbqta5fkmr5xkzeuna.streamlit.app/)

## What students can do today

| Area | What you can do |
| --- | --- |
| **Discover** | Search in your own words, select groups built from retrieved records, and connect topic bubbles on a map. Edit the drafted research question and keep or skip suggested readings. |
| **Research workspace** | Filter results by reading type or explore topic, author, institution, country, venue, citation, review, and year views. Preview retrieved abstracts and follow original publication or free-text links where available. |
| **My Library** | Save papers, organize them into folders, and track their reading status. Save and reopen topic maps and their reading lists. |
| **Guided Reading** | Open a saved paper with a usable abstract or paste your own abstract. Try an optional Knowledge Check, review Prerequisite Cards, and reflect on the research problem, approach, findings, and limitations. Support a reflection with an excerpt or mark a detail as **Not stated in the abstract**. |
| **Learning Assistant** | Work through an abstract with reading prompts. Request a plain-language explanation for an eligible retrieved abstract when an AI provider is configured. |
| **Notes and Research Matrix** | Link note cards, sketch ideas, and export notes as Markdown. Record what you learned from one paper, compare saved papers side by side, and export the saved comparison as CSV. |

You can complete the core workflow without creating an account or adding an AI provider key.

## Try it with one paper

1. In **Discover → Search / add topic**, enter “How does storage temperature affect fruit shelf life?” and press **Enter**.
2. Select relevant topic groups and click **Turn into search**. Connect two bubbles, edit the drafted question, and keep any suggested readings that fit.
3. Click **Find real papers**. Use **Preview** to inspect an abstract and its original-source link, then close the preview and select **Save to Library**.
4. Go to **My Library**, select the saved paper, and choose **Start Guided Reading**. Try the Knowledge Check or open Prerequisite Cards to review the background.
5. In **Guided Reflections**, write the paper’s research problem in your own words and add a short supporting excerpt. Use **Notes → Research Matrix** to compare it with another saved paper.

For a repeatable walkthrough, open **Settings → Rehearsal & examples** and select a saved real search for food storage, learning and memory, or plant health. Saved searches are labeled as previously retrieved records. The separate example map is labeled as illustrative data.

## What we want to add next

- **Learning progress across devices.** Add optional student accounts so students can resume their reading plans, reflections, and progress on another device.
- **More personalized reading plans.** Turn knowledge checks into suggested next steps and add a follow-up check after a student finishes a paper.
- **Shareable research summaries.** Expand the current matrix export into reading reports that bring together source links, notes, and reflections. Help students synthesize several papers with links back to the evidence.
- **Support for more classrooms.** Add multilingual reading guidance and explore an instructor dashboard for assigning reading activities and reviewing students’ progress.

## Sources and evidence

Public search uses Crossref and Europe PMC, with Wikipedia available for background reading. OpenAlex can supplement scholarly search when configured. Literature records, citation identifiers, and source links come from the providers. Topic groups retain the IDs of their source records, including when AI helps write the group descriptions.

The results show the metadata that providers supply, including retraction information where available. Bubble sizes describe the retrieved sample, and colors indicate how closely wording matches the search. Open the original publication to check its methods, evidence, and publication status. An abstract preview covers the retrieved abstract.

## Run locally

Use Python 3.11 or newer.

```bash
git clone --branch integration/combined-demo https://github.com/Tahia-Tabassom-RUHI/ResearchBridge-AI.git
cd ResearchBridge-AI
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8504
```

On Windows PowerShell, create the environment with `py -3.11 -m venv .venv` and activate it with `.\.venv\Scripts\Activate.ps1`. Then use the same install and run commands. Open [the local app on port 8504](http://127.0.0.1:8504).

Saved Library items, maps, and research comparisons use a local SQLite vault under `.researchbridge/` by default. Keep the vault URL private and bookmark it to reopen that workspace. Note cards and drawings are stored in the browser, while guided reflections stay in the current Streamlit session. A hosted instance needs persistent storage to retain vaults across container resets.

### Optional AI and additional sources

- **Local topic summaries and question drafting.** Install Ollama, run `./scripts/start_local_ai.sh` on macOS or Linux, then run `ollama pull qwen3:4b` in another terminal. Check **Settings → Local AI** for readiness. Public-source search still works when Ollama is unavailable.
- **Hosted abstract explanations.** Configure `HF_TOKEN` for Hugging Face or `GEMINI_API_KEY` for Gemini. For Learning Coach explanation packs, configure Cloudflare (`CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`) or Groq (`GROQ_API_KEY`) with the corresponding `*_FREE_PLAN_CONFIRMED` setting after checking the provider’s quota and billing. The explanations are based on the supplied abstract and include supporting text when available.
- **OpenAlex.** Configure `OPENALEX_API_KEY` to add OpenAlex to scholarly searches.

Use environment variables or copy [the Streamlit secrets example](.streamlit/secrets.toml.example) to the ignored `.streamlit/secrets.toml` file. The [environment variable example](.env.example) lists the supported settings. Streamlit reads environment variables and secrets directly. Keep real keys out of the repository.

## Validation and project credits

```bash
python -m pytest -q
python -m pip check
```

The repository includes tests for source handling, search ranking, saved study sets, and evidence checks. The [Learning Coach contracts](docs/learning-coach-contracts.md) and [Worker prototype](workers/learning-coach/PROTOTYPE.md) document the separate inference-service work.

ResearchBridge AI combines Shiney’s paper discovery and concept maps with Tahia’s guided reading and Learning Coach work. The student team owns and reviews the project. Codex assisted with the starter, implementation, tests, and documentation.
