"""Start the development server:  python run.py

host="0.0.0.0" makes the server reachable from phones on the same Wi-Fi
(not only from this computer).
"""
import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    # The debugger stays off unless FLASK_DEBUG=1: with host 0.0.0.0, anyone on the
    # network could otherwise reach the interactive debugger.
    app.run(host="0.0.0.0", port=port, debug=os.environ.get("FLASK_DEBUG") == "1")
