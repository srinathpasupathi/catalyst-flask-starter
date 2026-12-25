# Setup prompt

Open this folder in Claude Code, Codex or Cursor on a machine with the Catalyst CLI, and paste this:

```text
Deploy this Flask app to my own Catalyst by Zoho project. Read README.md and AGENTS.md first.

1. Check that the Catalyst CLI is installed and that I am logged in. If not, tell me what to run.
2. Show me my Catalyst projects and ask which one to use. Do not pick one yourself.
3. Run catalyst init for that project. Keep the existing catalyst.json.
4. Create the FlaskNote table exactly as in README.md. If you cannot create tables, give me the steps for the console and wait. Check with me that slug is a unique column.
5. Copy flask_app/app-config.example.json to flask_app/app-config.json. Put a new random value of 64 hex characters in NOTES_API_KEY. Do not print it and do not commit the file.
6. Make a Python 3.13 virtual environment, install requirements-dev.txt and run python -m pytest. Stop if a test fails.
7. Tell me what will be deployed and where, and ask me before you run, with the virtual environment active: catalyst deploy --only appsail:flask-starter
8. After the deploy, call /health, then /notes without a key (it must answer 401). Then ask me before you create a test note.
9. Tell me the URL and which file holds the API key. Do not repeat the key.

If I ask you to move my own Flask app, go through "Move your own Flask app" in README.md point by point and show me what you would change first.
```
