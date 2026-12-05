# Checks after the UI review

Logic review completed on 4 December 2026 after the UI pass. Keep new issues below for future review.

- [x] **Foundations/Knowledge Check topic relevance.** Added general Reading Research questions and prerequisite cards. Only explicit supervised-learning or IoT subject matches select those specialist practice banks; other papers default to general research-reading basics. Topic and answers reset when the selected paper/content changes. Practice is labelled general or topic-matched, not generated from a paper. Verified through Preview → reader → Knowledge Check and in-browser.

- [x] **Some Group by categories produce no bubbles.** Author-name metadata now works even without detailed author objects. Citation/topic views can use title-derived topics when subject metadata is absent. The selector marks views with no available counts as unavailable; choosing one explains missing metadata without hiding the reading list. Invalid old bubble filters clear. Countries, affiliations and citation values are never invented. Unit and live-browser checks verified unavailable Countries retains both test readings.

- [x] **Research workspace: Preview and About summaries fall out of sync.** About and Preview resolve the same latest record. Optional full Wikipedia article text is loaded explicitly and shared with About and the reader. Full-text and AI-summary caches are tied to source content, so changing an abstract invalidates stale text. Preview keeps its record identity during rerenders and clears when dismissed or opened in reading mode; the reader preserves the exact selected preview text. Tests cover changing articles, loading full text, missing metadata, and changed source text. Live-browser checks verified About → Preview → reader and returning to another article without mixed text.

Validation: 530 full-suite checks passed; focused regression checks and live desktop flow passed. No push performed.
