"""Start OnceIn:  python run.py

- By default it uses Waitress, a production web server (handles a whole class of phones).
- FLASK_DEBUG=1 uses Flask's development server with automatic reload instead.
- host 0.0.0.0 makes it reachable from phones on the same network, not only this computer.

When PUBLIC_BASE_URL is set (the app is on the internet, e.g. through scripts/demo_online.sh),
it refuses to start with a guessable PIN or the default secret key.
"""
import os
import sys

from app import create_app
from app.config import public_safety_problems

app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    if app.config["PUBLIC_BASE_URL"]:
        problems = public_safety_problems(app.config)
        if problems:
            sys.exit("Not starting on the internet:\n- " + "\n- ".join(problems))
    if os.environ.get("FLASK_DEBUG") == "1":
        # The debugger stays off otherwise: anyone on the network could reach it.
        app.run(host="0.0.0.0", port=port, debug=True)
    else:
        from waitress import serve
        print(f"OnceIn is running on http://localhost:{port}"
              + (f" and {app.config['PUBLIC_BASE_URL']}" if app.config["PUBLIC_BASE_URL"] else ""))
        serve(app, host="0.0.0.0", port=port, threads=16)
