"""
Startup Script for BoiPoka AI Platform
"""
import os
import sys

try:
    from dotenv import load_dotenv
    # Neon CLI writes DATABASE_URL and related values here.
    load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env.local"))
except Exception:
    pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app import app

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"🚀 BoiPoka AI Server is running on: http://127.0.0.1:{port}")
    print(f"🤖 BoiPoka AI Chat App: http://127.0.0.1:{port}/boipoka")
    app.run(host="0.0.0.0", port=port, debug=False)
