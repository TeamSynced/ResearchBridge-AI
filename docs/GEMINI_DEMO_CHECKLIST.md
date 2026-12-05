# Gemini demo checklist

Complete one stage per user request. Wait for “next” between stages.

- [x] 1. Audit the current connection and private settings.
- [x] 2. Connect an owner-managed free-tier Gemini project and verify billing is disabled. Store the key privately and test a real request. Account-owner action may be required.
- [x] 3. Add shared caching, concurrent-request deduplication, visitor limits, and an app-wide allowance that persists across sessions.
- [ ] 4. Improve and validate beginner-friendly topic grouping, source coverage, complete sentences, and checkbox-to-bubble source membership.
- [ ] 5. Handle quota exhaustion, timeouts, and unavailable AI clearly. Provide saved examples for the demo and an owner disable switch.
- [ ] 6. Deploy with private secrets and verify the public Discover-to-papers journey independently of the owner's laptop.

## Stage 1 findings

Discover reads GEMINI_API_KEY and GEMINI_FREE_PLAN_CONFIRMED on the server and uses Gemini automatically when both are configured. The confirmation flag records an owner's assertion, rather than checking Google's billing account. The default model is gemini-2.5-flash-lite and its availability must be verified with the real project.

Private secrets.toml and .env files are ignored by Git. Only empty example settings are tracked. No Gemini key was configured in the environment inspected during the previous review. No successful live Gemini request has been verified.

The current connection alone does not provide persistent app-wide abuse limits or verified free-tier billing status. Local AI currently remains a fallback. These concerns are assigned to later stages.

## Stage 2 progress

Private local .streamlit/secrets.toml is prepared with restricted file permissions.
An eligible account owner must supply GEMINI_API_KEY privately and verify the Google project has billing disabled before setting GEMINI_FREE_PLAN_CONFIRMED = true.
Live verification is pending that credential. Adult judging demo scope was clarified by the user.
The planned AI shutdown after December 15, 2026 is not yet implemented.

Stage 2 completed: screenshot confirmed ResearchBridge Demo Free tier. Private key authenticated successfully against gemini-3.5-flash-lite in 1.6 seconds. Replaced unavailable gemini-2.5-flash-lite default. This verifies connectivity only; source grouping quality is stage 4.


Stage 3: added provider-independent Discover protection. Successful topic overviews are cached for 24 hours. Limits are 10 new generations per browser vault per UTC day and 50 total per deployment per UTC day. Identical in-process requests share the completed cached answer; a cross-process in-flight reservation avoids duplicate calls. Failed attempts count toward limits. New calls and cached AI responses stop at midnight December 16, 2026 in Asia/Kuala_Lumpur. RB_DEMO_AI_DISABLED=true disables the guarded Discover path.

The SQLite file must live on persistent storage for counters to survive deployment restarts. Multiple replicas require shared storage/accounting. Visitors can change vault IDs, so the deployment-wide cap is the stronger protection. This stage protects Discover topic generation only; other AI tools need the same guard before claiming app-wide protection. No live provider verification performed in this stage.

Stage 4 partial: provider-independent overview validation now rejects unfinished sentences, chapter headings, copied document titles, invalid source assignments, and summaries that omit source topics. Rejected output preserves the source-based choices. Offline grouping and checkbox-to-paper coverage tests passed (12 checks). This checks structure and source membership, not factual correctness or actual readability of live model answers. Live multi-topic evaluation remains pending with an adult service operator; stage 4 stays incomplete.

Stage 5 partial: Discover now displays a short notice when generation fails, returns no valid overview, or exceeds 30 seconds of UI waiting. Retrieved source choices remain usable. An in-flight call can continue on the server after UI timeout; its reserved allowance remains counted. Resubmitting is explicit, with no automatic retry loop. The provider-independent owner switch is RB_DEMO_AI_DISABLED=true. Nine offline guard/search-selection checks passed. Curated saved examples, deployment storage verification, and protection of other AI tools remain pending; stage 5 stays incomplete.
