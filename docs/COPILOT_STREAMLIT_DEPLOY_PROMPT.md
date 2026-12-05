# Copilot prompt: deploy ResearchBridge

Copy the prompt below into GitHub Copilot Chat in VS Code while this repository is open.

```text
Deploy the current ResearchBridge app from this repository to Streamlit Community Cloud.

Use these exact settings:
- Repository: Tahia-Tabassom-RUHI/ResearchBridge-AI
- Branch: integration/combined-demo
- Main file: app.py
- Python version: 3.11 or the version supported by the repository

Before deploying:
1. Confirm the checked-out branch is integration/combined-demo.
2. Run the focused tests that are available for the current app, and report any failures without hiding them.
3. Do not commit, print, expose, or paste any value from .streamlit/secrets.toml.
4. Confirm .streamlit/secrets.toml and .researchbridge/ are ignored by Git.
5. Use .streamlit/secrets.toml.example only as the names/template for deployment secrets.

In Streamlit Community Cloud, update or create the app using the settings above. Configure secrets only in the Streamlit app’s Secrets panel, never in source code. Preserve the existing app URL if an app already exists; update its branch to integration/combined-demo instead of creating a duplicate.

After deployment, verify the public app loads and test these flows:
- Discover topic search and bubble selection/connection.
- View papers and save a paper.
- Library and folder navigation.
- Guided Reading opens from a saved paper and restores the selected paper.
- Workspace comparison supports up to three papers and notes.
- PDF attachment/upload is available without exposing local files or secrets.

If a flow fails, fix only the necessary repository code, commit the fix to integration/combined-demo, push it, and redeploy. Do not change the production branch, delete existing deployments, enable paid billing, or invent a new secret. At the end, report the deployed URL, commit SHA, branch, test results, and any remaining limitation.
```

## Where to use it

1. Open this repository in VS Code: `ResearchBridge-Combined`.
2. Check out `integration/combined-demo`.
3. Open **Copilot Chat** and paste the prompt above.
4. Complete any Streamlit/GitHub sign-in in the browser yourself; do not paste passwords or one-time codes into chat.

The deployment target is the existing Streamlit app, if one is already configured. The source of truth is the GitHub branch `integration/combined-demo`.
