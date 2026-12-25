# online-voting-system
A Flask-based online voting system with voter registration, candidate nominations, admin approval, OTP authentication, one-person-one-vote enforcement, election control, and live result display

## Vercel deployment

Vercel detects the Flask application from `app.py` and `requirements.txt`. The optional `api/index.py` entrypoint is kept for compatibility with older Vercel setups.

The Vercel deployment uses `/tmp/voting.db` because serverless functions cannot write to the project directory. SQLite data is temporary on Vercel and may be reset between deployments or cold starts. For a persistent deployment, replace SQLite with an external database such as Vercel Postgres or another hosted database.
