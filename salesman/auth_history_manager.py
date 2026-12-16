"""
BoiPoka AI — User Authentication & Chat History Persistent Engine
Handles user accounts (Email & Google Sign-In) and persistent multi-session chat histories.
Database: users_and_chats.sqlite3
"""

import os
import sqlite3
import hashlib
import secrets
import json
import time
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple

DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "users_and_chats.sqlite3"))


def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_auth_history_db():
    """Initializes user accounts and chat history tables."""
    conn = get_db()
    cur = conn.cursor()

    # Users table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            password_hash TEXT DEFAULT '',
            salt TEXT DEFAULT '',
            provider TEXT DEFAULT 'email',
            google_id TEXT DEFAULT '',
            avatar_url TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_login TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Chat Sessions table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS chat_sessions (
            session_id TEXT PRIMARY KEY,
            user_id INTEGER,
            title TEXT DEFAULT 'নতুন চ্যাট',
            merchant_id TEXT DEFAULT 'neutral',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    # Chat Messages table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            books_json TEXT DEFAULT '[]',
            category TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(session_id) REFERENCES chat_sessions(session_id) ON DELETE CASCADE
        )
    """)

    cur.execute("CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_users_google ON users(google_id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_sessions_user ON chat_sessions(user_id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_sessions_updated ON chat_sessions(updated_at)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_messages_session ON chat_messages(session_id)")

    conn.commit()
    conn.close()


def _hash_password(password: str, salt: str = None) -> Tuple[str, str]:
    if not salt:
        salt = secrets.token_hex(16)
    key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100000)
    return key.hex(), salt


def _verify_password(password: str, stored_hash: str, salt: str) -> bool:
    key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100000)
    return secrets.compare_digest(key.hex(), stored_hash)


# ==============================================================================
# USER AUTHENTICATION METHODS
# ==============================================================================

def register_user(name: str, email: str, password: str) -> Dict[str, Any]:
    """Registers a new user with email and password."""
    name = (name or "").strip()
    email = (email or "").strip().lower()
    password = (password or "").strip()

    if not email or "@" not in email:
        return {"success": False, "error": "একটি বৈধ ইমেইল অ্যাড্রেস লিখুন।"}
    if len(password) < 6:
        return {"success": False, "error": "পাসওয়ার্ড অন্তত ৬ অক্ষরের হতে হবে।"}
    if not name:
        name = email.split("@")[0].capitalize()

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id FROM users WHERE email = ?", (email,))
    if cur.fetchone():
        conn.close()
        return {"success": False, "error": "এই ইমেইলটি দিয়ে ইতিমধ্যে অ্যাকাউন্ট খোলা হয়েছে। দয়া করে লগইন করুন।"}

    pw_hash, salt = _hash_password(password)
    default_avatar = f"https://api.dicebear.com/7.x/initials/svg?seed={name}&backgroundColor=1e3a8a"

    cur.execute("""
        INSERT INTO users (email, name, password_hash, salt, provider, avatar_url)
        VALUES (?, ?, ?, ?, 'email', ?)
    """, (email, name, pw_hash, salt, default_avatar))
    user_id = cur.lastrowid
    conn.commit()
    conn.close()

    return {
        "success": True,
        "user": {
            "id": user_id,
            "name": name,
            "email": email,
            "avatar_url": default_avatar,
            "provider": "email"
        }
    }


def login_user(email: str, password: str) -> Dict[str, Any]:
    """Logs in an existing user with email and password."""
    email = (email or "").strip().lower()
    password = (password or "").strip()

    if not email or not password:
        return {"success": False, "error": "ইমেইল এবং পাসওয়ার্ড উভয়ই আবশ্যক।"}

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE email = ?", (email,))
    row = cur.fetchone()

    if not row:
        conn.close()
        return {"success": False, "error": "এই ইমেইলের কোনো অ্যাকাউন্ট পাওয়া যায়নি।"}

    if row["provider"] == "google" and not row["password_hash"]:
        conn.close()
        return {"success": False, "error": "এই অ্যাকাউন্টটি Google দিয়ে খোলা হয়েছে। দয়া করে 'Google দিয়ে সাইন ইন' করুন।"}

    if not _verify_password(password, row["password_hash"], row["salt"]):
        conn.close()
        return {"success": False, "error": "ভুল পাসওয়ার্ড। আবার চেষ্টা করুন।"}

    # Update last login
    cur.execute("UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = ?", (row["id"],))
    conn.commit()
    conn.close()

    return {
        "success": True,
        "user": {
            "id": row["id"],
            "name": row["name"],
            "email": row["email"],
            "avatar_url": row["avatar_url"],
            "provider": row["provider"]
        }
    }


def login_or_register_google(email: str, name: str, google_id: str = "", avatar_url: str = "") -> Dict[str, Any]:
    """Signs in or registers a user via Google OAuth / One-Tap."""
    email = (email or "").strip().lower()
    name = (name or "").strip() or (email.split("@")[0].capitalize() if email else "Google User")
    google_id = (google_id or "").strip()

    if not email:
        return {"success": False, "error": "Google ইমেইল পাওয়া যায়নি।"}

    if not avatar_url:
        avatar_url = f"https://api.dicebear.com/7.x/initials/svg?seed={name}&backgroundColor=166534"

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE email = ? OR (google_id != '' AND google_id = ?)", (email, google_id))
    row = cur.fetchone()

    if row:
        # Update user profile with latest Google info
        cur.execute("""
            UPDATE users SET 
                name = COALESCE(NULLIF(?, ''), name),
                avatar_url = COALESCE(NULLIF(?, ''), avatar_url),
                google_id = COALESCE(NULLIF(?, ''), google_id),
                last_login = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (name, avatar_url, google_id, row["id"]))
        conn.commit()
        user_id = row["id"]
        final_name = name or row["name"]
        final_avatar = avatar_url or row["avatar_url"]
    else:
        # Create new Google user
        cur.execute("""
            INSERT INTO users (email, name, provider, google_id, avatar_url)
            VALUES (?, ?, 'google', ?, ?)
        """, (email, name, google_id, avatar_url))
        user_id = cur.lastrowid
        conn.commit()
        final_name = name
        final_avatar = avatar_url

    conn.close()

    return {
        "success": True,
        "user": {
            "id": user_id,
            "name": final_name,
            "email": email,
            "avatar_url": final_avatar,
            "provider": "google"
        }
    }


def get_user_profile(user_id: int) -> Optional[Dict[str, Any]]:
    """Retrieves user profile by id."""
    if not user_id:
        return None
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, name, email, avatar_url, provider, created_at FROM users WHERE id = ?", (user_id,))
    row = cur.fetchone()
    conn.close()
    if row:
        return dict(row)
    return None


# ==============================================================================
# CHAT SESSIONS & HISTORY PERSISTENCE
# ==============================================================================

def create_or_get_session(session_id: str = None, user_id: int = None, title: str = "নতুন চ্যাট", merchant_id: str = "neutral") -> Dict[str, Any]:
    """Creates a new session or retrieves existing metadata."""
    if not session_id:
        session_id = f"sess_{int(time.time() * 1000)}_{secrets.token_hex(4)}"

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM chat_sessions WHERE session_id = ?", (session_id,))
    row = cur.fetchone()

    if not row:
        cur.execute("""
            INSERT INTO chat_sessions (session_id, user_id, title, merchant_id)
            VALUES (?, ?, ?, ?)
        """, (session_id, user_id, title, merchant_id))
        conn.commit()
        created_at = datetime.now().isoformat()
    else:
        created_at = row["created_at"]
        # If session previously had no user but user_id is now provided, link it!
        if user_id and not row["user_id"]:
            cur.execute("UPDATE chat_sessions SET user_id = ? WHERE session_id = ?", (user_id, session_id))
            conn.commit()

    conn.close()
    return {
        "session_id": session_id,
        "user_id": user_id,
        "title": title if not row else row["title"],
        "merchant_id": merchant_id,
        "created_at": created_at
    }


def list_user_sessions(user_id: int = None, guest_session_ids: List[str] = None) -> List[Dict[str, Any]]:
    """
    Returns list of chat sessions for a user, plus any guest sessions held in local storage.
    Ordered by most recently updated.
    """
    conn = get_db()
    cur = conn.cursor()
    sessions = []

    if user_id:
        cur.execute("""
            SELECT s.session_id, s.title, s.created_at, s.updated_at,
                   (SELECT count(*) FROM chat_messages m WHERE m.session_id = s.session_id) as msg_count
            FROM chat_sessions s
            WHERE s.user_id = ?
            ORDER BY s.updated_at DESC
        """, (user_id,))
        for r in cur.fetchall():
            sessions.append({
                "session_id": r["session_id"],
                "title": r["title"] or "নতুন চ্যাট",
                "created_at": r["created_at"],
                "updated_at": r["updated_at"],
                "msg_count": r["msg_count"]
            })

    # Also include any guest sessions not yet linked
    if guest_session_ids:
        placeholders = ",".join(["?"] * len(guest_session_ids))
        cur.execute(f"""
            SELECT s.session_id, s.title, s.created_at, s.updated_at,
                   (SELECT count(*) FROM chat_messages m WHERE m.session_id = s.session_id) as msg_count
            FROM chat_sessions s
            WHERE s.session_id IN ({placeholders}) AND (s.user_id IS NULL OR s.user_id = ?)
            ORDER BY s.updated_at DESC
        """, (*guest_session_ids, user_id or 0))
        seen = {s["session_id"] for s in sessions}
        for r in cur.fetchall():
            if r["session_id"] not in seen:
                sessions.append({
                    "session_id": r["session_id"],
                    "title": r["title"] or "নতুন চ্যাট",
                    "created_at": r["created_at"],
                    "updated_at": r["updated_at"],
                    "msg_count": r["msg_count"]
                })

    conn.close()
    return sessions


def get_session_history(session_id: str) -> List[Dict[str, Any]]:
    """Retrieves all chat messages for a specific session."""
    if not session_id:
        return []
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, role, content, books_json, category, created_at
        FROM chat_messages
        WHERE session_id = ?
        ORDER BY id ASC
    """, (session_id,))
    rows = cur.fetchall()
    conn.close()

    messages = []
    for r in rows:
        books = []
        if r["books_json"]:
            try:
                books = json.loads(r["books_json"])
            except Exception:
                books = []
        messages.append({
            "id": r["id"],
            "role": r["role"],
            "content": r["content"],
            "books": books,
            "category": r["category"],
            "created_at": r["created_at"]
        })
    return messages


def record_message(session_id: str, role: str, content: str, books: List[Dict] = None, category: str = "", user_id: int = None) -> int:
    """Saves a message to the persistent chat history and auto-updates the session title."""
    books_json = json.dumps(books or [], ensure_ascii=False)
    conn = get_db()
    cur = conn.cursor()

    # Ensure session exists
    cur.execute("SELECT user_id, title FROM chat_sessions WHERE session_id = ?", (session_id,))
    row = cur.fetchone()
    if not row:
        cur.execute("""
            INSERT INTO chat_sessions (session_id, user_id, title)
            VALUES (?, ?, 'নতুন চ্যাট')
        """, (session_id, user_id))
        session_title = 'নতুন চ্যাট'
    else:
        session_title = row["title"]
        if user_id and not row["user_id"]:
            cur.execute("UPDATE chat_sessions SET user_id = ? WHERE session_id = ?", (user_id, session_id))

    # Auto-generate meaningful Bengali title from the first user message
    if role == "user" and (session_title == "নতুন চ্যাট" or not session_title):
        clean_title = content.strip().replace("\n", " ")
        if len(clean_title) > 35:
            clean_title = clean_title[:32] + "..."
        cur.execute("UPDATE chat_sessions SET title = ? WHERE session_id = ?", (clean_title, session_id))

    # Insert message
    cur.execute("""
        INSERT INTO chat_messages (session_id, role, content, books_json, category)
        VALUES (?, ?, ?, ?, ?)
    """, (session_id, role, content, books_json, category))
    msg_id = cur.lastrowid

    # Update session updated_at
    cur.execute("UPDATE chat_sessions SET updated_at = CURRENT_TIMESTAMP WHERE session_id = ?", (session_id,))
    conn.commit()
    conn.close()
    return msg_id


def delete_session(session_id: str, user_id: int = None) -> bool:
    """Deletes a session and its associated messages."""
    if not session_id:
        return False
    conn = get_db()
    cur = conn.cursor()
    if user_id:
        cur.execute("DELETE FROM chat_sessions WHERE session_id = ? AND (user_id = ? OR user_id IS NULL)", (session_id, user_id))
    else:
        cur.execute("DELETE FROM chat_sessions WHERE session_id = ?", (session_id,))
    cur.execute("DELETE FROM chat_messages WHERE session_id = ?", (session_id,))
    conn.commit()
    conn.close()
    return True


def link_sessions_to_user(session_ids: List[str], user_id: int) -> int:
    """Transfers guest/anonymous sessions to a logged-in user upon login."""
    if not session_ids or not user_id:
        return 0
    conn = get_db()
    cur = conn.cursor()
    placeholders = ",".join(["?"] * len(session_ids))
    cur.execute(f"""
        UPDATE chat_sessions
        SET user_id = ?
        WHERE session_id IN ({placeholders}) AND user_id IS NULL
    """, (user_id, *session_ids))
    count = cur.rowcount
    conn.commit()
    conn.close()
    return count


# Auto initialize tables
init_auth_history_db()
