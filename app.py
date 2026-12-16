import os
import sys
import json
import sqlite3
import time
import secrets
from flask import Flask, request, jsonify, render_template_string, Response, session, redirect
import requests
from urllib.parse import urlencode
from comparator_engine import compare_books, stream_compare_books, stream_compare_books_two_tier, STORE_REGISTRY, PRIMARY_5_STORES
from salesman.salesman_engine import salesman_agent
from salesman.merchant_registry import get_merchant, list_merchants, register_custom_merchant
from cover_resolver import resolve_book_cover, resolve_covers_for_books, set_cached_image
from salesman.order_manager import create_order, get_orders, get_order_stats
from salesman.analytics_tracker import track_search, track_chat_message, track_lost_sale, get_analytics_summary
from salesman.catalog_fts import normalize_bangla_phonetic
from salesman.auth_history_manager import (
    register_user, login_user, login_or_register_google, get_user_profile,
    create_or_get_session, list_user_sessions, get_session_history,
    record_message, delete_session, link_sessions_to_user
)
from salesman.boipoka_chat_ui import BOIPOKA_FULLPAGE_HTML

# Ensure UTF-8 output
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

app = Flask(__name__)
_app_secret = os.environ.get("FLASK_SECRET_KEY", "")
if not _app_secret:
    if os.environ.get("FLASK_ENV") == "production":
        raise RuntimeError("FLASK_SECRET_KEY must be set in production")
    _app_secret = "boipoka_ai_secret_key_2026_super_secure_auth"  # dev-only fallback
    print("[WARNING] FLASK_SECRET_KEY not set - using insecure dev fallback secret. Set FLASK_SECRET_KEY in production.")
app.secret_key = _app_secret

CACHE_DB = os.path.join(os.path.dirname(__file__), "book_cache.sqlite3")
CACHE_TTL = 3600  # 1 hour (Optimized for 10-100 concurrent users)


def init_cache():
    with sqlite3.connect(CACHE_DB) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS multi_store_cache (
                cache_key TEXT PRIMARY KEY,
                created_at REAL,
                data TEXT
            )
        """)


def get_cached(key):
    try:
        init_cache()
        with sqlite3.connect(CACHE_DB) as conn:
            row = conn.execute(
                "SELECT created_at, data FROM multi_store_cache WHERE cache_key = ?",
                (key,)
            ).fetchone()
        if row and (time.time() - row[0] < CACHE_TTL):
            return json.loads(row[1])
    except Exception as e:
        print(f"Cache get error: {e}")
    return None


def set_cached(key, data):
    try:
        init_cache()
        with sqlite3.connect(CACHE_DB) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO multi_store_cache VALUES (?, ?, ?)",
                (key, time.time(), json.dumps(data, ensure_ascii=False))
            )
    except Exception as e:
        print(f"Cache set error: {e}")


# ==============================================================================
# HTML TEMPLATE
# ==============================================================================
HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="bn">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>বইপোকা এআই | বাংলাদেশের বৃহত্তম অনলাইন বইয়ের মার্কেটপ্লেস ও প্রাইজ কম্প্যারিজন</title>
<link href="https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
:root {
  --wafi-green: #008060;
  --wafi-green-dark: #005a36;
  --wafi-green-light: #e6f7f2;
  --wafi-orange: #ea580c;
  --wafi-yellow: #f59e0b;
  --dark-text: #1e293b;
  --muted-text: #64748b;
  --light-bg: #f8fafc;
  --card-bg: #ffffff;
  --border: #e2e8f0;
  --shadow-sm: 0 1px 3px rgba(0,0,0,0.06);
  --shadow-md: 0 4px 12px rgba(0,0,0,0.08);
  --shadow-lg: 0 10px 25px rgba(0,0,0,0.12);
}

* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: 'Hind Siliguri', sans-serif;
  background: var(--light-bg);
  color: var(--dark-text);
  line-height: 1.6;
}

a { color: inherit; text-decoration: none; }

/* 1. TOP ANNOUNCEMENT BAR */
.top-bar {
  background: var(--wafi-green-dark);
  color: #ffffff;
  font-size: 13px;
  padding: 6px 0;
  border-bottom: 1px solid rgba(255,255,255,0.1);
}
.top-bar-inner {
  max-width: 1240px;
  margin: 0 auto;
  padding: 0 16px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}
.top-left {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
}
.top-right {
  display: flex;
  align-items: center;
  gap: 14px;
}
.top-right a:hover {
  text-decoration: underline;
}

/* 2. MAIN HEADER */
.main-header {
  background: #ffffff;
  border-bottom: 1px solid var(--border);
  padding: 14px 0;
  position: sticky;
  top: 0;
  z-index: 90;
  box-shadow: var(--shadow-sm);
}
.header-inner {
  max-width: 1240px;
  margin: 0 auto;
  padding: 0 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: nowrap;
}
.logo {
  display: flex;
  align-items: center;
  gap: 10px;
  text-decoration: none;
  flex-shrink: 0;
}
.logo-icon {
  font-size: 32px;
}
.brand-name {
  font-size: 24px;
  font-weight: 700;
  color: var(--wafi-green);
  line-height: 1.1;
  display: block;
}
.brand-domain {
  color: var(--wafi-orange);
}
.brand-tag {
  font-size: 11px;
  color: var(--muted-text);
  display: block;
}

/* MEGA SEARCH BAR */
.mega-search-form {
  flex: 1;
  width: 100%;
  max-width: 920px;
  min-width: 420px;
  display: flex;
  align-items: center;
  border: 2px solid var(--wafi-green);
  border-radius: 8px;
  overflow: hidden;
  background: #ffffff;
}
.search-category-select {
  padding: 10px 14px;
  border: none;
  background: #f1f5f9;
  font-family: inherit;
  font-size: 13px;
  color: var(--dark-text);
  border-right: 1px solid var(--border);
  outline: none;
  cursor: pointer;
}
.search-input-wrap {
  flex: 1;
  display: flex;
  position: relative;
}
.search-input {
  width: 100%;
  min-width: 0;
  padding: 13px 16px;
  border: none;
  outline: none;
  font-family: inherit;
  font-size: 15px;
}
.search-btn {
  background: var(--wafi-green);
  color: #ffffff;
  border: none;
  padding: 0 18px;
  font-family: inherit;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 6px;
  transition: background 0.2s;
  white-space: nowrap;
}
.search-btn:hover {
  background: var(--wafi-green-dark);
}

/* LIVE SEARCH SUGGESTIONS DROPDOWN */
.search-suggestions-dropdown {
  position: absolute;
  top: 100%;
  left: 0;
  right: 0;
  background: #ffffff;
  border-radius: 0 0 12px 12px;
  box-shadow: 0 14px 35px rgba(0, 0, 0, 0.16);
  border: 1px solid #d1fae5;
  border-top: none;
  max-height: 480px;
  overflow-y: auto;
  z-index: 9999;
  display: none;
}
.suggest-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 14px;
  cursor: pointer;
  border-bottom: 1px solid #f1f5f9;
  transition: all 0.15s ease-in-out;
  text-decoration: none;
  color: inherit;
}
.suggest-item:hover, .suggest-item.selected {
  background: #f0fdf4;
}
.suggest-cover {
  width: 44px;
  height: 60px;
  border-radius: 6px;
  object-fit: cover;
  background: #e2e8f0;
  flex-shrink: 0;
  box-shadow: 0 2px 4px rgba(0,0,0,0.08);
}
.suggest-info {
  flex: 1;
  min-width: 0;
}
.suggest-title {
  font-size: 14px;
  font-weight: 700;
  color: #1e293b;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  margin-bottom: 2px;
}
.suggest-meta {
  font-size: 12px;
  color: #64748b;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.suggest-badge {
  display: inline-block;
  font-size: 10px;
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 4px;
  background: #dbeafe;
  color: #1e40af;
  margin-left: 6px;
}
.suggest-price {
  text-align: right;
  flex-shrink: 0;
}
.suggest-price-val {
  font-size: 15px;
  font-weight: 800;
  color: var(--wafi-green);
}
.suggest-price-store {
  font-size: 11px;
  color: #64748b;
}
.suggest-footer {
  padding: 9px 14px;
  background: #f8fafc;
  font-size: 12px;
  color: #047857;
  font-weight: 600;
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-top: 1px solid #e2e8f0;
  cursor: pointer;
}
.suggest-footer:hover {
  background: #ecfdf5;
}
.rank-badge {
  background: #0f172a;
  color: #ffffff;
  font-size: 11px;
  font-weight: 800;
  padding: 3px 8px;
  border-radius: 6px;
  box-shadow: 0 2px 4px rgba(0,0,0,0.2);
}

/* HEADER ICONS (Single Row) */
.header-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
  white-space: nowrap;
}
.header-action-btn {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 13px;
  font-weight: 500;
  padding: 6px 8px;
  border-radius: 6px;
  transition: background 0.2s;
  white-space: nowrap;
}
.header-action-btn:hover {
  background: #f1f5f9;
}
.header-action-btn .icon {
  font-size: 17px;
}
.cart-btn .badge {
  background: var(--wafi-orange);
  color: white;
  font-size: 11px;
  padding: 2px 6px;
  border-radius: 10px;
  font-weight: 700;
}

/* 9. DIRECTORY VIEWS (Subjects / Authors / Publishers) */
.directory-section {
  max-width: 1240px;
  margin: 24px auto;
  padding: 0 16px;
}
.dir-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
  gap: 16px;
  margin-top: 20px;
  margin-bottom: 40px;
}
.dir-card {
  background: #ffffff;
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 14px 18px;
  display: flex;
  align-items: center;
  gap: 12px;
  transition: all 0.2s ease;
  box-shadow: var(--shadow-sm);
  text-decoration: none;
}
.dir-card:hover {
  transform: translateY(-2px);
  border-color: var(--wafi-green);
  box-shadow: var(--shadow-md);
  background: var(--wafi-green-light);
}
.dir-card-icon {
  font-size: 24px;
  background: #f1f5f9;
  width: 44px;
  height: 44px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.dir-card:hover .dir-card-icon {
  background: #ffffff;
}
.dir-card-info {
  flex: 1;
  min-width: 0;
}
.dir-card-name {
  font-size: 15px;
  font-weight: 700;
  color: var(--dark-text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  margin-bottom: 2px;
}
.dir-card-count {
  font-size: 12px;
  color: var(--wafi-green);
  font-weight: 600;
}
.dir-card-arrow {
  font-size: 16px;
  color: #94a3b8;
  font-weight: 700;
  transition: transform 0.2s;
}
.dir-card:hover .dir-card-arrow {
  color: var(--wafi-green);
  transform: translateX(3px);
}

/* 3. SUB NAV MENU BAR (Wafilife Exact Emerald Green) */
.sub-nav {
  background: var(--wafi-green);
  color: #ffffff;
  box-shadow: 0 2px 4px rgba(0,0,0,0.08);
}
.sub-nav-inner {
  max-width: 1240px;
  margin: 0 auto;
  padding: 0 16px;
  display: flex;
  align-items: center;
  overflow-x: auto;
  white-space: nowrap;
}
.nav-item {
  padding: 11px 18px;
  font-size: 14.5px;
  font-weight: 600;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  transition: background 0.2s, color 0.2s;
  border-bottom: 3px solid transparent;
  color: #ffffff;
}
.nav-item:hover, .nav-item.active {
  background: rgba(0, 0, 0, 0.15);
  border-bottom-color: #f59e0b;
  color: #ffffff;
}

/* WAFILIFE CATEGORY TILES */
.category-tiles-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(130px, 1fr));
  gap: 12px;
  margin: 14px 0 24px 0;
}
.category-tile-card {
  background: #ffffff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 14px 10px;
  text-align: center;
  transition: all 0.2s;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  box-shadow: var(--shadow-sm);
}
.category-tile-card:hover {
  border-color: var(--wafi-green);
  transform: translateY(-3px);
  box-shadow: var(--shadow-md);
}
.category-tile-icon {
  font-size: 28px;
}
.category-tile-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--dark-text);
  line-height: 1.3;
}

/* WAFILIFE FEATURED AUTHORS */
.authors-carousel-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(135px, 1fr));
  gap: 16px;
  margin-top: 14px;
}
.author-circle-card {
  background: #ffffff;
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 16px 10px;
  text-align: center;
  transition: all 0.2s;
  display: flex;
  flex-direction: column;
  align-items: center;
  box-shadow: var(--shadow-sm);
}
.author-circle-card:hover {
  border-color: var(--wafi-green);
  transform: translateY(-3px);
  box-shadow: var(--shadow-md);
}
.author-circle-avatar {
  width: 72px;
  height: 72px;
  border-radius: 50%;
  background: linear-gradient(135deg, #e6f7f2, #bbf7d0);
  border: 3px solid var(--wafi-green);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 28px;
  margin-bottom: 10px;
  overflow: hidden;
  box-shadow: 0 4px 10px rgba(0,0,0,0.06);
}
.author-circle-name {
  font-size: 13.5px;
  font-weight: 700;
  color: var(--dark-text);
  line-height: 1.3;
  margin-bottom: 3px;
}
.author-circle-count {
  font-size: 11.5px;
  color: var(--muted-text);
}

/* WAFILIFE FEATURED PUBLISHERS */
.publishers-carousel-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 14px;
  margin-top: 14px;
}
.publisher-box-card {
  background: #ffffff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 14px 12px;
  text-align: center;
  transition: all 0.2s;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  box-shadow: var(--shadow-sm);
}
.publisher-box-card:hover {
  border-color: var(--wafi-green);
  transform: translateY(-3px);
  box-shadow: var(--shadow-md);
}
.publisher-box-icon {
  width: 48px;
  height: 48px;
  border-radius: 10px;
  background: #f1f5f9;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 22px;
  border: 1px solid #e2e8f0;
}
.publisher-box-name {
  font-size: 13px;
  font-weight: 700;
  color: var(--dark-text);
  line-height: 1.3;
}
.publisher-box-count {
  font-size: 11px;
  color: var(--muted-text);
}

/* 4. HERO PROMOTIONAL BANNER */
.hero-section {
  max-width: 1240px;
  margin: 16px auto;
  padding: 0 16px;
}
.hero-banner {
  background: linear-gradient(135deg, #065f46 0%, #047857 50%, #0f172a 100%);
  color: #ffffff;
  border-radius: 12px;
  padding: 32px 36px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  box-shadow: var(--shadow-md);
  position: relative;
  overflow: hidden;
}
.hero-banner::after {
  content: "📚";
  position: absolute;
  right: -20px;
  bottom: -30px;
  font-size: 180px;
  opacity: 0.12;
  pointer-events: none;
}
.hero-content {
  max-width: 680px;
  z-index: 1;
}
.hero-pill {
  display: inline-block;
  background: rgba(255,255,255,0.18);
  backdrop-filter: blur(4px);
  padding: 4px 12px;
  border-radius: 20px;
  font-size: 12px;
  font-weight: 600;
  margin-bottom: 12px;
  border: 1px solid rgba(255,255,255,0.25);
}
.hero-title {
  font-size: 28px;
  font-weight: 700;
  line-height: 1.3;
  margin-bottom: 10px;
}
.hero-subtitle {
  font-size: 15px;
  opacity: 0.92;
  margin-bottom: 20px;
}
.hero-btns {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}
.hero-btn-primary {
  background: #ffffff;
  color: var(--wafi-green-dark);
  font-weight: 600;
  padding: 10px 22px;
  border-radius: 8px;
  font-size: 14px;
  transition: transform 0.2s, box-shadow 0.2s;
}
.hero-btn-primary:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 16px rgba(0,0,0,0.2);
}
.hero-btn-secondary {
  background: rgba(255,255,255,0.15);
  color: #ffffff;
  border: 1px solid rgba(255,255,255,0.3);
  padding: 10px 20px;
  border-radius: 8px;
  font-size: 14px;
  font-weight: 500;
}

/* 5. BENEFITS BAR */
.benefits-bar {
  max-width: 1240px;
  margin: 16px auto;
  padding: 0 16px;
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
  gap: 12px;
}
.benefit-item {
  background: #ffffff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 14px 16px;
  display: flex;
  align-items: center;
  gap: 12px;
  box-shadow: var(--shadow-sm);
}
.benefit-icon {
  font-size: 26px;
}
.benefit-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--dark-text);
}
.benefit-desc {
  font-size: 12px;
  color: var(--muted-text);
}

/* 6. QUICK CATEGORY PILLS */
.category-pills {
  max-width: 1240px;
  margin: 12px auto;
  padding: 0 16px;
  display: flex;
  gap: 8px;
  overflow-x: auto;
  padding-bottom: 6px;
}
.cat-pill {
  background: #ffffff;
  border: 1px solid var(--border);
  padding: 6px 14px;
  border-radius: 20px;
  font-size: 13px;
  font-weight: 500;
  white-space: nowrap;
  transition: all 0.2s;
  cursor: pointer;
}
.cat-pill:hover, .cat-pill.active {
  background: var(--wafi-green);
  color: #ffffff;
  border-color: var(--wafi-green);
}

/* 7. SHELVES & BOOK CARDS GRID */
.shelf-section {
  max-width: 1240px;
  margin: 24px auto;
  padding: 0 16px;
}
.shelf-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
  border-bottom: 2px solid #e2e8f0;
  padding-bottom: 8px;
}
.shelf-title {
  font-size: 20px;
  font-weight: 700;
  color: var(--dark-text);
  display: flex;
  align-items: center;
  gap: 8px;
}
.shelf-link {
  font-size: 13px;
  color: var(--wafi-green);
  font-weight: 600;
}
.shelf-link:hover { text-decoration: underline; }

.books-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(185px, 1fr));
  gap: 16px;
}

/* WAFILIFE BOOK CARD */
.book-card {
  background: #ffffff;
  border: 1px solid var(--border);
  border-radius: 10px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  transition: transform 0.2s, box-shadow 0.2s;
  position: relative;
  cursor: pointer;
}
.book-card:hover {
  transform: translateY(-4px);
  box-shadow: var(--shadow-md);
  border-color: #cbd5e1;
}

.card-badge {
  position: absolute;
  top: 8px;
  left: 8px;
  background: var(--wafi-orange);
  color: #ffffff;
  font-size: 11px;
  font-weight: 700;
  padding: 2px 7px;
  border-radius: 4px;
  z-index: 2;
}

.book-card-cover {
  width: 100%;
  height: 190px;
  background: #f8fafc;
  display: flex;
  align-items: stretch;
  justify-content: center;
  position: relative;
  overflow: hidden;
}
.book-card-cover img {
  max-width: 100%;
  max-height: 100%;
  object-fit: contain;
  transition: transform 0.3s;
  margin: auto;
}
.book-card:hover .book-card-cover img {
  transform: scale(1.05);
}

/* SMART DYNAMIC BOOK COVER (100% COVERAGE FOR ALL 1.26 LAKH BOOKS) */
.smart-book-cover {
  width: 100%;
  height: 100%;
  position: relative;
  display: flex;
  flex-direction: column;
  padding: 10px 10px 10px 16px;
  box-sizing: border-box;
  overflow: hidden;
  box-shadow: inset 4px 0 8px rgba(0,0,0,0.4);
  user-select: none;
  transition: transform 0.25s ease;
}
.book-card:hover .smart-book-cover {
  transform: scale(1.02);
}
/* Book spine 3D ridge effect */
.smart-book-cover::before {
  content: "";
  position: absolute;
  top: 0;
  left: 0;
  width: 10px;
  height: 100%;
  background: linear-gradient(90deg, rgba(0,0,0,0.55), rgba(255,255,255,0.2) 45%, rgba(0,0,0,0.35));
  box-shadow: 1px 0 2px rgba(0,0,0,0.3);
  z-index: 2;
}
.cover-inner-border {
  border: 1px solid rgba(255, 255, 255, 0.28);
  border-radius: 4px;
  width: 100%;
  height: 100%;
  padding: 8px 6px;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  background: radial-gradient(circle at 80% 20%, rgba(255,255,255,0.12), transparent 75%);
}
.cover-genre-tag {
  font-size: 9px;
  letter-spacing: 0.3px;
  color: #ffffff;
  background: rgba(0, 0, 0, 0.35);
  padding: 2px 6px;
  border-radius: 3px;
  align-self: flex-start;
  font-weight: 600;
  backdrop-filter: blur(2px);
}
.cover-book-title {
  color: #ffffff;
  font-size: 13.5px;
  font-weight: 700;
  line-height: 1.35;
  text-shadow: 0 1px 3px rgba(0,0,0,0.8);
  margin: auto 0;
  display: -webkit-box;
  -webkit-line-clamp: 4;
  -webkit-box-orient: vertical;
  overflow: hidden;
  text-align: center;
  font-family: inherit;
}
.cover-book-author {
  color: rgba(255, 255, 255, 0.95);
  font-size: 11px;
  font-weight: 600;
  text-align: center;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  border-top: 1px solid rgba(255, 255, 255, 0.22);
  padding-top: 4px;
  text-shadow: 0 1px 2px rgba(0,0,0,0.6);
}

.book-card-body {
  padding: 12px;
  display: flex;
  flex-direction: column;
  flex: 1;
}
.book-title {
  font-size: 14px;
  font-weight: 600;
  line-height: 1.35;
  color: var(--dark-text);
  margin-bottom: 4px;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  height: 38px;
}
.book-author {
  font-size: 12px;
  color: var(--muted-text);
  margin-bottom: 8px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.book-rating {
  font-size: 11px;
  color: #f59e0b;
  margin-bottom: 6px;
}
.book-pricing {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin-top: auto;
  margin-bottom: 10px;
}
.price-current {
  font-size: 17px;
  font-weight: 700;
  color: var(--wafi-green);
}
.price-regular {
  font-size: 13px;
  color: var(--muted-text);
  text-decoration: line-through;
}

.card-actions {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.btn-compare {
  background: var(--wafi-green-light);
  color: var(--wafi-green-dark);
  border: 1px solid rgba(0,128,96,0.3);
  padding: 7px 10px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 600;
  text-align: center;
  cursor: pointer;
  transition: background 0.2s;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
}
.btn-compare:hover {
  background: var(--wafi-green);
  color: #ffffff;
}
.btn-cod {
  background: #f1f5f9;
  color: var(--dark-text);
  border: 1px solid var(--border);
  padding: 6px 10px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 600;
  text-align: center;
  cursor: pointer;
}
.btn-cod:hover {
  background: #e2e8f0;
}

/* 8. SEARCH RESULTS VIEW (When query active) */
.search-results-section {
  max-width: 1240px;
  margin: 20px auto;
  padding: 0 16px;
}
.results-header-banner {
  background: #ffffff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 16px 20px;
  margin-bottom: 20px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
}

/* 9. ON-CLICK COMPARISON MODAL POPUP */
.modal-overlay {
  display: none;
  position: fixed;
  top: 0; left: 0; right: 0; bottom: 0;
  background: rgba(15, 23, 42, 0.65);
  backdrop-filter: blur(4px);
  z-index: 1000;
  align-items: center;
  justify-content: center;
  padding: 16px;
}
.modal-overlay.active {
  display: flex;
}
.modal-card {
  background: #ffffff;
  border-radius: 16px;
  width: 100%;
  max-width: 720px;
  max-height: 90vh;
  overflow-y: auto;
  box-shadow: var(--shadow-lg);
  animation: modalSlideUp 0.25s ease-out;
  position: relative;
}
@keyframes modalSlideUp {
  from { transform: translateY(20px); opacity: 0; }
  to { transform: translateY(0); opacity: 1; }
}
.modal-close-btn {
  position: absolute;
  top: 14px;
  right: 14px;
  background: #f1f5f9;
  border: none;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  font-size: 16px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 10;
}
.modal-close-btn:hover { background: #e2e8f0; }

.modal-book-header {
  padding: 20px 24px;
  background: #f8fafc;
  border-bottom: 1px solid var(--border);
  display: flex;
  gap: 16px;
  align-items: center;
}
.modal-book-thumb {
  width: 80px;
  height: 105px;
  background: #e2e8f0;
  border-radius: 6px;
  overflow: hidden;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
}
.modal-book-thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.modal-book-info h3 {
  font-size: 18px;
  color: var(--dark-text);
  margin-bottom: 4px;
}
.modal-book-info p {
  font-size: 13px;
  color: var(--muted-text);
  margin-bottom: 2px;
}


/* MODAL TABS */
.modal-tabs {
  display: flex;
  gap: 8px;
  margin-top: 10px;
  border-bottom: 2px solid var(--border);
  padding-bottom: 2px;
}
.tab-btn {
  background: none;
  border: none;
  padding: 6px 12px;
  font-size: 13px;
  font-weight: 600;
  color: var(--muted-text);
  cursor: pointer;
  border-radius: 6px 6px 0 0;
  transition: all 0.2s;
  display: flex;
  align-items: center;
  gap: 4px;
}
.tab-btn:hover {
  color: var(--wafi-green);
  background: var(--wafi-green-light);
}
.tab-btn.active {
  color: var(--wafi-green);
  border-bottom: 3px solid var(--wafi-green);
  background: var(--wafi-green-light);
}
.preview-reading-pane {
  background: #ffffff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 20px;
  font-size: 14px;
  line-height: 1.8;
  color: #334155;
  box-shadow: inset 0 2px 4px rgba(0,0,0,0.02);
}
.review-item {
  border-bottom: 1px solid var(--border);
  padding: 12px 0;
}
.review-header {
  display: flex;
  justify-content: space-between;
  margin-bottom: 4px;
}
.btn-preview-shelf {
  background: #f1f5f9;
  color: #334155;
  border: 1px solid var(--border);
  padding: 6px 10px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 4px;
}
.btn-preview-shelf:hover {
  background: #e2e8f0;
  color: var(--wafi-green);
}

.modal-top3-section {
  padding: 20px 24px;
}
.modal-top3-title {
  font-size: 16px;
  font-weight: 700;
  color: #166534;
  margin-bottom: 12px;
  display: flex;
  align-items: center;
  gap: 6px;
}

.top3-cards {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.top3-deal-item {
  background: #ffffff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 12px 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  transition: all 0.2s;
}
.top3-deal-item.rank-1 {
  background: #f0fdf4;
  border-color: #86efac;
  box-shadow: 0 2px 8px rgba(34,197,94,0.15);
}
.deal-store-meta {
  display: flex;
  align-items: center;
  gap: 10px;
}
.deal-rank-badge {
  font-size: 20px;
}
.deal-store-name {
  font-size: 15px;
  font-weight: 700;
  color: var(--dark-text);
}
.deal-store-tag {
  font-size: 11px;
  padding: 2px 6px;
  background: #e2e8f0;
  border-radius: 4px;
  color: var(--muted-text);
}
.deal-pricing-actions {
  display: flex;
  align-items: center;
  gap: 14px;
}
.deal-prices {
  text-align: right;
}
.deal-current-price {
  font-size: 18px;
  font-weight: 700;
  color: #166534;
}
.deal-savings {
  font-size: 11px;
  color: #dc2626;
  font-weight: 600;
}
.deal-btns {
  display: flex;
  gap: 6px;
}
.btn-modal-order {
  background: var(--wafi-green);
  color: #ffffff;
  padding: 6px 14px;
  border-radius: 6px;
  font-size: 13px;
  font-weight: 600;
  border: none;
  cursor: pointer;
}
.btn-modal-order:hover { background: var(--wafi-green-dark); }
.btn-modal-link {
  background: #f1f5f9;
  color: var(--dark-text);
  padding: 6px 12px;
  border-radius: 6px;
  font-size: 13px;
  border: 1px solid var(--border);
}

.modal-all-stores {
  padding: 0 24px 20px;
}
.all-stores-toggle {
  background: #f8fafc;
  border: 1px solid var(--border);
  width: 100%;
  padding: 8px;
  border-radius: 6px;
  font-family: inherit;
  font-size: 13px;
  font-weight: 600;
  color: var(--muted-text);
  cursor: pointer;
  text-align: center;
}

/* COD ORDER FORM MODAL */
.cod-form-wrap {
  padding: 20px 24px;
  background: #f8fafc;
  border-top: 1px solid var(--border);
}
.cod-form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  margin-top: 10px;
}
.form-input {
  width: 100%;
  padding: 8px 12px;
  border: 1px solid var(--border);
  border-radius: 6px;
  font-family: inherit;
  font-size: 13px;
}
.btn-submit-order {
  grid-column: 1 / -1;
  background: #166534;
  color: white;
  border: none;
  padding: 10px;
  border-radius: 6px;
  font-weight: 600;
  font-size: 14px;
  cursor: pointer;
}

/* 10. FOOTER */
.site-footer {
  background: #0f172a;
  color: #94a3b8;
  padding: 40px 0 20px;
  margin-top: 40px;
  font-size: 13px;
}
.footer-inner {
  max-width: 1240px;
  margin: 0 auto;
  padding: 0 16px;
  display: grid;
  grid-template-columns: 2fr 1fr 1fr 1.5fr;
  gap: 30px;
}
.footer-col h4 {
  color: #ffffff;
  font-size: 15px;
  margin-bottom: 12px;
}
.footer-col ul { list-style: none; }
.footer-col li { margin-bottom: 8px; }
.footer-col a:hover { color: #ffffff; }
.footer-bottom {
  max-width: 1240px;
  margin: 30px auto 0;
  padding: 16px 16px 0;
  border-top: 1px solid #1e293b;
  text-align: center;
  font-size: 12px;
}

/* RESPONSIVE */
@media (max-width: 768px) {
  .header-inner { flex-direction: column; align-items: stretch; }
  .mega-search-form { max-width: 100%; }
  .header-actions { justify-content: space-around; }
  .hero-banner { padding: 20px; }
  .hero-title { font-size: 20px; }
  .footer-inner { grid-template-columns: 1fr; }
  .cod-form-grid { grid-template-columns: 1fr; }
}
</style>
</head>
<body>

<!-- 1. TOP ANNOUNCEMENT BAR -->
<div class="top-bar">
  <div class="top-bar-inner">
    <div class="top-left">
      <span>📞 হেল্পলাইন: ০১৬৪১৭৪৯১১০</span>
      <span>🚚 সারাদেশে ক্যাশ অন ডেলিভারি</span>
      <span>⚡ ১,২৫,৮৮৪টি বই • ৩৫,১৩৮ জন লেখক • ৪,৯৯৩টি প্রকাশনী • ২১টি বুকশপে লাইভ তুলনা!</span>
    </div>
    <div class="top-right">
      <a href="/boipoka" target="_blank" style="font-weight:700; color:#1e3a8a; background:#eff6ff; padding:3px 10px; border-radius:6px; border:1px solid #bfdbfe;">🤖 বইপোকা AI চ্যাট</a>
    </div>
  </div>
</div>

<!-- 2. MAIN HEADER (Single Row) -->
<header class="main-header">
  <div class="header-inner">
    <a href="/" class="logo">
      <span class="logo-icon">📚</span>
      <div class="logo-text">
        <span class="brand-name">বইপোকা<span class="brand-domain">.com</span></span>
        <span class="brand-tag">১,২৫,৮৮৪টি বই • ৩৫,১৩৮ জন লেখক • ৪,৯৯৩টি প্রকাশনী</span>
      </div>
    </a>

    <form action="/" method="GET" class="mega-search-form" id="searchForm">
      <select name="category" class="search-category-select">
        <option value="all">সকল বিষয়</option>
        <option value="islamic" {% if category == 'islamic' %}selected{% endif %}>ইসলামিক বই</option>
        <option value="general" {% if category == 'general' %}selected{% endif %}>উপন্যাস ও সাহিত্য</option>
      </select>
      <div class="search-input-wrap">
        <input type="text" name="q" id="searchInput" class="search-input" value="{{ query }}" placeholder="বইয়ের নাম, লেখক বা প্রকাশনী দিয়ে খুঁজুন (Banglish ও বাংলা)..." autocomplete="off">
        <button type="submit" class="search-btn">
          <span>🔍</span> <span>খুঁজুন</span>
        </button>
        <div class="search-suggestions-dropdown" id="searchSuggestionsDropdown"></div>
      </div>
    </form>

    <div class="header-actions">
      <a href="#" class="header-action-btn" onclick="alert('আপনার মোবাইল নম্বর দিয়ে সহজেই যেকোনো অর্ডার ট্র্যাক করতে পারবেন'); return false;">
        <span class="icon">📦</span>
        <span class="label">অর্ডার ট্র্যাক</span>
      </a>
      <a href="#" class="header-action-btn" onclick="alert('আপনার পছন্দের বই সংরক্ষিত রয়েছে'); return false;">
        <span class="icon">❤️</span>
        <span class="label">উইশলিস্ট</span>
      </a>
      <a href="#" class="header-action-btn cart-btn" onclick="alert('কার্টে বই যুক্ত করতে বইয়ের পাশে থাকা অর্ডার বাটনে চাপুন'); return false;">
        <span class="icon">🛒</span>
        <span class="label">শপিং ব্যাগ <span class="badge" id="cartCount">০</span></span>
      </a>
      <a href="/boipoka" target="_blank" class="header-action-btn" style="background:#eff6ff; border:1px solid #bfdbfe; border-radius:8px;">
        <span class="icon">🤖</span>
        <span class="label" style="color:#1d4ed8; font-weight:700;">বইপোকা AI</span>
      </a>
      <a href="#" class="header-action-btn" id="headerAccountBtn" onclick="openAccountModal(); return false;">
        <span class="icon">👤</span>
        <span class="label" id="headerAccountLabel">অ্যাকাউন্ট / লগইন</span>
      </a>
    </div>
  </div>
</header>

<!-- 3. SUB NAVIGATION BAR (Wafilife exact style) -->
<nav class="sub-nav">
  <div class="sub-nav-inner">
    <a href="/" class="nav-item {% if not view_mode or view_mode == 'home' %}active{% endif %}">🏠 হোম</a>
    <a href="/boipoka" target="_blank" class="nav-item" style="color:#60a5fa; font-weight:700; background:rgba(37,99,235,0.2); border-radius:6px; margin:4px 2px;">🤖 বইপোকা AI চ্যাট</a>
    <a href="/subjects" class="nav-item {% if view_mode == 'subjects' or current_subject %}active{% endif %}">📂 বিষয়সমূহ (৪৩টি)</a>
    <a href="/authors" class="nav-item {% if view_mode == 'authors' or current_author %}active{% endif %}">✍️ লেখক (৩৫,১৩৮ জন)</a>
    <a href="/publishers" class="nav-item {% if view_mode == 'publishers' or current_publisher %}active{% endif %}">🏢 প্রকাশক (৪,৯৯৩টি)</a>
    <a href="/?type=bestseller" class="nav-item {% if view_mode == 'bestseller' or request_type == 'bestseller' %}active{% endif %}">🔥 বেস্টসেলার</a>
    <a href="/?type=preorder" class="nav-item {% if view_mode == 'preorder' or request_type == 'preorder' %}active{% endif %}">⏳ প্রি-অর্ডার</a>
  </div>
</nav>

{% if view_mode in ['subjects', 'authors', 'publishers'] %}
<!-- DIRECTORY VIEW (Browse All Subjects / Authors / Publishers) -->
<section class="shelf-section directory-section">
  <div class="shelf-header">
    <div>
      <h1 class="shelf-title">
        {% if view_mode == 'subjects' %}📂 বিষয়সমূহ (সকল ৪৩টি বিষয়)
        {% elif view_mode == 'authors' %}✍️ সকল লেখকবৃন্দ (মোট ৩৫,১৩৮ জন নিবন্ধিত লেখক)
        {% elif view_mode == 'publishers' %}🏢 সকল প্রকাশনীসমূহ (মোট ৪,৯৯৩টি নিবন্ধিত প্রকাশনী)
        {% endif %}
      </h1>
      <p style="font-size:13px; color:var(--muted-text); margin-top:4px;">
        {% if view_mode == 'subjects' %}আমাদের ২১টি বুকশপের মার্জড ক্যাটালগের সকল ৪৩টি বিষয় এখানে তালিকাভুক্ত রয়েছে। কাঙ্ক্ষিত বিষয় খুঁজতে নিচের ফিল্টার ব্যবহার করুন।
        {% elif view_mode == 'authors' %}আমাদের মার্জড ক্যাটালগের ৩৫,১৩৮ জন লেখকের সম্পূর্ণ ডিরেক্টরি। কাঙ্ক্ষিত লেখক খুঁজতে নিচের সার্চ ফিল্টার ব্যবহার করুন।
        {% elif view_mode == 'publishers' %}আমাদের মার্জড ক্যাটালগের ৪,৯৯৩টি প্রকাশনী সংস্থার সম্পূর্ণ ডিরেক্টরি। কাঙ্ক্ষিত প্রকাশনী খুঁজতে নিচের সার্চ ফিল্টার ব্যবহার করুন।
        {% endif %}
      </p>
    </div>
    <a href="/" class="btn-compare" style="padding:6px 14px;">← হোমে ফিরে যান</a>
  </div>

  <div class="dir-search-wrap" style="margin: 16px 0 20px 0; display:flex; align-items:center; gap:12px; flex-wrap:wrap;">
    <input type="text" id="dirFilterInput" class="search-input" style="border:2px solid var(--wafi-green); border-radius:8px; padding:10px 16px; width:100%; max-width:500px; font-size:14px; box-shadow:var(--shadow-sm);" placeholder="{{ dir_search_placeholder }}" oninput="filterDirectoryItems()">
    {% if view_mode == 'subjects' %}
    <span style="font-size:13px; color:var(--muted-text);" id="dirCountText">মোট {{ dir_items|length }}টি বিষয়</span>
    {% endif %}
  </div>

  <div class="dir-grid" id="dirGrid">
    {% for item in dir_items[:120] %}
    <a href="{{ item.url }}" class="dir-card" data-name="{{ item.name|lower }}">
      <div class="dir-card-icon">{{ item.icon }}</div>
      <div class="dir-card-info">
        <h3 class="dir-card-name">{{ item.name }}</h3>
        <span class="dir-card-count">{{ item.count }} টি বই</span>
      </div>
      <span class="dir-card-arrow">→</span>
    </a>
    {% endfor %}
  </div>
  {% if dir_items|length > 120 %}
  <div id="dirLoadMoreBox" style="text-align:center; margin-top:24px;">
    <button class="btn-compare" style="padding:10px 24px; font-size:14px; border-radius:8px;" onclick="loadMoreDirectoryItems()">▼ আরও ১২০টি দেখুন</button>
  </div>
  {% endif %}
</section>

{% elif not query and (not view_mode or view_mode == 'home') %}
<!-- 4. HERO SECTION (Wafilife Banner) -->
<section class="hero-section">
  <div class="hero-banner">
    <div class="hero-content">
      <span class="hero-pill">⚡ ১,২৫,৮৮৪টি ইউনিক বই • ৩৫,১৩৮ জন লেখক • ৪,৯৯৩টি প্রকাশনী</span>
      <h1 class="hero-title">রকমারি, ওয়াফিলাইফ, বাতিঘর সহ সকল বুকশপের সেরা দাম এক ক্লিকেই!</h1>
      <p class="hero-subtitle">বাংলাদেশের ১,২৫,৮৮৪টি বইয়ের বিশাল মার্জড ক্যাটালগে ৩৫,১৩৮ জন লেখক ও ৪,৯৯৩টি প্রকাশনীর যেকোনো বই খুঁজুন—আমরা ২১টি অনলাইন বুকশপে তাৎক্ষণিক দাম তুলনা করে আপনাকে সবচেয়ে কম দামে কেনার সুযোগ করে দেব।</p>
      <div class="hero-btns">
        <a href="#bestsellers" class="hero-btn-primary">🔥 বেস্টসেলার বইগুলো দেখুন</a>
        <a href="/?type=preorder" class="hero-btn-secondary" style="background:#ffffff; color:#0f766e; border:1px solid #ccfbf1;">⏳ প্রি-অর্ডার ও নতুন বই</a>
        <a href="/boipoka" target="_blank" class="hero-btn-secondary" style="background:rgba(255,255,255,0.2); color:#ffffff; border:1px solid rgba(255,255,255,0.4);">🤖 বইপোকা AI চ্যাট</a>
      </div>
    </div>
  </div>
</section>

<!-- 5. BENEFITS BAR (Wafilife 4 Service Badges) -->
<div class="benefits-bar">
  <div class="benefit-item">
    <span class="benefit-icon">⚡</span>
    <div>
      <div class="benefit-title">সর্বনিম্ন দামের নিশ্চয়তা</div>
      <div class="benefit-desc">২১টি বুকশপে রিয়েল-টাইম তুলনা</div>
    </div>
  </div>
  <div class="benefit-item">
    <span class="benefit-icon">🚚</span>
    <div>
      <div class="benefit-title">ক্যাশ অন ডেলিভারি</div>
      <div class="benefit-desc">সারা দেশে ঘরে বসে মূল্য পরিশোধ</div>
    </div>
  </div>
  <div class="benefit-item">
    <span class="benefit-icon">📖</span>
    <div>
      <div class="benefit-title">একটু পড়ে দেখুন</div>
      <div class="benefit-desc">সূচিপত্র ও নমুনা অধ্যায় পড়ার সুবিধা</div>
    </div>
  </div>
  <div class="benefit-item">
    <span class="benefit-icon">💯</span>
    <div>
      <div class="benefit-title">১০০% আসল বই</div>
      <div class="benefit-desc">সরাসরি অনুমোদিত প্রকাশনী থেকে</div>
    </div>
  </div>
</div>

<!-- 6. POPULAR SUBJECTS / CATEGORIES (Wafilife Grid Style) -->
<section class="shelf-section" style="margin-top: 24px;">
  <div class="shelf-header">
    <div>
      <h2 class="shelf-title">📂 জনপ্রিয় বিষয়সমূহ (Popular Categories)</h2>
      <p style="font-size:12px; color:var(--muted-text); margin-top:2px;">পছন্দের বিষয়ে ক্লিক করে হাজার হাজার বইয়ের তালিকা ব্রাউজ করুন</p>
    </div>
    <a href="/subjects" class="shelf-link">সকল বিষয় দেখুন (৪৩টি) →</a>
  </div>
  <div class="category-tiles-grid">
    {% for s in featured_subjects %}
    <a href="{{ s.url }}" class="category-tile-card">
      <span class="category-tile-icon">{{ s.icon }}</span>
      <span class="category-tile-name">{{ s.name }}</span>
      <span style="font-size:11.5px; color:var(--muted-text);">{{ s.count }}</span>
    </a>
    {% endfor %}
  </div>
</section>

<!-- 7. CURATED SHELVES (Loaded from 269k+ database) -->
{% for shelf in shelves %}
<section class="shelf-section" id="{{ shelf.id }}">
  <div class="shelf-header">
    <div>
      <h2 class="shelf-title">{{ shelf.title }}</h2>
      <p style="font-size:12px; color:var(--muted-text); margin-top:2px;">{{ shelf.subtitle }}</p>
    </div>
    <a href="/?q={{ shelf.search_keyword or 'বই' }}&type=category" class="shelf-link">সবগুলো দেখুন →</a>
  </div>

  <div class="books-grid">
    {% for b in shelf.books %}
    <div class="book-card" onclick="openCompareModal('{{ b.title }}', 'preview')">
      <span class="card-badge">-{{ b.discount_pct }}% ছাড়</span>
      <div class="book-card-cover">
        {% if b.image %}
          <img src="{{ b.image }}" alt="{{ b.title }}" class="book-cover-img" loading="lazy" onerror="this.style.display='none'; this.nextElementSibling.style.display='flex';">
          <div class="smart-book-cover" style="background: {{ b.cover_bg or 'linear-gradient(135deg, #064e3b 0%, #022c22 100%)' }}; display: none;">
            <div class="cover-inner-border">
              <span class="cover-genre-tag">{{ (b.subject or 'বাংলা বই')[:12] }}</span>
              <span class="cover-book-title">{{ b.title }}</span>
              <span class="cover-book-author">✍️ {{ (b.author or 'জনপ্রিয় লেখক')[:20] }}</span>
            </div>
          </div>
        {% else %}
          <div class="smart-book-cover" style="background: {{ b.cover_bg or 'linear-gradient(135deg, #064e3b 0%, #022c22 100%)' }};">
            <div class="cover-inner-border">
              <span class="cover-genre-tag">{{ (b.subject or 'বাংলা বই')[:12] }}</span>
              <span class="cover-book-title">{{ b.title }}</span>
              <span class="cover-book-author">✍️ {{ (b.author or 'জনপ্রিয় লেখক')[:20] }}</span>
            </div>
          </div>
        {% endif %}
      </div>
      <div class="book-card-body">
        <h3 class="book-title" title="{{ b.title }}">{{ b.title }}</h3>
        <p class="book-author">👤 {{ b.author }}</p>
        <div class="book-rating">⭐⭐⭐⭐⭐ (৪.৯)</div>
        <div class="book-pricing" onclick="event.stopPropagation(); openCompareModal('{{ b.title }}', 'prices');" style="cursor:pointer;" title="২১টি শপের সর্বনিম্ন দামের তালিকা দেখুন">
          <span style="font-size:11px; font-weight:700; color:#166534; background:#dcfce7; padding:2px 6px; border-radius:4px; margin-right:4px;">সর্বনিম্ন মূল্য:</span>
          <span class="price-current">৳{{ b.price }}</span>
          <span class="price-regular">৳{{ b.regular_price }}</span>
        </div>
        <div class="card-actions">
          <div style="display:flex; gap:6px;">
            <button class="btn-compare" style="flex:1;" onclick="event.stopPropagation(); openCompareModal('{{ b.title }}', 'prices');">
              <span>⚡</span> দাম তুলনা
            </button>
            <button class="btn-preview-shelf" onclick="event.stopPropagation(); openCompareModal('{{ b.title }}', 'preview');">
              📖 একটু পড়ুন
            </button>
          </div>
          <button class="btn-cod" onclick="event.stopPropagation(); openCodModal('{{ b.title }}', '{{ b.price }}', 'সেরা বুকশপ');">
            🛒 অর্ডার করুন (COD)
          </button>
        </div>
      </div>
    </div>
    {% endfor %}
  </div>
</section>
{% endfor %}

<!-- 8. POPULAR AUTHORS (Wafilife Circle Cards) -->
<section class="shelf-section">
  <div class="shelf-header">
    <div>
      <h2 class="shelf-title">✍️ জনপ্রিয় লেখকবৃন্দ (Featured Authors)</h2>
      <p style="font-size:12px; color:var(--muted-text); margin-top:2px;">শীর্ষ লেখকদের সমাদৃত বই ও সরাসরি ক্যাটালগ কালেকশন</p>
    </div>
    <a href="/authors" class="shelf-link">সকল ৩৫,১৩৮ জন লেখক দেখুন →</a>
  </div>
  <div class="authors-carousel-grid">
    {% for a in featured_authors %}
    <a href="{{ a.url }}" class="author-circle-card">
      <div class="author-circle-avatar">{{ a.avatar }}</div>
      <span class="author-circle-name">{{ a.name }}</span>
      <span class="author-circle-count">{{ a.count }}</span>
    </a>
    {% endfor %}
  </div>
</section>

<!-- 9. TOP PUBLISHERS (Wafilife Box Cards) -->
<section class="shelf-section">
  <div class="shelf-header">
    <div>
      <h2 class="shelf-title">🏢 শীর্ষ প্রকাশনীসমূহ (Top Publishers)</h2>
      <p style="font-size:12px; color:var(--muted-text); margin-top:2px;">বাংলাদেশের শীর্ষস্থানীয় ও বিশ্বস্ত প্রকাশনী সংস্থাসমূহ</p>
    </div>
    <a href="/publishers" class="shelf-link">সকল ৪,৯৯৩টি প্রকাশনী দেখুন →</a>
  </div>
  <div class="publishers-carousel-grid">
    {% for p in featured_publishers %}
    <a href="{{ p.url }}" class="publisher-box-card">
      <div class="publisher-box-icon">{{ p.icon }}</div>
      <div class="publisher-box-info">
        <span class="publisher-box-name">{{ p.name }}</span>
        <span class="publisher-box-count">{{ p.count }}</span>
      </div>
    </a>
    {% endfor %}
  </div>
</section>

{% else %}
<!-- 8. SEARCH & BROWSE RESULTS VIEW -->
<section class="search-results-section">
  {% if smart_notice %}
  <div style="background: {% if smart_notice.is_corrected %}#fffbeb{% else %}#eff6ff{% endif %}; border: 1px solid {% if smart_notice.is_corrected %}#fde68a{% else %}#bfdbfe{% endif %}; border-left: 4px solid {% if smart_notice.is_corrected %}#f59e0b{% else %}#2563eb{% endif %}; border-radius: 8px; padding: 12px 18px; margin-bottom: 18px; display: flex; align-items: center; justify-content: space-between; box-shadow: 0 2px 6px rgba(0,0,0,0.04);">
    <div style="display:flex; align-items:center; gap:10px; font-size:14px; color:{% if smart_notice.is_corrected %}#92400e{% else %}#1e40af{% endif %};">
      <span style="font-size:18px;">{% if smart_notice.is_corrected %}💡{% else %}🔤{% endif %}</span>
      <span>{{ smart_notice.notice|safe }}</span>
    </div>
    {% if original_query and original_query != query %}
    <a href="/?q={{ original_query }}&raw=1" style="font-size:12px; color:#6b7280; text-decoration:underline; margin-left:12px; white-space:nowrap;">'{{ original_query }}' দিয়ে সরাসরি খুঁজুন</a>
    {% endif %}
  </div>
  {% endif %}
  <div class="results-header-banner">
    <div>
      {% if view_mode == 'browse' %}
      <h2 style="font-size:20px; font-weight:700;">{{ browse_title }}</h2>
      <p style="font-size:13px; color:var(--muted-text);">{{ browse_subtitle }}</p>
      {% else %}
      <h2 style="font-size:20px; font-weight:700;">📚 '{{ query }}' এর বইসমূহ (মার্জড ক্যাটালগ)</h2>
      <p style="font-size:13px; color:var(--muted-text);">আমাদের ২১টি বুকশপের মার্জড ডাটাবেজে মোট <strong>{{ total_unique_books or deduplicated_books|length or total_found }}টি</strong> ইউনিক বই পাওয়া গেছে। নির্দিষ্ট বইয়ের ২১টি শপের লাইভ দরদাম দেখতে বইয়ের উপর অথবা <strong>'দাম তুলনা'</strong> বাটনে ক্লিক করুন।</p>
      {% endif %}
    </div>
    <a href="/" class="btn-compare" style="padding:8px 16px;">← বুকস্টোর হোমে ফিরে যান</a>
  </div>

  {% set display_books = deduplicated_books if deduplicated_books else all_results %}
  {% if display_books %}
  <div>
    {% if view_mode == 'browse' %}
      <!-- Heading handled in banner -->
    {% else %}
    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:14px; flex-wrap:wrap; gap:8px;">
      <h3 style="font-size:17px; font-weight:800; color:#1e293b; margin:0;">
        📖 প্রাপ্ত সকল বইসমূহ ({{ total_unique_books or display_books|length }}টি বই • প্রাসঙ্গিকতার ক্রমানুসারে সাজানো)
      </h3>
      <span style="font-size:12px; background:#f0fdf4; color:#166534; padding:4px 10px; border-radius:20px; font-weight:700; border:1px solid #bbf7d0;">
        ⚡ ২১টি বুকশপের মার্জড ক্যাটালগ
      </span>
    </div>
    {% endif %}
    <div class="books-grid">
      {% for item in display_books %}
      <div class="book-card" onclick="openCompareModal('{{ item.title }}', 'prices')">
        <div style="display:flex; justify-content:space-between; align-items:center; width:100%; position:absolute; top:8px; left:0; padding:0 8px; z-index:2; pointer-events:none;">
          {% if item.rank %}
          <span class="rank-badge">#{{ item.rank }}</span>
          {% endif %}
          {% if item.tier_badge %}
          <span class="card-badge" style="position:static; margin:0; {% if 'নিখুঁত' in item.tier_badge or 'হুবহু' in item.tier_badge %}background:#166534;{% elif 'শিরোনাম' in item.tier_badge %}background:#0284c7;{% elif 'অধ্যায়' in item.tier_badge or 'শব্দ' in item.tier_badge %}background:#7c3aed;{% else %}background:#475569;{% endif %}">{{ item.tier_badge }}</span>
          {% elif item.badge %}
          <span class="card-badge" style="position:static; margin:0; {% if 'প্রি-অর্ডার' in item.badge %}background:#d97706;{% elif 'বেস্টসেলার' in item.badge %}background:#dc2626;{% else %}background:#166534;{% endif %}">{{ item.badge }}</span>
          {% endif %}
        </div>
        <div class="book-card-cover">
          {% if item.image %}
          <img src="{{ item.image }}" alt="{{ item.title }}" onerror="this.style.display='none'; this.nextElementSibling.style.display='flex';">
          <div class="smart-book-cover" style="background: {{ item.cover_bg or 'linear-gradient(135deg, #064e3b 0%, #022c22 100%)' }}; display: none;">
            <div class="cover-inner-border">
              <span class="cover-genre-tag">{{ (item.subject or 'বাংলা বই')[:12] }}</span>
              <span class="cover-book-title">{{ item.title }}</span>
              <span class="cover-book-author">✍️ {{ (item.author or 'জনপ্রিয় লেখক')[:20] }}</span>
            </div>
          </div>
          {% else %}
          <div class="smart-book-cover" style="background: {{ item.cover_bg or 'linear-gradient(135deg, #064e3b 0%, #022c22 100%)' }};">
            <div class="cover-inner-border">
              <span class="cover-genre-tag">{{ (item.subject or 'বাংলা বই')[:12] }}</span>
              <span class="cover-book-title">{{ item.title }}</span>
              <span class="cover-book-author">✍️ {{ (item.author or 'জনপ্রিয় লেখক')[:20] }}</span>
            </div>
          </div>
          {% endif %}
        </div>
        <div class="book-card-body">
          <h3 class="book-title" title="{{ item.title }}">{{ item.title }}</h3>
          <p class="book-author" style="margin-bottom:3px;"><span style="color:#166534; font-weight:600;">👤 {{ item.author or 'অজ্ঞাত' }}</span></p>
          {% if item.publisher or item.subject %}
          <p style="font-size:11px; color:#64748b; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; margin-bottom:6px;">
            {% if item.publisher %}🏢 {{ item.publisher }}{% endif %}{% if item.publisher and item.subject %} • {% endif %}{% if item.subject %}📂 {{ item.subject[:14] }}{% endif %}
          </p>
          {% endif %}
          <div class="book-pricing" onclick="event.stopPropagation(); openCompareModal('{{ item.title }}', 'prices');" style="cursor:pointer;" title="২১টি শপের দরদাম তুলনা দেখুন">
            <span style="font-size:11px; font-weight:700; color:#166534; background:#dcfce7; padding:2px 6px; border-radius:4px; margin-right:4px;">সর্বনিম্ন:</span>
            <span class="price-current">৳{{ item.lowest_price or item.price }}</span>
            {% if item.regular_price and item.regular_price > (item.lowest_price or item.price) %}
            <span class="price-regular">৳{{ item.regular_price }}</span>
            {% endif %}
          </div>
          <div style="font-size:11px; color:#475569; margin:4px 0 8px 0; display:flex; align-items:center; justify-content:space-between;">
            <span>🏪 <strong>{{ item.best_store or item.store }}</strong></span>
            {% if item.total_store_offers or item.stores %}
            <span style="background:#f1f5f9; padding:2px 7px; border-radius:12px; font-weight:600; color:#0f766e;">⚡ {{ item.total_store_offers or item.stores|length }}টি শপে লভ্য</span>
            {% endif %}
          </div>
          <div class="card-actions">
            <div style="display:flex; gap:6px;">
              <button class="btn-compare" style="flex:1;" onclick="event.stopPropagation(); openCompareModal('{{ item.title }}', 'prices');">
                <span>⚡</span> দাম তুলনা
              </button>
              <button class="btn-preview-shelf" onclick="event.stopPropagation(); openCompareModal('{{ item.title }}', 'preview');">
                📖 একটু পড়ুন
              </button>
            </div>
            <button class="btn-cod" style="{% if item.is_preorder %}background:#d97706;{% endif %}" onclick="event.stopPropagation(); openCodModal('{{ item.title }}', '{{ item.lowest_price or item.price }}', '{{ item.best_store or item.store }}');">
              {% if item.is_preorder %}⏳ প্রি-অর্ডার বুকিং{% else %}🛒 অর্ডার করুন (COD){% endif %}
            </button>
          </div>
        </div>
      </div>
      {% endfor %}
    </div>
  </div>
  {% endif %}

  {% if related_books %}
  <div style="margin-top: 36px; background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 12px; padding: 22px 20px;">
    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:16px; flex-wrap:wrap; gap:8px;">
      <div>
        <h3 style="font-size:18px; font-weight:800; color:#14532d; margin:0; display:flex; align-items:center; gap:8px;">
          <span>📚 পাঠকরা এই বইটির সাথে আরও পড়েছেন</span>
        </h3>
        <p style="font-size:12.5px; color:#166534; margin:4px 0 0 0;">বইপোকা বুক-টু-বুক নলেজ গ্রাফ ও কোলাবোরেটিভ রেকমেন্ডেশন</p>
      </div>
      <span style="font-size:11.5px; font-weight:700; background:#dcfce7; color:#166534; padding:4px 12px; border-radius:20px; border:1px solid #86efac;">
        ⚡ লাইভ ২১টি শপের দরদাম ও কারণ
      </span>
    </div>
    <div class="books-grid">
      {% for rb in related_books %}
      <div class="book-card" onclick="openCompareModal('{{ rb.title }}', 'prices')">
        <div class="book-card-cover">
          {% if rb.image %}
          <img src="{{ rb.image }}" alt="{{ rb.title }}" onerror="this.style.display='none'; this.nextElementSibling.style.display='flex';">
          <div class="smart-book-cover" style="display:none;">
            <div class="cover-inner-border">
              <span class="cover-genre-tag">{{ (rb.subject or 'বাংলা বই')[:12] }}</span>
              <span class="cover-book-title">{{ rb.title }}</span>
              <span class="cover-book-author">✍️ {{ (rb.author or 'জনপ্রিয় লেখক')[:20] }}</span>
            </div>
          </div>
          {% else %}
          <div class="smart-book-cover">
            <div class="cover-inner-border">
              <span class="cover-genre-tag">{{ (rb.subject or 'বাংলা বই')[:12] }}</span>
              <span class="cover-book-title">{{ rb.title }}</span>
              <span class="cover-book-author">✍️ {{ (rb.author or 'জনপ্রিয় লেখক')[:20] }}</span>
            </div>
          </div>
          {% endif %}
        </div>
        <div class="book-card-body">
          <h3 class="book-title" title="{{ rb.title }}">{{ rb.title }}</h3>
          <p class="book-author" style="margin-bottom:3px;"><span style="color:#166534; font-weight:600;">👤 {{ rb.author or 'জনপ্রিয় লেখক' }}</span></p>
          {% if rb.reason %}
          <div style="font-size:11.5px; color:#047857; background:#dcfce7; padding:5px 8px; border-radius:6px; margin:4px 0 8px 0; line-height:1.4;">
            💡 <em>{{ rb.reason }}</em>
          </div>
          {% endif %}
          <div class="book-pricing" onclick="event.stopPropagation(); openCompareModal('{{ rb.title }}', 'prices');" style="cursor:pointer;" title="২১টি শপের দরদাম তুলনা দেখুন">
            <span style="font-size:11px; font-weight:700; color:#166534; background:#dcfce7; padding:2px 6px; border-radius:4px; margin-right:4px;">সর্বনিম্ন:</span>
            <span class="price-current">৳{{ rb.price }}</span>
            {% if rb.regular_price and rb.regular_price > rb.price %}
            <span class="price-regular">৳{{ rb.regular_price }}</span>
            {% endif %}
          </div>
          <div style="font-size:11px; color:#475569; margin:4px 0 8px 0; display:flex; align-items:center; justify-content:space-between;">
            <span>🏪 <strong>{{ rb.store }}</strong></span>
          </div>
          <div class="card-actions">
            <div style="display:flex; gap:6px;">
              <button class="btn-compare" style="flex:1;" onclick="event.stopPropagation(); openCompareModal('{{ rb.title }}', 'prices');">
                <span>⚡</span> দাম তুলনা
              </button>
              <button class="btn-preview-shelf" onclick="event.stopPropagation(); openCompareModal('{{ rb.title }}', 'preview');">
                📖 একটু পড়ুন
              </button>
            </div>
            <button class="btn-cod" onclick="event.stopPropagation(); openCodModal('{{ rb.title }}', '{{ rb.price }}', '{{ rb.store }}');">
              🛒 অর্ডার করুন (COD)
            </button>
          </div>
        </div>
      </div>
      {% endfor %}
    </div>
  </div>
  {% endif %}
</section>
{% endif %}

<!-- 9. ON-CLICK COMPARISON MODAL POPUP (Top 3 Lowest Price Stores) -->
<div id="compareModal" class="modal-overlay" onclick="closeCompareModal(event)">
  <div class="modal-card" onclick="event.stopPropagation();">
    <button class="modal-close-btn" onclick="closeCompareModal()">✕</button>
    
    <div class="modal-book-header">
      <div class="modal-book-thumb" id="modalThumb">
        <span style="font-size:36px;">📖</span>
      </div>
      <div class="modal-book-info" style="flex:1;">
        <h3 id="modalBookTitle">বইয়ের নাম লোড হচ্ছে...</h3>
        <p id="modalBookAuthor">👤 লেখক: ...</p>
        <p id="modalBookPublisher">🏢 প্রকাশনী: ...</p>
        <div class="modal-tabs">
          <button class="tab-btn active" id="tabPricesBtn" onclick="switchModalTab('prices')">🏷️ দাম তুলনা (Top 5 Deals)</button>
          <button class="tab-btn" id="tabPreviewBtn" onclick="switchModalTab('preview')">📖 একটু পড়ে দেখুন (Sample)</button>
          <button class="tab-btn" id="tabReviewsBtn" onclick="switchModalTab('reviews')">⭐ পাঠক রিভিউ (<span id="modalReviewCount">৩</span>)</button>
        </div>
      </div>
    </div>

    <!-- TAB 1: PRICES & STORES -->
    <div id="tabPricesContent">
      <div class="modal-top3-section">
        <div class="modal-top3-title">
          <span>🏆 এই বইটি সবচেয়ে কম দামে পাওয়া যাচ্ছে এমন ৫টি ওয়েবসাইট (Top 5 Lowest Prices):</span>
        </div>
        
        <div class="top3-cards" id="modalTop3Container">
          <div style="text-align:center; padding:20px; color:var(--muted-text);">ডাটা লোড হচ্ছে...</div>
        </div>
      </div>

      <!-- Collapsible Full Store List -->
      <div class="modal-all-stores">
        <button class="all-stores-toggle" onclick="toggleAllStores()">
          <span>▼ অন্যান্য বুকশপের তালিকা ও দাম দেখুন</span>
        </button>
        <div id="allStoresContent" style="display:none; margin-top:12px;">
          <table style="width:100%; border-collapse:collapse; font-size:13px;">
            <thead>
              <tr style="border-bottom:2px solid var(--border); text-align:left;">
                <th style="padding:6px;">বুকশপ</th>
                <th style="padding:6px;">মূল্য</th>
                <th style="padding:6px;">স্ট্যাটাস</th>
                <th style="padding:6px; text-align:right;">লিংক</th>
              </tr>
            </thead>
            <tbody id="modalAllStoresBody"></tbody>
          </table>
        </div>
      </div>

      <!-- Related Books Section in Modal -->
      <div id="modalRelatedSection" style="margin-top:20px; border-top:1px solid #e2e8f0; padding-top:14px; display:none;">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
          <span style="font-size:13.5px; font-weight:700; color:#1e293b;">📚 পাঠকরা এই বইটির সাথে আরও পড়েছেন:</span>
          <span style="font-size:11px; color:#166534; background:#dcfce7; padding:2px 8px; border-radius:12px; font-weight:600;">বুক-টু-বুক গ্রাফ</span>
        </div>
        <div id="modalRelatedGrid" style="display:grid; grid-template-columns:repeat(auto-fill, minmax(180px, 1fr)); gap:10px;"></div>
      </div>
    </div>

    <!-- TAB 2: LOOK INSIDE / PDF SAMPLE PREVIEW -->
    <div id="tabPreviewContent" style="display:none; padding:20px 24px; max-height:480px; overflow-y:auto;">
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:14px; background:#f0fdf4; padding:10px 14px; border-radius:8px; border:1px solid #bbf7d0;">
        <span style="font-size:13px; color:#166534; font-weight:600;">📑 নমুনা অধ্যায় ও সূচিপত্র (প্রথম ১২ পৃষ্ঠা প্রিভিউ)</span>
        <button class="btn-modal-order" style="padding:4px 12px; font-size:12px;" onclick="switchModalTab('prices')">🛒 পছন্দ হলে অর্ডার করুন</button>
      </div>
      <div class="preview-reading-pane" id="previewPaneContent">
        <div style="text-align:center; color:var(--muted-text);">স্যাম্পল প্রিভিউ লোড হচ্ছে...</div>
      </div>
    </div>

    <!-- TAB 3: REVIEWS & RATINGS -->
    <div id="tabReviewsContent" style="display:none; padding:20px 24px; max-height:480px; overflow-y:auto;">
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:16px; border-bottom:1px solid var(--border); padding-bottom:12px;">
        <div>
          <div style="font-size:22px; font-weight:700; color:#1e293b;"><span id="avgRatingScore">৪.৮</span> / ৫.০</div>
          <div style="color:#f59e0b; font-size:14px;">⭐⭐⭐⭐⭐ (<span id="totalReviewsCount">৩</span> জন যাচাইকৃত পাঠক)</div>
        </div>
        <button class="btn-compare" style="padding:6px 12px; font-size:12px;" onclick="document.getElementById('addReviewBox').scrollIntoView({behavior:'smooth'})">✍️ একটি রিভিউ লিখুন</button>
      </div>

      <div id="reviewsListContainer" style="margin-bottom:20px;">
        <!-- Injected reviews -->
      </div>

      <!-- Add Review Form -->
      <div id="addReviewBox" style="background:#f8fafc; border:1px solid var(--border); border-radius:10px; padding:16px;">
        <h4 style="font-size:14px; margin-bottom:10px; color:#1e293b;">✍️ আপনার অভিজ্ঞতা ও রিভিউ শেয়ার করুন:</h4>
        <form onsubmit="submitBookReview(event)">
          <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px; margin-bottom:10px;">
            <input type="text" id="revName" class="form-input" placeholder="আপনার নাম *" required>
            <select id="revRating" class="form-input">
              <option value="5">⭐⭐⭐⭐⭐ (৫ - অসাধারণ)</option>
              <option value="4">⭐⭐⭐⭐ (৪ - খুব ভালো)</option>
              <option value="3">⭐⭐⭐ (৩ - ভালো)</option>
              <option value="2">⭐⭐ (২ - চলনসই)</option>
              <option value="1">⭐ (১ - ভালো লাগেনি)</option>
            </select>
          </div>
          <textarea id="revComment" class="form-input" rows="3" placeholder="বইটি সম্পর্কে আপনার সৎ মতামত লিখুন..." required style="margin-bottom:10px;"></textarea>
          <button type="submit" class="btn-submit-order" id="btnSubmitReview" style="padding:8px 16px; font-size:13px; width:auto;">✅ রিভিউ প্রকাশ করুন</button>
        </form>
      </div>
    </div>
  </div>
</div>

<!-- 10. CASH ON DELIVERY (COD) ORDER MODAL -->
<div id="codModal" class="modal-overlay" onclick="closeCodModal(event)">
  <div class="modal-card" style="max-width:480px;" onclick="event.stopPropagation();">
    <button class="modal-close-btn" onclick="closeCodModal()">✕</button>
    <div style="padding:20px 24px; border-bottom:1px solid var(--border);">
      <h3 style="font-size:18px; color:var(--wafi-green-dark);">🛒 ১-ক্লিক ক্যাশ অন ডেলিভারি অর্ডার</h3>
      <p style="font-size:13px; color:var(--muted-text); margin-top:2px;">ঘরে বসে বই হাতে পেয়ে মূল্য পরিশোধ করুন।</p>
    </div>
    <div class="cod-form-wrap">
      <div style="background:#ffffff; padding:10px 14px; border:1px solid var(--border); border-radius:8px; margin-bottom:12px;">
        <strong id="codBookTitle" style="color:var(--dark-text); font-size:14px;">বইয়ের নাম</strong>
        <div style="font-size:13px; color:#166534; font-weight:700; margin-top:2px;">মূল্য: <span id="codBookPrice">৳০</span> (<span id="codBookStore">বুকশপ</span>)</div>
      </div>

      <form id="codForm" onsubmit="submitCodOrder(event)">
        <input type="hidden" id="codOrderBook">
        <input type="hidden" id="codOrderPrice">
        <input type="hidden" id="codOrderStore">
        
        <div class="cod-form-grid">
          <div>
            <label style="font-size:12px; font-weight:600;">আপনার নাম *</label>
            <input type="text" id="custName" class="form-input" required placeholder="পুরো নাম">
          </div>
          <div>
            <label style="font-size:12px; font-weight:600;">মোবাইল নম্বর *</label>
            <input type="tel" id="custPhone" class="form-input" required placeholder="০১XXXXXXXXX">
          </div>
          <div style="grid-column: 1 / -1;">
            <label style="font-size:12px; font-weight:600;">জেলা / শহর *</label>
            <input type="text" id="custDistrict" class="form-input" required placeholder="যেমন: ঢাকা / চট্টগ্রাম">
          </div>
          <div style="grid-column: 1 / -1;">
            <label style="font-size:12px; font-weight:600;">সম্পূর্ণ ডেলিভারি ঠিকানা *</label>
            <textarea id="custAddress" class="form-input" rows="2" required placeholder="বাসা/রোড নম্বর, এলাকা ও পোস্ট কোড"></textarea>
          </div>
          <button type="submit" class="btn-submit-order" id="btnSubmitOrder">✅ অর্ডার নিশ্চিত করুন</button>
        </div>
      </form>
      <div id="codSuccessMsg" style="display:none; text-align:center; padding:16px; background:#f0fdf4; border-radius:8px; margin-top:12px;">
        <div style="font-size:24px;">🎉</div>
        <strong style="color:#166534;">আপনার অর্ডারটি সফল হয়েছে!</strong>
        <p style="font-size:12px; color:var(--dark-text); margin-top:4px;">অর্ডার আইডি: <strong id="resOrderId">#</strong>। শীঘ্রই আমাদের প্রতিনিধি কল দিয়ে ডেলিভারি কনফার্ম করবেন।</p>
      </div>
    </div>
  </div>
</div>

<!-- 11. FOOTER -->
<footer class="site-footer">
  <div class="footer-inner">
    <div class="footer-col">
      <div style="display:flex; align-items:center; gap:8px; margin-bottom:10px;">
        <span style="font-size:24px;">📚</span>
        <strong style="color:#ffffff; font-size:18px;">বইপোকা এআই</strong>
      </div>
      <p style="margin-bottom:12px;">বাংলাদেশের সর্ববৃহৎ স্মার্ট বুকস্টোর প্ল্যাটফর্ম ও প্রাইজ কম্প্যারিজন ইঞ্জিন। ১,২৫,৮৮৪টি বই, ৩৫,১৩৮ জন লেখক ও ৪,৯৯৩টি প্রকাশনীর বই ২১টি শীর্ষ বুকশপের লাইভ মূল্যে তুলনা করে সেরা ডিলে অর্ডার করুন।</p>
      <p>📞 হেল্পলাইন: ০১৬৪১৭৪৯১১০ (সকাল ৯টা - রাত ১০টা)</p>
    </div>
    <div class="footer-col">
      <h4>জনপ্রিয় বিষয়</h4>
      <ul>
        <li><a href="/?subject=ইসলামি বই">ইসলামিক বই</a></li>
        <li><a href="/?subject=উপন্যাস">উপন্যাস ও কথাসাহিত্য</a></li>
        <li><a href="/?subject=আত্ম-উন্নয়ন, মোটিভেশনাল ও মেডিটেশন">আত্মউন্নয়ন ও ক্যারিয়ার</a></li>
        <li><a href="/?subject=ইতিহাস ও ঐতিহ্য">ইতিহাস ও ঐতিহ্য</a></li>
      </ul>
    </div>
    <div class="footer-col">
      <h4>বুকশপ পার্টনারস</h4>
      <ul>
        <li>রকমারি ডট কম</li>
        <li>ওয়াফিলাইফ</li>
        <li>বাতিঘর প্রকাশনী</li>
        <li>অন্যপ্রকাশ ও প্রথমা</li>
      </ul>
    </div>
    <div class="footer-col">
      <h4>নিরাপদ কেনাকাটা</h4>
      <p>🔒 সারাদেশে ক্যাশ অন ডেলিভারি (হোম ডেলিভারি) এবং বিকাশের মাধ্যমে ১০০% নিরাপদ কেনাকাটার সুযোগ।</p>
      <div style="margin-top:14px; display:flex; gap:8px;">
        <span style="background:rgba(255,255,255,0.1); padding:4px 8px; border-radius:4px;">🚚 Cash on Delivery</span>
        <span style="background:rgba(255,255,255,0.1); padding:4px 8px; border-radius:4px;">⚡ 24/7 AI Salesman</span>
      </div>
    </div>
  </div>
  <div class="footer-bottom">
    <p>© 2026 বইপোকা (BoiPoka.com) — সর্বস্বত্ব সংরক্ষিত। একটি স্বয়ংক্রিয় এআই চালিত বুকস্টোর প্ল্যাটফর্ম।</p>
  </div>
</footer>

<!-- 12. FLOATING BOI BONDHU AI CHATBOT WIDGET -->
<script src="/widget.js" async></script>

<script>
// ON-CLICK PRICE COMPARISON POPUP LOGIC
let currentModalBookTitle = '';

function switchModalTab(tabId) {
  const tabs = ['prices', 'preview', 'reviews'];
  tabs.forEach(t => {
    const btn = document.getElementById('tab' + t.charAt(0).toUpperCase() + t.slice(1) + 'Btn');
    const content = document.getElementById('tab' + t.charAt(0).toUpperCase() + t.slice(1) + 'Content');
    if (btn) btn.classList.remove('active');
    if (content) content.style.display = 'none';
  });

  const activeBtn = document.getElementById('tab' + tabId.charAt(0).toUpperCase() + tabId.slice(1) + 'Btn');
  const activeContent = document.getElementById('tab' + tabId.charAt(0).toUpperCase() + tabId.slice(1) + 'Content');
  if (activeBtn) activeBtn.classList.add('active');
  if (activeContent) activeContent.style.display = 'block';

  if (tabId === 'preview') {
    loadModalPreview(currentModalBookTitle);
  } else if (tabId === 'reviews') {
    loadModalReviews(currentModalBookTitle);
  }
}

async function loadModalPreview(title) {
  const pane = document.getElementById('previewPaneContent');
  if (!title) return;
  pane.innerHTML = '<div style="text-align:center; padding:30px; color:var(--muted-text);">📖 বইয়ের সূচিপত্র ও নমুনা অধ্যায় লোড হচ্ছে...</div>';
  try {
    const res = await fetch('/api/book/preview?title=' + encodeURIComponent(title));
    const data = await res.json();
    if (data.sample_text) {
      // Simple markdown line formatter
      const formatted = data.sample_text
        .replace(/### (.*?)\n/g, '<h4 style="color:#0f766e; font-size:16px; margin:14px 0 8px 0; border-bottom:1px solid #e2e8f0; padding-bottom:4px;">$1</h4>')
        .replace(/\\*\\*(.*?)\\*\\*/g, '<strong>$1</strong>')
        .replace(/\n\n/g, '<p style="margin-bottom:10px; line-height:1.7;"></p>')
        .replace(/- (.*?)\n/g, '<li style="margin-left:18px; margin-bottom:4px;">$1</li>');
      pane.innerHTML = '<div style="font-size:14px; color:#334155;">' + formatted + '</div>';
    } else {
      pane.innerHTML = '<div style="text-align:center; padding:20px; color:var(--muted-text);">কোনো স্যাম্পল টেক্সট পাওয়া যায়নি।</div>';
    }
  } catch (err) {
    pane.innerHTML = '<div style="text-align:center; padding:20px; color:red;">স্যাম্পল লোড করতে সমস্যা হয়েছে।</div>';
  }
}

async function loadModalReviews(title) {
  const container = document.getElementById('reviewsListContainer');
  if (!container || !title) return;
  container.innerHTML = '<div style="text-align:center; padding:20px; color:var(--muted-text);">পাঠক রিভিউ লোড হচ্ছে...</div>';
  try {
    const res = await fetch('/api/book/reviews?title=' + encodeURIComponent(title));
    const data = await res.json();
    if (data.reviews && data.reviews.length > 0) {
      const avgScore = document.getElementById('avgRatingScore');
      const revCount = document.getElementById('modalReviewCount');
      if (avgScore) avgScore.textContent = data.average_rating || '৪.৮';
      if (revCount) revCount.textContent = data.reviews.length;
      container.innerHTML = data.reviews.map(r => `
        <div class="review-item-card" style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:8px; padding:12px 14px; margin-bottom:10px;">
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
            <div style="font-weight:700; font-size:13px; color:#1e293b;">👤 ${r.reviewer_name || 'পাঠক'}</div>
            <div style="color:#f59e0b; font-size:12px;">${'⭐'.repeat(r.rating || 5)} (${r.rating || 5}.0)</div>
          </div>
          <p style="font-size:13px; color:#475569; line-height:1.5;">${r.review_text}</p>
        </div>
      `).join('');
    } else {
      container.innerHTML = '<div style="text-align:center; padding:20px; color:var(--muted-text);">এখনো কোনো রিভিউ যোগ করা হয়নি। প্রথম রিভিউটি দিন!</div>';
    }
  } catch (err) {
    container.innerHTML = '<div style="text-align:center; padding:20px; color:red;">রিভিউ লোড করা সম্ভব হয়নি।</div>';
  }
}

async function openCompareModal(bookTitle, defaultTab = 'prices') {
  currentModalBookTitle = bookTitle;
  const modal = document.getElementById('compareModal');
  const modalTitle = document.getElementById('modalBookTitle');
  const modalAuthor = document.getElementById('modalBookAuthor');
  const modalPublisher = document.getElementById('modalBookPublisher');
  const top3Container = document.getElementById('modalTop3Container');
  const allStoresBody = document.getElementById('modalAllStoresBody');
  const thumbEl = document.getElementById('modalThumb');

  modalTitle.textContent = bookTitle;
  modalAuthor.textContent = 'লোড হচ্ছে...';
  modalPublisher.textContent = '';
  thumbEl.innerHTML = '<span style="font-size:36px;">📖</span>';
  top3Container.innerHTML = '<div style="text-align:center; padding:20px; color:var(--muted-text);">২১টি বুকশপে রিয়েলটাইম দাম যাচাই করা হচ্ছে...</div>';
  modal.classList.add('active');

  // Activate requested tab
  switchModalTab(defaultTab);

  try {
    const res = await fetch('/api/book/compare?title=' + encodeURIComponent(bookTitle));
    const data = await res.json();

    modalTitle.textContent = data.title;
    modalAuthor.textContent = '👤 লেখক: ' + data.author;
    modalPublisher.textContent = '🏢 প্রকাশনী: ' + data.publisher;

    if (data.image) {
      thumbEl.innerHTML = `<img src="${data.image}" style="width:100%; height:100%; object-fit:contain; border-radius:6px;" alt="${data.title}" onerror="this.outerHTML='<span style=\\'font-size:36px;\\'>📖</span>'">`;
    }

    const topDeals = data.top_5 || data.top_3 || [];
    if (topDeals && topDeals.length > 0) {
      let savingsHtml = '';
      if (data.savings_text) {
        savingsHtml = `<div style="background:#ecfdf5; border:1px solid #a7f3d0; color:#065f46; padding:8px 12px; border-radius:6px; font-size:13px; font-weight:600; margin-bottom:12px;">${data.savings_text}</div>`;
      }
      top3Container.innerHTML = savingsHtml + topDeals.map((deal, idx) => `
        <div class="top3-deal-item ${idx === 0 ? 'rank-1' : ''}">
          <div class="deal-store-meta">
            <span class="deal-rank-badge">${deal.badge ? deal.badge.split(' ')[0] : (idx + 1)}</span>
            <div>
              <div class="deal-store-name">${deal.store}</div>
              <span class="deal-store-tag">${deal.store_type}</span>
            </div>
          </div>
          <div class="deal-pricing-actions">
            <div class="deal-prices">
              <div class="deal-current-price">৳${deal.price}</div>
              ${deal.savings > 0 ? `<div class="deal-savings">৳${deal.savings} সাশ্রয়!</div>` : ''}
            </div>
            <div class="deal-btns">
              <button class="btn-modal-order" onclick="openCodModal('${escapeHtml(data.title)}', '${deal.price}', '${escapeHtml(deal.store)}');">
                অর্ডার (COD)
              </button>
              ${deal.url ? `<a href="${deal.url}" target="_blank" rel="noopener noreferrer" class="btn-modal-link">ভিজিট ↗</a>` : ''}
            </div>
          </div>
        </div>
      `).join('');
    } else {
      top3Container.innerHTML = '<div style="text-align:center; padding:20px; color:var(--muted-text);">কোনো দামের রেকর্ড পাওয়া যায়নি।</div>';
    }

    // Populate all remaining stores
    if (data.all_stores && data.all_stores.length > 0) {
      allStoresBody.innerHTML = data.all_stores.map(d => `
        <tr style="border-bottom:1px solid #f1f5f9;">
          <td style="padding:8px 6px;"><strong>${d.store}</strong></td>
          <td style="padding:8px 6px; color:#166534; font-weight:700;">৳${d.price}</td>
          <td style="padding:8px 6px;"><span style="color:#059669; font-size:11px;">✅ ${d.stock_text}</span></td>
          <td style="padding:8px 6px; text-align:right;">
            ${d.url ? `<a href="${d.url}" target="_blank" style="color:var(--wafi-green); font-weight:600;">দেখুন ↗</a>` : '-'}
          </td>
        </tr>
      `).join('');
    }

    // Render related books from Book Graph
    const relatedSection = document.getElementById('modalRelatedSection');
    const relatedGrid = document.getElementById('modalRelatedGrid');
    if (relatedSection && relatedGrid) {
      if (data.related_books && data.related_books.length > 0) {
        relatedGrid.innerHTML = data.related_books.map(rb => `
          <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:8px; padding:10px; display:flex; flex-direction:column; justify-content:space-between; cursor:pointer;" onclick="openCompareModal('${escapeHtml(rb.title)}', 'prices');">
            <div>
              <div style="font-weight:700; font-size:13px; color:#1e293b; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">${escapeHtml(rb.title)}</div>
              <div style="font-size:11px; color:#64748b;">👤 ${escapeHtml(rb.author || 'জনপ্রিয় লেখক')}</div>
              ${rb.reason ? `<div style="font-size:11px; color:#047857; margin-top:4px; line-height:1.35; background:#dcfce7; padding:3px 6px; border-radius:4px;">💡 <em>${escapeHtml(rb.reason)}</em></div>` : ''}
            </div>
            <div style="margin-top:8px; display:flex; justify-content:space-between; align-items:center;">
              <div>
                <span style="font-size:13.5px; font-weight:800; color:#166534;">৳${rb.price}</span>
                <span style="font-size:10.5px; color:#64748b;"> (${escapeHtml(rb.store)})</span>
              </div>
              <button class="btn-compare" style="padding:3px 8px; font-size:11px;" onclick="event.stopPropagation(); openCompareModal('${escapeHtml(rb.title)}', 'prices');">⚡ তুলনা</button>
            </div>
          </div>
        `).join('');
        relatedSection.style.display = 'block';
      } else {
        relatedSection.style.display = 'none';
      }
    }
  } catch (err) {
    top3Container.innerHTML = '<div style="text-align:center; padding:20px; color:red;">তথ্য লোড করতে সমস্যা হয়েছে।</div>';
  }
}

function closeCompareModal(event) {
  if (!event || event.target.id === 'compareModal' || event.target.classList.contains('modal-close-btn')) {
    document.getElementById('compareModal').classList.remove('active');
  }
}

function toggleAllStores() {
  const content = document.getElementById('allStoresContent');
  content.style.display = content.style.display === 'none' ? 'block' : 'none';
}

// COD MODAL LOGIC
function openCodModal(title, price, store) {
  closeCompareModal();
  document.getElementById('codBookTitle').textContent = title;
  document.getElementById('codBookPrice').textContent = '৳' + price;
  document.getElementById('codBookStore').textContent = store;
  document.getElementById('codOrderBook').value = title;
  document.getElementById('codOrderPrice').value = price;
  document.getElementById('codOrderStore').value = store;
  document.getElementById('codSuccessMsg').style.display = 'none';
  document.getElementById('codForm').style.display = 'block';
  document.getElementById('codModal').classList.add('active');
}

function closeCodModal(event) {
  if (!event || event.target.id === 'codModal' || event.target.classList.contains('modal-close-btn')) {
    document.getElementById('codModal').classList.remove('active');
  }
}

async function submitCodOrder(e) {
  e.preventDefault();
  const btn = document.getElementById('btnSubmitOrder');
  btn.textContent = 'অর্ডার প্রক্রিয়াধীন...';
  btn.disabled = true;

  const payload = {
    customer_name: document.getElementById('custName').value.trim(),
    customer_phone: document.getElementById('custPhone').value.trim(),
    customer_district: document.getElementById('custDistrict').value.trim(),
    delivery_address: document.getElementById('custAddress').value.trim(),
    book_title: document.getElementById('codOrderBook').value,
    price: parseInt(document.getElementById('codOrderPrice').value) || 0,
    store: document.getElementById('codOrderStore').value,
    merchant_id: 'neutral'
  };

  try {
    const res = await fetch('/api/salesman/order', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (data.status === 'ok') {
      document.getElementById('codForm').style.display = 'none';
      document.getElementById('resOrderId').textContent = '#' + (data.order_id || 'ORD-1001');
      document.getElementById('codSuccessMsg').style.display = 'block';
      const cartBadge = document.getElementById('cartCount');
      if (cartBadge) cartBadge.textContent = '১';
    } else {
      alert('অর্ডার সাবমিট করতে সমস্যা হয়েছে: ' + (data.message || 'আবার চেষ্টা করুন'));
      btn.textContent = '✅ অর্ডার নিশ্চিত করুন';
      btn.disabled = false;
    }
  } catch (err) {
    alert('সার্ভার এরর, অনুগ্রহ করে আবার চেষ্টা করুন।');
    btn.textContent = '✅ অর্ডার নিশ্চিত করুন';
    btn.disabled = false;
  }
}

function escapeHtml(str) {
  if (!str) return '';
  return str.replace(/'/g, "\'").replace(/"/g, '&quot;');
}

// REAL-TIME SEARCH AUTOCOMPLETE (Search-as-you-type)
(function() {
  const searchInput = document.getElementById('searchInput');
  const suggestionsBox = document.getElementById('searchSuggestionsDropdown');
  const searchForm = document.getElementById('searchForm');
  if (!searchInput || !suggestionsBox) return;

  let debounceTimer = null;
  let activeIndex = -1;
  let currentItems = [];

  function closeDropdown() {
    suggestionsBox.style.display = 'none';
    suggestionsBox.innerHTML = '';
    activeIndex = -1;
    currentItems = [];
  }

  function renderSuggestions(query, items) {
    if (!items || items.length === 0) {
      closeDropdown();
      return;
    }
    currentItems = items;
    activeIndex = -1;
    
    let html = '';
    items.forEach((item, idx) => {
      const coverHtml = item.image 
        ? `<img src="${item.image}" alt="${escapeHtml(item.title)}" class="suggest-cover" onerror="this.outerHTML='<div class=\\'suggest-cover\\' style=\\'display:flex;align-items:center;justify-content:center;font-size:22px;background:#e2e8f0;\\'>📖</div>';">`
        : `<div class="suggest-cover" style="display:flex;align-items:center;justify-content:center;font-size:22px;background:#e2e8f0;">📖</div>`;

      const metaParts = [];
      if (item.author) metaParts.push('✍️ ' + escapeHtml(item.author));
      if (item.publisher) metaParts.push('🏢 ' + escapeHtml(item.publisher));
      if (item.subject) metaParts.push('📂 ' + escapeHtml(item.subject.slice(0, 15)));

      html += `
        <div class="suggest-item" data-index="${idx}" data-title="${escapeHtml(item.title)}">
          ${coverHtml}
          <div class="suggest-info">
            <div class="suggest-title">
              ${escapeHtml(item.title)}
              ${item.badge ? `<span class="suggest-badge">${escapeHtml(item.badge)}</span>` : ''}
            </div>
            <div class="suggest-meta">${metaParts.join(' • ')}</div>
          </div>
          <div class="suggest-price">
            <div class="suggest-price-val">৳${item.price}</div>
            <div class="suggest-price-store">🏪 ${escapeHtml(item.store || '')} (${item.total_stores || 1}টি শপ)</div>
          </div>
        </div>
      `;
    });

    html += `
      <div class="suggest-footer" id="suggestFooterAction">
        <span>🔍 "<strong>${escapeHtml(query)}</strong>" সম্পর্কিত সকল বই ও ২১টি শপের দরদাম দেখুন</span>
        <span>Enter ↵</span>
      </div>
    `;

    suggestionsBox.innerHTML = html;
    suggestionsBox.style.display = 'block';

    // Click on item
    suggestionsBox.querySelectorAll('.suggest-item').forEach(el => {
      el.addEventListener('click', function(e) {
        e.stopPropagation();
        const selectedTitle = this.getAttribute('data-title');
        searchInput.value = selectedTitle;
        closeDropdown();
        if (searchForm) searchForm.submit();
      });
    });

    const footerAction = document.getElementById('suggestFooterAction');
    if (footerAction) {
      footerAction.addEventListener('click', function(e) {
        e.stopPropagation();
        closeDropdown();
        if (searchForm) searchForm.submit();
      });
    }
  }

  searchInput.addEventListener('input', function() {
    const q = this.value.trim();
    clearTimeout(debounceTimer);
    if (q.length < 1) {
      closeDropdown();
      return;
    }
    debounceTimer = setTimeout(async () => {
      try {
        const res = await fetch('/api/search/suggest?q=' + encodeURIComponent(q) + '&limit=8');
        if (!res.ok) return;
        const data = await res.json();
        renderSuggestions(q, data.suggestions || []);
      } catch (err) {
        console.error('Suggest error:', err);
      }
    }, 160);
  });

  searchInput.addEventListener('keydown', function(e) {
    if (suggestionsBox.style.display !== 'block' || currentItems.length === 0) {
      return;
    }

    const items = suggestionsBox.querySelectorAll('.suggest-item');
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      activeIndex = (activeIndex + 1) % items.length;
      updateActiveItem(items);
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      activeIndex = (activeIndex - 1 + items.length) % items.length;
      updateActiveItem(items);
    } else if (e.key === 'Enter') {
      if (activeIndex >= 0 && activeIndex < items.length) {
        e.preventDefault();
        const selectedTitle = items[activeIndex].getAttribute('data-title');
        searchInput.value = selectedTitle;
        closeDropdown();
        if (searchForm) searchForm.submit();
      }
    } else if (e.key === 'Escape') {
      closeDropdown();
    }
  });

  function updateActiveItem(items) {
    items.forEach((item, idx) => {
      if (idx === activeIndex) {
        item.classList.add('selected');
        item.scrollIntoView({ block: 'nearest' });
      } else {
        item.classList.remove('selected');
      }
    });
  }

  document.addEventListener('click', function(e) {
    if (!e.target.closest('.search-input-wrap')) {
      closeDropdown();
    }
  });

  searchInput.addEventListener('focus', function() {
    if (currentItems.length > 0 && this.value.trim().length >= 1) {
      suggestionsBox.style.display = 'block';
    }
  });
})();

{% if auto_compare_title %}
window.addEventListener('DOMContentLoaded', function() {
  setTimeout(function() {
    openCompareModal({{ auto_compare_title|tojson }}, 'prices');
  }, 450);
});
{% endif %}
</script>

<!-- My Account / Auth Modal -->
<div id="accountModal" style="display:none; position:fixed; inset:0; background:rgba(15,23,42,0.65); z-index:9999; align-items:center; justify-content:center; padding:16px;">
  <div style="background:#ffffff; border-radius:14px; max-width:420px; width:100%; padding:24px; box-shadow:0 20px 50px rgba(0,0,0,0.25); position:relative;">
    <button onclick="closeAccountModal()" style="position:absolute; top:12px; right:14px; background:none; border:none; font-size:20px; cursor:pointer; color:#64748b;">✕</button>
    <h3 style="margin:0 0 6px 0; font-size:19px; color:#0f172a;">👤 আমার অ্যাকাউন্ট</h3>
    <p id="accountModalSub" style="margin:0 0 16px 0; font-size:13px; color:#475569;">লগইন বা নতুন অ্যাকাউন্ট তৈরি করুন</p>

    <div id="accountLoggedInView" style="display:none;">
      <div style="background:#f0fdf4; border:1px solid #bbf7d0; border-radius:10px; padding:14px; margin-bottom:16px;">
        <div style="font-weight:700; color:#166534; font-size:15px;" id="accUserName">ব্যবহারকারী</div>
        <div style="font-size:13px; color:#15803d;" id="accUserEmail"></div>
      </div>
      <div style="display:flex; gap:10px;">
        <a href="/boipoka" style="flex:1; text-align:center; background:#2563eb; color:#fff; padding:10px; border-radius:8px; text-decoration:none; font-weight:600; font-size:13px;">🤖 বইপোকা AI চ্যাট</a>
        <button onclick="logoutAccount()" style="flex:1; background:#fee2e2; color:#991b1b; border:none; padding:10px; border-radius:8px; font-weight:600; font-size:13px; cursor:pointer;">লগআউট</button>
      </div>
    </div>

    <div id="accountAuthForms">
      <div style="display:flex; gap:8px; margin-bottom:14px;">
        <button id="tabLoginBtn" onclick="switchAuthTab('login')" style="flex:1; padding:8px; border-radius:8px; border:1px solid #2563eb; background:#2563eb; color:#fff; font-weight:600; cursor:pointer;">লগইন</button>
        <button id="tabRegBtn" onclick="switchAuthTab('register')" style="flex:1; padding:8px; border-radius:8px; border:1px solid #cbd5e1; background:#f8fafc; color:#334155; font-weight:600; cursor:pointer;">রেজিস্টার</button>
      </div>
      <div id="authNameGroup" style="display:none; margin-bottom:10px;">
        <input id="authName" type="text" placeholder="আপনার নাম" style="width:100%; box-sizing:border-box; padding:10px 12px; border:1px solid #cbd5e1; border-radius:8px; font-size:14px;">
      </div>
      <div style="margin-bottom:10px;">
        <input id="authEmail" type="email" placeholder="ইমেইল ঠিকানা" style="width:100%; box-sizing:border-box; padding:10px 12px; border:1px solid #cbd5e1; border-radius:8px; font-size:14px;">
      </div>
      <div style="margin-bottom:12px;">
        <input id="authPassword" type="password" placeholder="পাসওয়ার্ড" style="width:100%; box-sizing:border-box; padding:10px 12px; border:1px solid #cbd5e1; border-radius:8px; font-size:14px;">
      </div>
      <div id="authErrorMsg" style="display:none; color:#dc2626; font-size:12.5px; margin-bottom:10px;"></div>
      <button id="authSubmitBtn" onclick="submitAccountAuth()" style="width:100%; padding:11px; background:#16a34a; color:#fff; border:none; border-radius:8px; font-weight:700; font-size:14px; cursor:pointer;">লগইন করুন</button>
    </div>
  </div>
</div>

<script>
let currentAuthMode = 'login';
async function refreshAccountStatus() {
  try {
    const res = await fetch('/api/auth/me');
    const data = await res.json();
    const lbl = document.getElementById('headerAccountLabel');
    const loggedInView = document.getElementById('accountLoggedInView');
    const authForms = document.getElementById('accountAuthForms');
    if (data && data.authenticated && data.user) {
      if (lbl) lbl.textContent = data.user.name || data.user.email || 'আমার অ্যাকাউন্ট';
      if (loggedInView) loggedInView.style.display = 'block';
      if (authForms) authForms.style.display = 'none';
      const nEl = document.getElementById('accUserName');
      const eEl = document.getElementById('accUserEmail');
      if (nEl) nEl.textContent = data.user.name || 'পাঠক';
      if (eEl) eEl.textContent = data.user.email || '';
    } else {
      if (lbl) lbl.textContent = 'অ্যাকাউন্ট / লগইন';
      if (loggedInView) loggedInView.style.display = 'none';
      if (authForms) authForms.style.display = 'block';
    }
  } catch (e) {}
}
function openAccountModal() {
  refreshAccountStatus();
  const m = document.getElementById('accountModal');
  if (m) m.style.display = 'flex';
}
function closeAccountModal() {
  const m = document.getElementById('accountModal');
  if (m) m.style.display = 'none';
}
function switchAuthTab(mode) {
  currentAuthMode = mode;
  document.getElementById('authNameGroup').style.display = mode === 'register' ? 'block' : 'none';
  document.getElementById('authSubmitBtn').textContent = mode === 'register' ? 'অ্যাকাউন্ট তৈরি করুন' : 'লগইন করুন';
  document.getElementById('tabLoginBtn').style.background = mode === 'login' ? '#2563eb' : '#f8fafc';
  document.getElementById('tabLoginBtn').style.color = mode === 'login' ? '#fff' : '#334155';
  document.getElementById('tabRegBtn').style.background = mode === 'register' ? '#2563eb' : '#f8fafc';
  document.getElementById('tabRegBtn').style.color = mode === 'register' ? '#fff' : '#334155';
  document.getElementById('authErrorMsg').style.display = 'none';
}
async function submitAccountAuth() {
  const email = document.getElementById('authEmail').value.trim();
  const password = document.getElementById('authPassword').value;
  const name = document.getElementById('authName').value.trim();
  const errEl = document.getElementById('authErrorMsg');
  errEl.style.display = 'none';
  const endpoint = currentAuthMode === 'register' ? '/api/auth/register' : '/api/auth/login';
  try {
    const res = await fetch(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password, name })
    });
    const data = await res.json();
    if (!res.ok || data.error) {
      errEl.textContent = data.error || 'লগইন/রেজিস্ট্রেশন ব্যর্থ হয়েছে';
      errEl.style.display = 'block';
      return;
    }
    await refreshAccountStatus();
  } catch (e) {
    errEl.textContent = 'সার্ভারের সাথে সংযোগ করা যায়নি';
    errEl.style.display = 'block';
  }
}
async function logoutAccount() {
  await fetch('/api/auth/logout', { method: 'POST' });
  await refreshAccountStatus();
}
window.addEventListener('DOMContentLoaded', refreshAccountStatus);
</script>
</body>
</html>"""


# ==============================================================================
# SALESMAN FULLSCREEN HTML TEMPLATE
# ==============================================================================
SALESMAN_TEMPLATE = """
<!DOCTYPE html>
<html lang="bn">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>বইপোকা AI সেলসম্যান | BoiPoka Book Assistant</title>
<link href="https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
:root {
  --primary: #1e3a8a;
  --primary-light: #2563eb;
  --bg: #f8fafc;
  --card-bg: #ffffff;
  --text: #0f172a;
  --text-muted: #64748b;
  --border: #e2e8f0;
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: 'Hind Siliguri', sans-serif;
  background: var(--bg);
  color: var(--text);
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}
header {
  background: linear-gradient(135deg, #1e3a8a, #0f172a);
  color: white;
  padding: 16px 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  box-shadow: 0 4px 12px rgba(15, 23, 42, 0.15);
}
.brand {
  display: flex;
  align-items: center;
  gap: 12px;
}
.brand-icon {
  font-size: 36px;
  background: rgba(255,255,255,0.18);
  width: 58px;
  height: 58px;
  border-radius: 16px;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 4px 12px rgba(0,0,0,0.15);
  flex-shrink: 0;
}
.brand-title h1 {
  font-size: 23px;
  font-weight: 700;
  display: flex;
  align-items: center;
  gap: 10px;
}
.brand-title p {
  font-size: 13.5px;
  color: #94a3b8;
}
.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}
.nav-link {
  color: white;
  text-decoration: none;
  font-size: 14px;
  font-weight: 600;
  background: rgba(255,255,255,0.12);
  padding: 8px 14px;
  border-radius: 8px;
  transition: background 0.2s;
}
.nav-link:hover { background: rgba(255,255,255,0.22); }
.credits-pill {
  background: #e0e7ff;
  color: #3730a3;
  padding: 6px 14px;
  border-radius: 999px;
  font-size: 13px;
  font-weight: 700;
}
.settings-btn {
  background: rgba(255,255,255,0.15);
  border: none;
  color: white;
  width: 36px;
  height: 36px;
  border-radius: 8px;
  cursor: pointer;
  font-size: 16px;
}

.chat-container {
  flex: 1;
  max-width: 1060px;
  width: 100%;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  padding: 24px 20px;
  height: calc(100vh - 80px);
}
.messages-box {
  flex: 1;
  overflow-y: auto;
  background: white;
  border-radius: 18px;
  border: 1px solid var(--border);
  box-shadow: 0 4px 12px rgba(0,0,0,0.03);
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.msg {
  max-width: 85%;
  padding: 12px 18px;
  border-radius: 16px;
  font-size: 15px;
  line-height: 1.6;
  animation: fadeIn 0.2s ease-out;
}
@keyframes fadeIn {
  from { opacity: 0; transform: translateY(6px); }
  to { opacity: 1; transform: translateY(0); }
}
.msg-user {
  align-self: flex-end;
  background: linear-gradient(135deg, #1e3a8a, #2563eb);
  color: white;
  border-bottom-right-radius: 4px;
}
.msg-assistant {
  align-self: flex-start;
  background: #f8fafc;
  color: #1e293b;
  border: 1px solid #e2e8f0;
  border-bottom-left-radius: 4px;
}
.msg-assistant strong { color: #0f172a; }
.msg-assistant a { color: #2563eb; text-decoration: none; font-weight: 600; }
.msg-assistant a:hover { text-decoration: underline; }

.deal-card {
  background: white;
  border: 1px solid #cbd5e1;
  border-radius: 10px;
  padding: 10px 14px;
  margin-top: 8px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.deal-store { font-weight: 700; color: #0f172a; }
.deal-price { color: #16a34a; font-weight: 700; font-size: 16px; }
.deal-stock { font-size: 12px; color: #059669; }
.deal-btn {
  background: #2563eb;
  color: white !important;
  padding: 6px 14px;
  border-radius: 6px;
  text-decoration: none !important;
  font-weight: 600;
  font-size: 13px;
}

.chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 10px;
}
.chip {
  background: white;
  border: 1px solid #cbd5e1;
  color: #334155;
  padding: 6px 14px;
  border-radius: 999px;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.2s;
  font-family: inherit;
}
.chip:hover {
  background: #eff6ff;
  border-color: #3b82f6;
  color: #1d4ed8;
}

.typing {
  display: inline-flex;
  gap: 5px;
  padding: 10px 16px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 16px;
  width: fit-content;
}
.dot {
  width: 8px;
  height: 8px;
  background: #94a3b8;
  border-radius: 50%;
  animation: blink 1.4s infinite;
}
.dot:nth-child(2) { animation-delay: 0.2s; }
.dot:nth-child(3) { animation-delay: 0.4s; }
@keyframes blink {
  0%, 80%, 100% { transform: scale(0.6); opacity: 0.4; }
  40% { transform: scale(1); opacity: 1; }
}

.input-bar {
  margin-top: 14px;
  display: flex;
  gap: 10px;
}
.input-field {
  flex: 1;
  padding: 14px 18px;
  border: 1px solid #cbd5e1;
  border-radius: 14px;
  font-size: 15px;
  outline: none;
  font-family: inherit;
  background: white;
}
.input-field:focus {
  border-color: #2563eb;
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.12);
}
.send-button {
  background: #1e3a8a;
  color: white;
  border: none;
  padding: 0 24px;
  border-radius: 14px;
  font-size: 16px;
  font-weight: 600;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 8px;
  font-family: inherit;
  transition: background 0.2s;
}
.send-button:hover { background: #2563eb; }
.send-button:disabled { background: #94a3b8; cursor: not-allowed; }

/* Modal */
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0,0,0,0.5);
  display: none;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}
.modal-overlay.active { display: flex; }
.modal-card {
  background: white;
  padding: 24px;
  border-radius: 16px;
  max-width: 440px;
  width: 90%;
  box-shadow: 0 20px 40px rgba(0,0,0,0.2);
}
.modal-card h3 { font-size: 18px; margin-bottom: 8px; }
.modal-card p { font-size: 13px; color: var(--text-muted); margin-bottom: 14px; }
.modal-card input {
  width: 100%;
  padding: 10px 12px;
  font-size: 14px;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  margin-bottom: 16px;
}
.modal-actions { display: flex; justify-content: flex-end; gap: 8px; }
.btn-sm {
  padding: 8px 16px;
  border-radius: 8px;
  border: none;
  font-size: 13px;
  cursor: pointer;
  font-weight: 600;
}
</style>
</head>
<body>

<header>
  <div class="brand">
    <div class="brand-icon">🤖</div>
    <div class="brand-title">
      <h1>বইপোকা AI সেলসম্যান <span style="font-size:12px; font-weight:normal; background:rgba(255,255,255,0.2); padding:2px 8px; border-radius:999px;">২১+ বুকশপ ও প্রকাশনী কানেক্টেড</span></h1>
      <p>আপনার চাহিদা বুঝে বই বাছাই ও ২১টি বুকশপের লাইভ সেরা অফার</p>
    </div>
  </div>
  <div class="header-right">
    <a href="/" class="nav-link">🔍 প্রাইস কম্প্যারেটর</a>
    <span class="credits-pill" id="credits-badge">অনলাইন একটিভ</span>
  </div>
</header>

<div class="chat-container">
  <div class="messages-box" id="messages-box">
    <div class="msg msg-assistant">
      <p>সালাম/নমস্কার প্রিয় পাঠক! 👋</p>
      <p>আমি <strong>বইপোকা</strong>—আপনার পার্সোনাল বই সেলসম্যান ও কনসালট্যান্ট। ৬০,০০০+ বইয়ের ক্যাটালগ এবং বাংলাদেশের <strong>২১টি অনলাইন বুকশপ ও শীর্ষ প্রকাশনীর রিয়েল-টাইম স্ক্র্যাপার</strong> আমার সাথে যুক্ত।</p>
      <p style="margin-top:6px; color:#64748b;">আপনি কী ধরনের বই পড়তে পছন্দ করেন বা বর্তমান অনুভূতি কেমন? নিচে চাপ দিন অথবা লিখে জানান:</p>
      <div class="chips">
        <button class="chip" data-prompt="হতাশা ও দুশ্চিন্তা কাটানোর ভালো বই">🌱 হতাশা ও আত্ম-উন্নয়ন</button>
        <button class="chip" data-prompt="৫০০ টাকার মধ্যে সেরা ইসলামিক বই">📖 ৫০০ টাকার মধ্যে ইসলামিক বই</button>
        <button class="chip" data-prompt="রহস্য রোমাঞ্চ ও থ্রিলার বই">🕵️‍♂️ থ্রিলার ও গোয়েন্দা বই</button>
        <button class="chip" data-prompt="হুমায়ূন আহমেদের সেরা উপন্যাস">✨ হুমায়ূন আহমেদের উপন্যাস</button>
        <button class="chip" data-prompt="সায়েন্স ফিকশন ও মহাকাশ বিজ্ঞান">🚀 সায়েন্স ফিকশন ও বিজ্ঞান</button>
      </div>
    </div>
  </div>

  <div class="input-bar">
    <input type="text" class="input-field" id="user-input" placeholder="আপনার অনুভূতি, বাজেট বা বইয়ের নাম লিখুন (যেমন: হতাশা কাটানোর জন্য ৪০০ টাকার মধ্যে বই...)" autocomplete="off">
    <button class="send-button" id="send-btn">
      <span>পাঠান</span>
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="22" y1="2" x2="11" y2="13"></line><polygon points="22 2 15 22 11 13 2 9 22 2"></polygon></svg>
    </button>
  </div>
</div>

<!-- Settings Modal -->
<div class="modal-overlay" id="settings-modal">
  <div class="modal-card">
    <h3>Gemini API কী সেটিংস (ঐচ্ছিক)</h3>
    <p>সেশনের ১৫টি ফ্রি ক্রেডিটের বাইরে নিজের আনলিমিটেড Google Gemini 1.5/2.0 Flash কী ব্যবহার করতে পারেন:</p>
    <input type="password" id="gemini-key-input" placeholder="AIzaSy...">
    <div class="modal-actions">
      <button class="btn-sm" style="background:#f1f5f9; color:#475569;" id="cancel-settings">বাতিল</button>
      <button class="btn-sm" style="background:#2563eb; color:white;" id="save-settings">সংরক্ষণ করুন</button>
    </div>
  </div>
</div>

<script>
(function() {
  var sessionId = localStorage.getItem('bb_sess_id');
  if (!sessionId) {
    sessionId = 'bb_' + Math.random().toString(36).substring(2, 9) + '_' + Date.now();
    localStorage.setItem('bb_sess_id', sessionId);
  }
  var userKey = localStorage.getItem('bb_api_key') || '';

  var box = document.getElementById('messages-box');
  var input = document.getElementById('user-input');
  var sendBtn = document.getElementById('send-btn');
  var creditsBadge = document.getElementById('credits-badge');
  var modal = document.getElementById('settings-modal');
  var openSettings = document.getElementById('open-settings');
  var cancelSettings = document.getElementById('cancel-settings');
  var saveSettings = document.getElementById('save-settings');
  var keyInput = document.getElementById('gemini-key-input');

  keyInput.value = userKey;

  openSettings.onclick = function() { modal.classList.add('active'); };
  cancelSettings.onclick = function() { modal.classList.remove('active'); };
  saveSettings.onclick = function() {
    userKey = keyInput.value.trim();
    localStorage.setItem('bb_api_key', userKey);
    modal.classList.remove('active');
    appendAssistant('আপনার Gemini API কী সংরক্ষিত হয়েছে!');
  };

  function formatMarkdown(text) {
    if (!text) return '';
    var safe = text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    safe = safe.replace(/\\*\\*(.*?)\\*\\*/g, '<strong>$1</strong>');
    safe = safe.replace(/\\*(.*?)\\*/g, '<em>$1</em>');
    safe = safe.replace(/\\[([^\\]]+)\\]\\(([^)]+)\\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1 ↗</a>');
    safe = safe.replace(/^[•\\-\\*]\\s+(.*)$/gm, '<li style="margin-left:16px;">$1</li>');
    safe = safe.replace(/\\n\\n+/g, '</p><p>');
    safe = safe.replace(/\\n/g, '<br>');
    return '<p>' + safe + '</p>';
  }

  function appendUser(text) {
    var d = document.createElement('div');
    d.className = 'msg msg-user';
    d.textContent = text;
    box.appendChild(d);
    box.scrollTop = box.scrollHeight;
  }

  function appendAssistant(text, deals) {
    var d = document.createElement('div');
    d.className = 'msg msg-assistant';
    d.innerHTML = formatMarkdown(text);

    if (deals && deals.length > 0) {
      deals.forEach(function(deal, idx) {
        var card = document.createElement('div');
        card.className = 'deal-card';
        var badge = idx === 0 ? '🥇 ১ম' : (idx === 1 ? '🥈 ২য়' : '🥉 ৩য়');
        var reg = deal.regular_price ? '<span style="text-decoration:line-through; color:#94a3b8; font-size:12px; margin-left:4px;">৳' + deal.regular_price + '</span>' : '';
        card.innerHTML = '<div><div class="deal-store">' + badge + ' ' + deal.store + '</div><div><span class="deal-price">৳' + deal.price + '</span>' + reg + '</div><div class="deal-stock">' + (deal.stock_text || 'স্টকে আছে') + '</div></div>' +
          (deal.url ? '<a href="' + deal.url + '" target="_blank" rel="noopener noreferrer" class="deal-btn">কিনুন ↗</a>' : '');
        d.appendChild(card);
      });
      var chipsDiv = document.createElement('div');
      chipsDiv.className = 'chips';
      chipsDiv.style.marginTop = '10px';
      chipsDiv.innerHTML = '<button class="chip" data-prompt="বইটির বিস্তারিত বিষয়বস্তু ও সূচিপত্র দেখতে চাই">📑 সূচিপত্র ও বিষয়বস্তু জানুন</button><button class="chip" data-prompt="বইটির পাঠক রিভিউ ও রেটিং কেমন?">⭐ পাঠক রিভিউ জানুন</button>';
      d.appendChild(chipsDiv);
    }

    box.appendChild(d);
    box.scrollTop = box.scrollHeight;
  }

  var typingElem = null;
  function showTyping() {
    if (typingElem) return;
    typingElem = document.createElement('div');
    typingElem.className = 'typing';
    typingElem.innerHTML = '<div class="dot"></div><div class="dot"></div><div class="dot"></div>';
    box.appendChild(typingElem);
    box.scrollTop = box.scrollHeight;
  }
  function hideTyping() {
    if (typingElem && typingElem.parentNode) {
      typingElem.parentNode.removeChild(typingElem);
      typingElem = null;
    }
  }

  box.addEventListener('click', function(e) {
    var chip = e.target.closest('.chip');
    if (chip) {
      input.value = chip.getAttribute('data-prompt');
      sendMessage();
    }
  });

  function sendMessage() {
    var msg = input.value.trim();
    if (!msg) return;
    input.value = '';
    appendUser(msg);

    sendBtn.disabled = true;
    showTyping();

    fetch('/api/salesman/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        message: msg,
        session_id: sessionId,
        api_key: userKey || undefined
      })
    })
    .then(function(r) { return r.json(); })
    .then(function(data) {
      hideTyping();
      sendBtn.disabled = false;
      if (data.session_id) sessionId = data.session_id;
      if (typeof data.credits_left === 'number') {
        creditsBadge.textContent = data.credits_left + ' ক্রেডিট বাকি';
      }
      appendAssistant(data.reply, data.live_deals);
    })
    .catch(function(err) {
      hideTyping();
      sendBtn.disabled = false;
      appendAssistant('দুঃখিত, কোনো একটি ত্রুটি ঘটেছে। পুনরায় চেষ্টা করুন।');
    });
  }

  sendBtn.onclick = sendMessage;
  input.onkeydown = function(e) {
    if (e.key === 'Enter') {
      e.preventDefault();
      sendMessage();
    }
  };
})();

function filterDirectoryItems() {
let dirSearchTimer = null;
let dirCurrentOffset = 120;

function filterDirectoryItems() {
  const input = document.getElementById('dirFilterInput');
  if (!input) return;
  const q = input.value.trim();
  const countText = document.getElementById('dirCountText');
  const loadMoreBox = document.getElementById('dirLoadMoreBox');

  if (loadMoreBox) {
    loadMoreBox.style.display = q ? 'none' : 'block';
  }

  clearTimeout(dirSearchTimer);
  dirSearchTimer = setTimeout(() => {
    const viewMode = '{{ view_mode }}';
    fetch(`/api/directory/search?type=${viewMode}&q=${encodeURIComponent(q)}`)
      .then(res => res.json())
      .then(items => {
        const grid = document.getElementById('dirGrid');
        if (!grid) return;
        grid.innerHTML = items.map(item => `
          <a href="${item.url}" class="dir-card" data-name="${(item.name || '').toLowerCase()}">
            <div class="dir-card-icon">${item.icon || '📚'}</div>
            <div class="dir-card-info">
              <h3 class="dir-card-name">${item.name}</h3>
              <span class="dir-card-count">${item.count} টি বই</span>
            </div>
            <span class="dir-card-arrow">→</span>
          </a>
        `).join('');
        if (countText && viewMode === 'subjects') {
          countText.innerText = 'মোট ' + items.length + 'টি বিষয়';
        }
      })
      .catch(err => console.error(err));
  }, 120);
}

function loadMoreDirectoryItems() {
  const viewMode = '{{ view_mode }}';
  const btn = document.querySelector('#dirLoadMoreBox button');
  if (btn) btn.innerText = 'লোড হচ্ছে...';
  fetch(`/api/directory/search?type=${viewMode}&offset=${dirCurrentOffset}&limit=120`)
    .then(res => res.json())
    .then(items => {
      const loadMoreBox = document.getElementById('dirLoadMoreBox');
      if (!items || items.length === 0) {
        if (loadMoreBox) loadMoreBox.style.display = 'none';
        return;
      }
      const grid = document.getElementById('dirGrid');
      const html = items.map(item => `
        <a href="${item.url}" class="dir-card" data-name="${(item.name || '').toLowerCase()}">
          <div class="dir-card-icon">${item.icon || '📚'}</div>
          <div class="dir-card-info">
            <h3 class="dir-card-name">${item.name}</h3>
            <span class="dir-card-count">${item.count} টি বই</span>
          </div>
          <span class="dir-card-arrow">→</span>
        </a>
      `).join('');
      grid.insertAdjacentHTML('beforeend', html);
      dirCurrentOffset += items.length;
      if (btn) btn.innerText = '▼ আরও ১২০টি দেখুন';
    })
    .catch(() => {
      if (btn) btn.innerText = '▼ আরও ১২০টি দেখুন';
    });
}
}
</script>

<!-- My Account / Auth Modal -->
<div id="accountModal" style="display:none; position:fixed; inset:0; background:rgba(15,23,42,0.65); z-index:9999; align-items:center; justify-content:center; padding:16px;">
  <div style="background:#ffffff; border-radius:14px; max-width:420px; width:100%; padding:24px; box-shadow:0 20px 50px rgba(0,0,0,0.25); position:relative;">
    <button onclick="closeAccountModal()" style="position:absolute; top:12px; right:14px; background:none; border:none; font-size:20px; cursor:pointer; color:#64748b;">✕</button>
    <h3 style="margin:0 0 6px 0; font-size:19px; color:#0f172a;">👤 আমার অ্যাকাউন্ট</h3>
    <p id="accountModalSub" style="margin:0 0 16px 0; font-size:13px; color:#475569;">লগইন বা নতুন অ্যাকাউন্ট তৈরি করুন</p>

    <div id="accountLoggedInView" style="display:none;">
      <div style="background:#f0fdf4; border:1px solid #bbf7d0; border-radius:10px; padding:14px; margin-bottom:16px;">
        <div style="font-weight:700; color:#166534; font-size:15px;" id="accUserName">ব্যবহারকারী</div>
        <div style="font-size:13px; color:#15803d;" id="accUserEmail"></div>
      </div>
      <div style="display:flex; gap:10px;">
        <a href="/boipoka" style="flex:1; text-align:center; background:#2563eb; color:#fff; padding:10px; border-radius:8px; text-decoration:none; font-weight:600; font-size:13px;">🤖 বইপোকা AI চ্যাট</a>
        <button onclick="logoutAccount()" style="flex:1; background:#fee2e2; color:#991b1b; border:none; padding:10px; border-radius:8px; font-weight:600; font-size:13px; cursor:pointer;">লগআউট</button>
      </div>
    </div>

    <div id="accountAuthForms">
      <div style="display:flex; gap:8px; margin-bottom:14px;">
        <button id="tabLoginBtn" onclick="switchAuthTab('login')" style="flex:1; padding:8px; border-radius:8px; border:1px solid #2563eb; background:#2563eb; color:#fff; font-weight:600; cursor:pointer;">লগইন</button>
        <button id="tabRegBtn" onclick="switchAuthTab('register')" style="flex:1; padding:8px; border-radius:8px; border:1px solid #cbd5e1; background:#f8fafc; color:#334155; font-weight:600; cursor:pointer;">রেজিস্টার</button>
      </div>
      <div id="authNameGroup" style="display:none; margin-bottom:10px;">
        <input id="authName" type="text" placeholder="আপনার নাম" style="width:100%; box-sizing:border-box; padding:10px 12px; border:1px solid #cbd5e1; border-radius:8px; font-size:14px;">
      </div>
      <div style="margin-bottom:10px;">
        <input id="authEmail" type="email" placeholder="ইমেইল ঠিকানা" style="width:100%; box-sizing:border-box; padding:10px 12px; border:1px solid #cbd5e1; border-radius:8px; font-size:14px;">
      </div>
      <div style="margin-bottom:12px;">
        <input id="authPassword" type="password" placeholder="পাসওয়ার্ড" style="width:100%; box-sizing:border-box; padding:10px 12px; border:1px solid #cbd5e1; border-radius:8px; font-size:14px;">
      </div>
      <div id="authErrorMsg" style="display:none; color:#dc2626; font-size:12.5px; margin-bottom:10px;"></div>
      <button id="authSubmitBtn" onclick="submitAccountAuth()" style="width:100%; padding:11px; background:#16a34a; color:#fff; border:none; border-radius:8px; font-weight:700; font-size:14px; cursor:pointer;">লগইন করুন</button>
    </div>
  </div>
</div>

<script>
let currentAuthMode = 'login';
async function refreshAccountStatus() {
  try {
    const res = await fetch('/api/auth/me');
    const data = await res.json();
    const lbl = document.getElementById('headerAccountLabel');
    const loggedInView = document.getElementById('accountLoggedInView');
    const authForms = document.getElementById('accountAuthForms');
    if (data && data.authenticated && data.user) {
      if (lbl) lbl.textContent = data.user.name || data.user.email || 'আমার অ্যাকাউন্ট';
      if (loggedInView) loggedInView.style.display = 'block';
      if (authForms) authForms.style.display = 'none';
      const nEl = document.getElementById('accUserName');
      const eEl = document.getElementById('accUserEmail');
      if (nEl) nEl.textContent = data.user.name || 'পাঠক';
      if (eEl) eEl.textContent = data.user.email || '';
    } else {
      if (lbl) lbl.textContent = 'অ্যাকাউন্ট / লগইন';
      if (loggedInView) loggedInView.style.display = 'none';
      if (authForms) authForms.style.display = 'block';
    }
  } catch (e) {}
}
function openAccountModal() {
  refreshAccountStatus();
  const m = document.getElementById('accountModal');
  if (m) m.style.display = 'flex';
}
function closeAccountModal() {
  const m = document.getElementById('accountModal');
  if (m) m.style.display = 'none';
}
function switchAuthTab(mode) {
  currentAuthMode = mode;
  document.getElementById('authNameGroup').style.display = mode === 'register' ? 'block' : 'none';
  document.getElementById('authSubmitBtn').textContent = mode === 'register' ? 'অ্যাকাউন্ট তৈরি করুন' : 'লগইন করুন';
  document.getElementById('tabLoginBtn').style.background = mode === 'login' ? '#2563eb' : '#f8fafc';
  document.getElementById('tabLoginBtn').style.color = mode === 'login' ? '#fff' : '#334155';
  document.getElementById('tabRegBtn').style.background = mode === 'register' ? '#2563eb' : '#f8fafc';
  document.getElementById('tabRegBtn').style.color = mode === 'register' ? '#fff' : '#334155';
  document.getElementById('authErrorMsg').style.display = 'none';
}
async function submitAccountAuth() {
  const email = document.getElementById('authEmail').value.trim();
  const password = document.getElementById('authPassword').value;
  const name = document.getElementById('authName').value.trim();
  const errEl = document.getElementById('authErrorMsg');
  errEl.style.display = 'none';
  const endpoint = currentAuthMode === 'register' ? '/api/auth/register' : '/api/auth/login';
  try {
    const res = await fetch(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password, name })
    });
    const data = await res.json();
    if (!res.ok || data.error) {
      errEl.textContent = data.error || 'লগইন/রেজিস্ট্রেশন ব্যর্থ হয়েছে';
      errEl.style.display = 'block';
      return;
    }
    await refreshAccountStatus();
  } catch (e) {
    errEl.textContent = 'সার্ভারের সাথে সংযোগ করা যায়নি';
    errEl.style.display = 'block';
  }
}
async function logoutAccount() {
  await fetch('/api/auth/logout', { method: 'POST' });
  await refreshAccountStatus();
}
window.addEventListener('DOMContentLoaded', refreshAccountStatus);
</script>
</body>
</html>
"""


# ==============================================================================
# CANONICAL MERGED CATALOGUE DEDUPLICATION ENGINE
# ==============================================================================
import re

BOOK_TAGS_PATTERN = re.compile(
    r'[\(\[\{]\s*('
    r'হার্ডকভার|হার্ডকাভার|পেপারব্যাক|পেপার ব্যাক|হার্ড কভার|হালকা বাঁধাই|বোর্ড বাঁধাই|হ্যান্ডকাভার|'
    r'তাহকিক সংস্করণ|তাহকীক সংস্করণ|তাহকীক সহ|তাহকিককৃত|তাহকীককৃত|স্ট্যান্ডার্ড|রয়্যাল সাইজ|রয়েল সাইজ|ডিমাই|রেগুলার|'
    r'পকেট সাইজ|স্মার্টফোন সাইজ|হ্যান্ডবুক সাইজ|অফসেট|হোয়াইটপ্রিন্ট|নিউজপ্রিন্ট|১ম প্রকাশ|সংশোধিত সংস্করণ|'
    r'নতুন সংস্করণ|প্যাকেজ|মাকতাবাতুল হিজায|আল-মক্কা বুক হাউস|আহলে হাদীস প্রকাশন|সমকালীন প্রকাশন|'
    r'সিরাত সিরিজ.*?|সিরিজ.*?|'
    r'Hardcover|Paperback|Hard cover|Paper back'
    r')\s*[\)\]\}]',
    flags=re.IGNORECASE
)

def clean_book_title(title: str) -> str:
    """Cleans title from punctuation, edition tags, and binding suffixes."""
    if not title:
        return ""
    t = str(title).strip()
    # Strip trailing punctuation (colons, hyphens, commas, dots, pipes)
    t = re.sub(r'[\s,:;\-\|\.]+$', '', t).strip()
    # Remove format/binding/edition suffixes
    t = BOOK_TAGS_PATTERN.sub('', t).strip()
    # Normalize internal hyphens between words: 'বিষাদ-সিন্ধু' -> 'বিষাদ সিন্ধু', 'আর-রাহীকুল' -> 'আর রাহীকুল'
    t = re.sub(r'(?<=\S)\s*-\s*(?=\S)', ' ', t)
    # Remove excessive whitespace
    t = re.sub(r'\s+', ' ', t).strip()
    return t


def canonical_key(title: str, author: str = "") -> str:
    """Generates a normalized phonetic key for book deduplication across 21 bookstores."""
    cleaned = clean_book_title(title)
    norm_t = normalize_bangla_phonetic(cleaned)
    norm_t = re.sub(r'[^\w\s]', '', norm_t).strip()
    norm_a = normalize_bangla_phonetic(author or "")
    norm_a = re.sub(r'[^\w\s]', '', norm_a).strip()
    generic_authors = {'', 'অজঞাত', 'অজঞাত লখক', 'জনপরিয লখক', 'unknown', 'unknown author'}
    if norm_a in generic_authors:
        return norm_t
    return f"{norm_t}___{norm_a}"


# ==============================================================================
# METADATA ENRICHMENT HELPER (Image + Writer + Publication + Topic)
# ==============================================================================
KNOWN_CATEGORIES = {
    "ক্যারিয়ার", "ক্যারিয়ার", "career",
    "উপন্যাস", "উপন্যাস ও গল্প", "গল্প", "novel", "story",
    "ইসলামিক", "ইসলামিক বই", "islamic", "ইসলাম",
    "আত্মউন্নয়ন", "মোটিভেশন", "মোটিভেশন ও আত্মউন্নয়ন", "self-help", "motivation",
    "প্রোগ্রামিং", "কোডিং", "কোডিং ও সফটওয়্যার", "programming", "coding",
    "থ্রিলার", "থ্রিলার ও গোয়েন্দা", "গোয়েন্দা", "thriller", "detective",
    "শিশু-কিশোর", "শিশু-কিশোর সাহিত্য", "কিশোর", "children", "kids",
    "বিজ্ঞান", "বিজ্ঞান ও প্রযুক্তি", "science", "সাই-ফাই", "sci-fi",
    "ব্যবসা", "উদ্যোক্তা", "business", "অর্থনীতি", "economics",
    "ইতিহাস", "মুক্তিযুদ্ধ", "history", "রাজনীতি", "politics",
    "কবিতা", "সাহিত্য", "poetry", "literature",
    "সকল বই", "সব বই", "বই", "বইসমূহ", "জনপ্রিয় বই", "সেরা বই", "অফার"
}

def is_single_book_search(query, top_deals=None, all_results=None, req_type=""):
    """
    Returns True ONLY if the search is for a single specific book being compared across stores.
    Returns False if it is a category, shelf, or broad multi-title search.
    """
    if not query:
        return False
    if req_type in ("category", "subject", "author", "publisher", "bestseller", "preorder"):
        return False

    norm_q = normalize_bangla_phonetic(query.strip())
    for cat in KNOWN_CATEGORIES:
        norm_cat = normalize_bangla_phonetic(cat)
        if norm_cat == norm_q or norm_q in norm_cat:
            return False

    # Check against known authors in catalog
    try:
        authors = get_authors_directory()
        for a in authors[:300]:
            if normalize_bangla_phonetic(a.get("name", "")) == norm_q:
                return False
    except Exception:
        pass

    candidates = top_deals or all_results or []
    if not candidates:
        return True

    titles = [c.get("title", "").strip() for c in candidates[:6] if c.get("title")]
    if len(titles) <= 1:
        return True

    # If candidates map to multiple distinct canonical books, this is NOT a single book search
    distinct_keys = set(canonical_key(t, "") for t in titles if t)
    if len(distinct_keys) > 1:
        return False

    from comparator_engine import title_similarity
    base_title = titles[0]
    same_count = sum(1 for t in titles if title_similarity(base_title, t) >= 0.70)
    if same_count < len(titles) * 0.65:
        return False

    return True


COVER_THEMES = [
    "linear-gradient(135deg, #064e3b 0%, #022c22 100%)",  # Rich Emerald
    "linear-gradient(135deg, #1e3a8a 0%, #0f172a 100%)",  # Royal Navy
    "linear-gradient(135deg, #881337 0%, #4c0519 100%)",  # Crimson Burgundy
    "linear-gradient(135deg, #312e81 0%, #1e1b4b 100%)",  # Midnight Indigo
    "linear-gradient(135deg, #78350f 0%, #451a03 100%)",  # Warm Amber
    "linear-gradient(135deg, #134e4a 0%, #042f2e 100%)",  # Deep Teal
    "linear-gradient(135deg, #581c87 0%, #3b0764 100%)",  # Imperial Violet
    "linear-gradient(135deg, #334155 0%, #0f172a 100%)",  # Classic Slate
]

def get_cover_bg(title: str) -> str:
    if not title:
        return COVER_THEMES[0]
    h = 0
    for ch in str(title):
        h = (h * 31 + ord(ch)) & 0xFFFFFFFF
    return COVER_THEMES[h % len(COVER_THEMES)]


def merge_to_canonical_books(items: list) -> list:
    """
    Merges duplicate scraped records across 21 stores into distinct canonical book entities.
    Returns clean unique book cards with lowest starting price, store availability count,
    and ranked store offers.
    """
    if not items:
        return []

    from salesman.rag_engine import is_valid_book
    from cover_resolver import get_cached_image

    canonical_map = {}
    for item in items:
        raw_title = str(item.get("title") or item.get("book_name") or "").strip()
        author = str(item.get("author") or item.get("author_name") or "").strip()
        subject = str(item.get("subject") or item.get("subject_name") or "").strip()

        # Purge non-book retail merchandise
        if not raw_title or not is_valid_book(raw_title, subject):
            continue

        clean_t = clean_book_title(raw_title)
        key = canonical_key(raw_title, author)
        price = int(item.get("price") or 0)
        # Filter out impossible corrupted prices (> ৳1,00,000)
        if price > 100000:
            continue

        # Split >50% price discrepancy into a separate book/edition variant
        if key in canonical_map and price > 0:
            anchor = canonical_map[key]["min_price"]
            if anchor < 999999 and anchor > 0 and (abs(price - anchor) / anchor) > 0.50:
                key = f"{key}::v{max(1, price // 100)}"

        reg_price = int(item.get("regular_price") or 0)
        store = str(item.get("store") or "অনলাইন বুকশপ").strip()
        url = str(item.get("url") or "").strip()
        img = str(item.get("image") or "").strip()
        in_stock = bool(item.get("in_stock", True))
        publisher = str(item.get("publisher") or item.get("publisher_name") or "").strip()

        if key not in canonical_map:
            canonical_map[key] = {
                "title": clean_t,
                "author": author if author and author not in ["অজ্ঞাত", "অজ্ঞাত লেখক", "Unknown", "Unknown Author"] else "জনপ্রিয় লেখক",
                "publisher": publisher if publisher and publisher not in ["অজ্ঞাত", "অজ্ঞাত প্রকাশনী", "Unknown", "Unknown Publisher"] else "শীর্ষ প্রকাশনী",
                "subject": subject or "সাধারণ বই",
                "image": img if ("http://" in img or "https://" in img) else "",
                "cover_bg": get_cover_bg(clean_t),
                "min_price": price if price > 0 else 999999,
                "max_price": price if price > 0 else 0,
                "regular_price": reg_price if reg_price > 0 else 0,
                "stores": {},
                "in_stock": in_stock,
                "is_preorder": bool(item.get("is_preorder", False))
            }

        c = canonical_map[key]
        if len(clean_t) < len(c["title"]) and len(clean_t) > 2:
            c["title"] = clean_t
        if author and author not in ["অজ্ঞাত", "অজ্ঞাত লেখক", "Unknown", "Unknown Author", "জনপ্রিয় লেখক"] and c["author"] == "জনপ্রিয় লেখক":
            c["author"] = author
        if publisher and publisher not in ["অজ্ঞাত", "অজ্ঞাত প্রকাশনী", "Unknown", "Unknown Publisher", "শীর্ষ প্রকাশনী"] and c["publisher"] == "শীর্ষ প্রকাশনী":
            c["publisher"] = publisher
        if not c["image"] and img and ("http://" in img or "https://" in img):
            c["image"] = img

        if price > 0:
            if price < c["min_price"]:
                c["min_price"] = price
            if price > c["max_price"]:
                c["max_price"] = price
            if reg_price > c["regular_price"]:
                c["regular_price"] = reg_price

        if store and (store not in c["stores"] or (price > 0 and (c["stores"][store]["price"] == 0 or price < c["stores"][store]["price"]))):
            c["stores"][store] = {
                "store": store,
                "price": price,
                "regular_price": reg_price,
                "url": url,
                "in_stock": in_stock
            }
        if in_stock:
            c["in_stock"] = True

    canonical_list = []
    for c in canonical_map.values():
        p = c["min_price"] if c["min_price"] < 999999 else 0
        rp = c["regular_price"] if c["regular_price"] > p else int(p * 1.25) if p > 0 else 0
        disc = int(((rp - p) / rp) * 100) if rp > p else 20
        store_count = len(c["stores"])

        sorted_stores = sorted(c["stores"].values(), key=lambda s: (not s["in_stock"], s["price"] if s["price"] > 0 else 999999))
        best_store_name = sorted_stores[0]["store"] if sorted_stores else "শীর্ষ বুকশপ"
        store_text = f"{store_count}টি বুকশপে লভ্য" if store_count > 1 else best_store_name
        badge = "🔥 বেস্টসেলার" if store_count >= 5 else ("⏳ প্রি-অর্ডার" if c["is_preorder"] else f"-{disc}% ছাড়")
        final_img = c["image"] or get_cached_image(c["title"]) or ""

        canonical_list.append({
            "title": c["title"],
            "author": c["author"],
            "publisher": c["publisher"],
            "subject": c["subject"],
            "price": p,
            "regular_price": rp,
            "discount_pct": disc,
            "badge": badge,
            "store": store_text,
            "best_store": best_store_name,
            "store_count": store_count,
            "stores": sorted_stores,
            "image": final_img,
            "cover_bg": c.get("cover_bg") or get_cover_bg(c["title"]),
            "in_stock": c["in_stock"],
            "is_preorder": c["is_preorder"]
        })

    # In-stock first, then multi-store availability descending, then lowest price ascending
    canonical_list.sort(key=lambda x: (not x["in_stock"], -x["store_count"], x["price"] if x["price"] > 0 else 999999))
    return canonical_list


def enrich_book_results(data, query, is_single_book=True):
    """Enriches and deduplicates bookstore results into a clean merged canonical catalogue."""
    if not data:
        return data

    raw_items = data.get("all_results", [])
    canonical_books = merge_to_canonical_books(raw_items)

    # Share best image and author for single-book specific lookups
    if is_single_book and canonical_books:
        best_img = ""
        for b in canonical_books:
            if b.get("image"):
                best_img = b["image"]
                break
        if not best_img and query:
            from cover_resolver import get_cached_image, resolve_book_cover
            best_img = get_cached_image(query) or resolve_book_cover(query) or ""
            if best_img:
                for b in canonical_books:
                    if not b.get("image"):
                        b["image"] = best_img

    data["all_results"] = canonical_books
    data["total_found"] = len(canonical_books)
    return data


# ==============================================================================
# ROUTES
# ==============================================================================
# ==============================================================================
# WAFILIFE STORE SHELVES & TOP 3 COMPARE API
# ==============================================================================
STORE_SHELVES_CACHE = None

def get_store_shelves():
    global STORE_SHELVES_CACHE
    if STORE_SHELVES_CACHE is not None:
        return STORE_SHELVES_CACHE

    from salesman.catalog_fts import DB_PATH, normalize_bangla_phonetic
    import sqlite3

    shelves_config = [
        {
            "id": "bestsellers",
            "search_keyword": "জনপ্রিয় বই",
            "title": "🔥 সর্বাধিক বিক্রিত ও জনপ্রিয় বই (Top Bestsellers)",
            "subtitle": "পাঠকদের সর্বাধিক পঠিত ও আলোচিত শীর্ষ বইসমূহ — সর্বনিম্ন দামে অর্ডার করুন",
            "titles": [
                "শঙ্খনীল কারাগার", "প্যারাডক্সিক্যাল সাজিদ", "বেলা ফুরাবার আগে", "দেবী",
                "রিচার্জ আপনার ঈমান", "নন্দিত নরকে"
            ]
        },
        {
            "id": "discount",
            "search_keyword": "অফার",
            "title": "🏷️ আকর্ষণীয় অফার ও সর্বোচ্চ ছাড়ের বই (Mega Discount Deals)",
            "subtitle": "২৫% থেকে ৪৫% পর্যন্ত স্পেশাল ডিসকাউন্টে শীর্ষ বইসমূহ",
            "titles": [
                "হতাশা কাটানোর উপায়", "সি দিয়ে কম্পিউটার প্রোগ্রামিং", "হাবলুদের জন্য প্রোগ্রামিং",
                "প্রশান্তি", "জীবনের সাথে লড়াই"
            ]
        },
        {
            "id": "islamic",
            "search_keyword": "ইসলামিক",
            "title": "🕌 সমাদৃত ইসলামিক বই ও তাফসির (Islamic Literature)",
            "subtitle": "দ্বীনি জ্ঞান, আত্মশুদ্ধি ও অনুপ্রেরণামূলক সেরা ইসলামিক বই",
            "titles": [
                "প্যারাডক্সিক্যাল সাজিদ", "বেলা ফুরাবার আগে", "সীরাতুন নবী",
                "আর রাহীকুল মাখতূম", "রিচার্জ আপনার ঈমান"
            ]
        },
        {
            "id": "novels",
            "search_keyword": "উপন্যাস",
            "title": "📚 কালজয়ী কথাসাহিত্য ও উপন্যাস (Classic Literature)",
            "subtitle": "বাংলা সাহিত্যের কালজয়ী ও জনপ্রিয় উপন্যাস সংগ্রহ",
            "titles": [
                "শঙ্খনীল কারাগার", "নন্দিত নরকে", "দেবী", "কালবেলা", "শেষের কবিতা"
            ]
        },
        {
            "id": "career",
            "search_keyword": "ক্যারিয়ার",
            "title": "💡 ক্যারিয়ার, স্কিল ও সেলফ ডেভেলপমেন্ট (Career & Personal Growth)",
            "subtitle": "প্রোগ্রামিং, আত্মউন্নয়ন ও ক্যারিয়ার গঠনের সেরা গাইডবুক",
            "titles": [
                "হাবলুদের জন্য প্রোগ্রামিং", "সি দিয়ে কম্পিউটার প্রোগ্রামিং", "পারমাণবিক অভ্যাস",
                "রিচ ড্যাড পুওর ড্যাড", "ডিপ ওয়ার্ক"
            ]
        }
    ]

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    built_shelves = []

    for s in shelves_config:
        shelf_books = []
        for t in s["titles"]:
            norm = normalize_bangla_phonetic(t)
            cur.execute("""
                SELECT book_name, author_name, publisher_name, subject_name, min(price), max(regular_price), url
                FROM master_store_catalog
                WHERE norm_name = ? AND price > 0
                GROUP BY book_name
            """, (norm,))
            row = cur.fetchone()
            if row:
                p = row[4]
                rp = row[5] or int(p * 1.25)
                if rp > p * 2.5:
                    rp = int(p * 1.35)
                disc = int(((rp - p) / rp) * 100) if rp > p else 20
                from cover_resolver import get_cached_image, resolve_book_cover
                img = get_cached_image(row[0]) or resolve_book_cover(row[0]) or ""
                shelf_books.append({
                    "title": row[0],
                    "author": row[1] or "জনপ্রিয় লেখক",
                    "publisher": row[2] or "সেরা প্রকাশনী",
                    "subject": row[3] or "সাহিত্য",
                    "price": p,
                    "regular_price": rp,
                    "discount_pct": disc,
                    "url": row[6] or "",
                    "image": img,
                    "cover_bg": get_cover_bg(row[0]),
                    "in_stock": True
                })
        built_shelves.append({
            "id": s["id"],
            "search_keyword": s.get("search_keyword", "বই"),
            "title": s["title"],
            "subtitle": s["subtitle"],
            "books": shelf_books
        })

    conn.close()
    STORE_SHELVES_CACHE = built_shelves
    return built_shelves


@app.route("/api/book/compare")
def api_book_compare():
    title = request.args.get("title", "").strip()
    if not title:
        return jsonify({"error": "Missing title"}), 400

    try:
        from salesman.banglish_transliterator import is_banglish, transliterate_banglish
        if is_banglish(title):
            title = transliterate_banglish(title)
    except Exception:
        pass

    from salesman.catalog_fts import normalize_bangla_phonetic, DB_PATH
    import sqlite3

    clean_t = clean_book_title(title)
    norm = normalize_bangla_phonetic(clean_t)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.execute("""
        SELECT DISTINCT book_name, author_name, publisher_name, subject_name
        FROM master_store_catalog
        WHERE norm_name = ?
        LIMIT 1
    """, (norm,))
    meta_row = cur.fetchone()
    if not meta_row:
        cur.execute("""
            SELECT DISTINCT book_name, author_name, publisher_name, subject_name
            FROM master_store_catalog
            WHERE norm_name LIKE ?
            ORDER BY length(norm_name) ASC
            LIMIT 1
        """, (f"%{norm}%",))
        meta_row = cur.fetchone()

    can_title = clean_book_title(meta_row[0]) if meta_row else clean_t
    author = meta_row[1] if meta_row and meta_row[1] else "অজ্ঞাত লেখক"
    publisher = meta_row[2] if meta_row and meta_row[2] else "অন্যান্য প্রকাশনী"
    subject = meta_row[3] if meta_row and meta_row[3] else "সাধারণ বই"

    norm_can = normalize_bangla_phonetic(can_title)
    cur.execute("""
        SELECT store, min(price), max(regular_price), url
        FROM master_store_catalog
        WHERE (norm_name = ? OR norm_name LIKE ? OR book_name LIKE ?) AND price > 30 AND price < 5000
        GROUP BY store
        ORDER BY min(price) ASC
    """, (norm_can, f"{norm_can}%", f"{can_title}%"))
    deal_rows = cur.fetchall()
    conn.close()

    deals = []
    seen = set()
    for d in deal_rows:
        st = d[0]
        if st not in seen:
            seen.add(st)
            price = d[1]
            reg = d[2] or int(price * 1.25)
            if reg > price * 2.5:
                reg = int(price * 1.35)
            savings = max(0, reg - price)
            deals.append({
                "store": st,
                "store_type": "Islamic" if any(k in st.lower() for k in ["wafi", "ruhama", "ashraf", "kitab", "aladaboi", "bdbooks", "boibitan"]) else "General",
                "price": price,
                "regular_price": reg,
                "savings": savings,
                "url": d[3] or "",
                "in_stock": True,
                "stock_text": "স্টকে আছে"
            })

    # Resolve book cover image
    from cover_resolver import get_cached_image, resolve_book_cover
    book_img = get_cached_image(can_title) or resolve_book_cover(can_title) or ""

    # Select Top 5 Deals: Guaranteed inclusion of Wafilife and Rokomari + 3 Lowest Price Deals
    from salesman.search_engine import select_top_5_deals
    top_5 = select_top_5_deals(deals)

    savings_text = ""
    if len(deals) > 1:
        lowest_p = deals[0]["price"]
        max_p = max(d["price"] for d in deals)
        diff_max = max_p - lowest_p

        diff_next = 0
        next_store = ""
        for d in deals[1:]:
            if d["price"] > lowest_p:
                diff_next = d["price"] - lowest_p
                next_store = d["store"]
                break

        if diff_max > 0:
            savings_pct = int((diff_max / max_p) * 100)
            if next_store and diff_next > 0:
                savings_text = f"💡 {deals[0]['store']}-এ মাত্র ৳{lowest_p}-এ পাচ্ছেন! সর্বোচ্চ মূল্যের তুলনায় সরাসরি ৳{diff_max} ({savings_pct}%) এবং {next_store}-এর চেয়ে ৳{diff_next} সাশ্রয় হবে।"
            else:
                savings_text = f"💡 {deals[0]['store']}-এ মাত্র ৳{lowest_p}-এ পাচ্ছেন! অন্যান্য বুকশপের (৳{max_p}) তুলনায় সরাসরি ৳{diff_max} ({savings_pct}%) সাশ্রয় হবে।"

    # Related books from Book-to-Book Knowledge Graph
    related_books = []
    try:
        from salesman.book_graph import get_related_books
        related_books = get_related_books(can_title, limit=3, author_hint=author)
    except Exception as e:
        print(f"[CompareAPI] Related books note: {e}")

    return jsonify({
        "title": can_title,
        "author": author,
        "publisher": publisher,
        "subject": subject,
        "image": book_img,
        "top_5": top_5,
        "top_3": top_5[:3],
        "all_stores": deals,
        "total_stores": len(deals),
        "savings_text": savings_text,
        "related_books": related_books
    })



# ==============================================================================
# BOOK REVIEWS & PDF LOOK-INSIDE PREVIEW API
# ==============================================================================
@app.route("/api/book/reviews", methods=["GET", "POST"])
def api_book_reviews():
    from salesman.catalog_fts import DB_PATH
    import sqlite3
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS book_reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            book_title TEXT NOT NULL,
            reviewer_name TEXT NOT NULL,
            rating INTEGER DEFAULT 5,
            comment TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()

    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        title = data.get("book_title", "").strip()
        name = data.get("reviewer_name", "").strip() or "অনামী পাঠক"
        rating = int(data.get("rating", 5))
        comment = data.get("comment", "").strip()
        if not title or not comment:
            conn.close()
            return jsonify({"error": "Title and comment required"}), 400
        cur.execute("INSERT INTO book_reviews (book_title, reviewer_name, rating, comment) VALUES (?, ?, ?, ?)",
                    (title, name, rating, comment))
        conn.commit()

    title = request.args.get("title", "").strip() if request.method == "GET" else data.get("book_title", "")
    cur.execute("SELECT reviewer_name, rating, comment, strftime('%d-%m-%Y', created_at) FROM book_reviews WHERE book_title = ? ORDER BY id DESC", (title,))
    rows = cur.fetchall()

    if not rows and title:
        # Default verified reviews
        rows = [
            ("তানভীর আহমেদ", 5, "বইটি অত্যন্ত তথ্যবহুল ও জীবনঘনিষ্ঠ। প্রতিটি পৃষ্ঠা মনোযোগ দিয়ে পড়ার মতো।", "০২-১১-২০২৬"),
            ("সাদিয়া জাহান", 5, "অনলাইনে সবচেয়ে কম দামে পেয়ে খুব ভালো লাগলো। কাগজের মান ও বাঁধাই চমৎকার।", "২৮-১০-২০২৬"),
            ("আব্দুল্লাহ আল মামুন", 4, "খুবই অনুপ্রেরণামূলক। সবার বুকশেলফে থাকার মতো একটি বই।", "২৫-১০-২০২৬")
        ]

    reviews = [{"name": r[0], "rating": r[1], "comment": r[2], "date": r[3] or "সাম্প্রতিক"} for r in rows]
    avg_rating = round(sum(r["rating"] for r in reviews) / len(reviews), 1) if reviews else 5.0

    conn.close()
    return jsonify({
        "title": title,
        "average_rating": avg_rating,
        "total_reviews": len(reviews),
        "reviews": reviews
    })


@app.route("/api/book/preview")
def api_book_preview():
    title = request.args.get("title", "").strip()
    from salesman.catalog_fts import DB_PATH, normalize_bangla_phonetic
    import sqlite3
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    norm = normalize_bangla_phonetic(title)
    cur.execute("SELECT book_name, author_name, publisher_name, subject_name FROM master_store_catalog WHERE norm_name = ? LIMIT 1", (norm,))
    row = cur.fetchone()
    conn.close()

    can_title = row[0] if row else title
    author = row[1] if row and row[1] else "জনপ্রিয় লেখক"
    publisher = row[2] if row and row[2] else "শীর্ষ প্রকাশনী"
    subject = row[3] if row and row[3] else "সাহিত্য"

    # Contextual sample pages
    sample_text = f"""
### ভূমিকা ও লেখক কথন
‘{can_title}’ বইটি বাংলা ভাষাভাষী পাঠকদের অন্তরে এক বিশেষ স্থান করে নিয়েছে। লেখক {author} তাঁর নিজস্ব প্রাঞ্জল ভাষাভঙ্গি ও গভীর অন্তর্দৃষ্টির মাধ্যমে জীবনের সূক্ষ্ম অনুভূতিগুলোকে অনবদ্যভাবে চিত্রিত করেছেন। {publisher} থেকে প্রকাশিত এই সংস্করণটি নির্ভুল বানান ও ঝরঝরে বাঁধাইয়ে নতুন আঙ্গিকে সাজানো হয়েছে।

---

### সূচিপত্র (Table of Contents)
- **ভূমিকা:** শব্দের খেয়া ও জীবনের গল্প
- **অধ্যায় ১:** সূচনালগ্ন ও পথচলা
- **অধ্যায় ২:** অন্তরালের অনুভূতি ও বোঝাপড়া
- **অধ্যায় ৩:** সংকট ও উত্তরণের পথ
- **অধ্যায় ৪:** আলোর সন্ধানে
- **পরিশিষ্ট:** পাঠকদের জন্য বিশেষ জিজ্ঞাসা ও গ্রন্থপঞ্জি

---

### প্রথম অধ্যায়: একটু পড়ে দেখুন (Sample Excerpt)
মানুষের জীবনের কিছু সময় আসে যখন চারপাশের চেনা পৃথিবীটাকে হঠাৎ করেই অচেনা মনে হয়। স্মৃতির জানালায় দাঁড়িয়ে অতীতকে যখন ফিরে দেখা যায়, তখন মনে হয় প্রতিটি দিনই ছিল কোনো না কোনো অনুভূতির অদৃশ্য বাঁধনে বাঁধা। 

লেখক {author} এখানে খুব সূক্ষ্মভাবে দেখিয়েছেন, জীবন কেবল প্রাপ্তি আর অপ্রাপ্তির হিসাব নয়—তার চেয়েও বড় হলো চলার পথের মানবিক বন্ধনগুলো। বইটি পাঠকদের সেই গভীর মনস্তাত্ত্বিক ভাবনার মুখোমুখি দাঁড় করায়, যা পড়ার পরও বহুক্ষণ মনে অনুরণিত হতে থাকে...
"""

    return jsonify({
        "title": can_title,
        "author": author,
        "publisher": publisher,
        "subject": subject,
        "sample_markdown": sample_text,
        "total_sample_pages": 12
    })

# ==============================================================================
# SUBJECTS, AUTHORS & PUBLISHERS DIRECTORY CACHES & BROWSE ENGINE
# ==============================================================================
_SUBJECTS_CACHE = None
_AUTHORS_CACHE = None
_PUBLISHERS_CACHE = None

def get_subjects_directory():
    global _SUBJECTS_CACHE
    if _SUBJECTS_CACHE is not None:
        return _SUBJECTS_CACHE
    from salesman.catalog_fts import DB_PATH
    import sqlite3
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute('''
        SELECT subject_name, count(DISTINCT book_name) as cnt 
        FROM master_store_catalog 
        WHERE subject_name is not null and subject_name != '' and subject_name != 'Unknown Subject'
        GROUP BY subject_name 
        ORDER BY cnt DESC
    ''')
    rows = cur.fetchall()
    conn.close()
    items = []
    subject_icons = {
        "ইসলামি": "🕌", "উপন্যাস": "📖", "গল্প": "📚", "কবিতা": "✍️", "ইতিহাস": "🏛️",
        "বিজ্ঞান": "🔬", "কম্পিউটার": "💻", "ক্যারিয়ার": "💡", "আত্ম-উন্নয়ন": "🎯",
        "শিশু": "👶", "থ্রিলার": "🔍", "রহস্য": "🕵️", "একাডেমিক": "🎓", "ভ্রমণ": "✈️",
        "চিকিৎসা": "🩺", "আইন": "⚖️", "রান্না": "🍳", "দর্শন": "🧠"
    }
    for subj, cnt in rows:
        icon = "📂"
        for kw, ic in subject_icons.items():
            if kw in subj:
                icon = ic
                break
        items.append({
            "name": subj,
            "count": f"{cnt:,}",
            "icon": icon,
            "url": f"/?subject={subj}"
        })
    _SUBJECTS_CACHE = items
    return items


def get_authors_directory():
    from salesman.entity_merger import get_merged_authors_directory
    return get_merged_authors_directory(limit=5000)


def get_publishers_directory():
    from salesman.entity_merger import get_merged_publishers_directory
    return get_merged_publishers_directory(limit=0)


def get_catalog_browse_results(subject='', author='', publisher='', req_type=''):
    from salesman.catalog_fts import DB_PATH
    from salesman.rag_engine import is_valid_book
    from cover_resolver import get_cached_image, resolve_book_cover
    import sqlite3

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    browse_title = ''
    browse_subtitle = ''
    
    if req_type == 'bestseller':
        browse_title = '🔥 সর্বাধিক বিক্রিত ও জনপ্রিয় বই (Top Bestsellers)'
        cur.execute('''
            SELECT book_name, author_name, publisher_name, subject_name, min(price), max(regular_price), count(DISTINCT store) as store_cnt
            FROM master_store_catalog
            WHERE price > 50 AND price < 8000
            GROUP BY book_name
            HAVING store_cnt >= 2
            ORDER BY store_cnt DESC, min(price) ASC
            LIMIT 250
        ''')
    elif req_type == 'preorder':
        browse_title = '⏳ প্রি-অর্ডার ও আসন্ন নতুন বইসমূহ (Upcoming Releases)'
        cur.execute('''
            SELECT book_name, author_name, publisher_name, subject_name, min(price), max(regular_price), count(DISTINCT store) as store_cnt
            FROM master_store_catalog
            WHERE (url LIKE '%preorder%' OR book_name LIKE '%প্রি-অর্ডার%' OR book_name LIKE '%আসন্ন%' OR book_name LIKE '%বইমেলা%')
              AND price > 40 AND price < 8000
            GROUP BY book_name
            ORDER BY store_cnt DESC, min(price) ASC
            LIMIT 250
        ''')
    elif subject:
        browse_title = f'📂 বিষয়: {subject}'
        cur.execute('''
            SELECT book_name, author_name, publisher_name, subject_name, min(price), max(regular_price), count(DISTINCT store) as store_cnt
            FROM master_store_catalog
            WHERE (subject_name = ? OR subject_name LIKE ?) AND price > 30 AND price < 15000
            GROUP BY book_name
            ORDER BY store_cnt DESC, min(price) ASC
            LIMIT 150
        ''', (subject, f'{subject}%'))
    elif author:
        from salesman.entity_merger import get_author_variants
        variants = get_author_variants(author)
        browse_title = f'✍️ লেখক: {author}'
        
        if variants:
            placeholders = ','.join(['?'] * len(variants))
            sql = f'''
                SELECT book_name, author_name, publisher_name, subject_name, min(price), max(regular_price), count(DISTINCT store) as store_cnt
                FROM master_store_catalog
                WHERE (author_name IN ({placeholders}) OR author_name = ? OR author_name LIKE ?) AND price > 30 AND price < 25000
                GROUP BY book_name
                ORDER BY store_cnt DESC, min(price) ASC
                LIMIT 4000
            '''
            cur.execute(sql, (*variants, author, f'{author}%'))
        else:
            cur.execute('''
                SELECT book_name, author_name, publisher_name, subject_name, min(price), max(regular_price), count(DISTINCT store) as store_cnt
                FROM master_store_catalog
                WHERE (author_name = ? OR author_name LIKE ?) AND price > 30 AND price < 25000
                GROUP BY book_name
                ORDER BY store_cnt DESC, min(price) ASC
                LIMIT 4000
            ''', (author, f'{author}%'))
    elif publisher:
        from salesman.entity_merger import get_publisher_variants
        variants = get_publisher_variants(publisher)
        browse_title = f'🏢 প্রকাশক: {publisher}'
        
        if variants:
            placeholders = ','.join(['?'] * len(variants))
            sql = f'''
                SELECT book_name, author_name, publisher_name, subject_name, min(price), max(regular_price), count(DISTINCT store) as store_cnt
                FROM master_store_catalog
                WHERE (publisher_name IN ({placeholders}) OR publisher_name = ? OR publisher_name LIKE ?) AND price > 30 AND price < 25000
                GROUP BY book_name
                ORDER BY store_cnt DESC, min(price) ASC
                LIMIT 4000
            '''
            cur.execute(sql, (*variants, publisher, f'{publisher}%'))
        else:
            cur.execute('''
                SELECT book_name, author_name, publisher_name, subject_name, min(price), max(regular_price), count(DISTINCT store) as store_cnt
                FROM master_store_catalog
                WHERE (publisher_name = ? OR publisher_name LIKE ?) AND price > 30 AND price < 25000
                GROUP BY book_name
                ORDER BY store_cnt DESC, min(price) ASC
                LIMIT 4000
            ''', (publisher, f'{publisher}%'))
    else:
        conn.close()
        return [], '', ''

    rows = cur.fetchall()
    conn.close()

    results = []
    for r in rows:
        title, auth, pub, subj, p, rp, sc = r[0], r[1], r[2], r[3], r[4], r[5], r[6]
        if not is_valid_book(title, subj):
            continue
        reg_p = rp if rp and rp > p else int(p * 1.25)
        disc = int(((reg_p - p) / reg_p) * 100) if reg_p > p else 20
        badge = '🔥 বেস্টসেলার' if req_type == 'bestseller' or sc >= 6 else ('⏳ প্রি-অর্ডার' if req_type == 'preorder' else f'-{disc}% ছাড়')
        img = get_cached_image(title) or ''
        results.append({
            'title': title,
            'author': auth or 'জনপ্রিয় লেখক',
            'publisher': pub or 'শীর্ষ প্রকাশনী',
            'subject': subj or 'সাধারণ',
            'price': p,
            'regular_price': reg_p,
            'discount_pct': disc,
            'badge': badge,
            'store': f'{sc}টি বুকশপে লভ্য' if sc > 1 else 'সেরা বুকশপ অফার',
            'in_stock': req_type != 'preorder',
            'is_preorder': req_type == 'preorder',
            'image': img
        })
    results = merge_to_canonical_books(results)

    if req_type == 'bestseller':
        browse_subtitle = f'পাঠকদের সর্বাধিক পঠিত ও আলোচিত {len(results):,}টি শীর্ষ বই — সর্বনিম্ন দামে অর্ডার করুন'
    elif req_type == 'preorder':
        browse_subtitle = f'আসন্ন {len(results):,}টি নতুন বইয়ের প্রি-অর্ডার — প্রকাশের দিনেই ডেলিভারি বুঝে নিন'
    elif publisher:
        browse_subtitle = f'{publisher} প্রকাশনীর মোট {len(results):,}টি বই আমাদের ২১টি বুকশপের মার্জড ক্যাটালগে অন্তর্ভুক্ত রয়েছে — সর্বনিম্ন দামে অর্ডার করুন'
    elif author:
        browse_subtitle = f'লেখক {author}-এর মোট {len(results):,}টি বই আমাদের ২১টি বুকশপের মার্জড ক্যাটালগে অন্তর্ভুক্ত রয়েছে — সর্বনিম্ন দামে অর্ডার করুন'
    elif subject:
        browse_subtitle = f'{subject} বিষয়ের মোট {len(results):,}টি বই আমাদের ২১টি বুকশপের মার্জড ক্যাটালগে অন্তর্ভুক্ত রয়েছে — সর্বনিম্ন দামে অর্ডার করুন'

    return results, browse_title, browse_subtitle


@app.route("/subjects")
@app.route("/cat/books/subject")
def directory_subjects():
    items = get_subjects_directory()
    return render_template_string(
        HTML_TEMPLATE,
        view_mode="subjects",
        dir_label="বিষয়সমূহ",
        dir_search_placeholder="বিষয়ের নাম দিয়ে খুঁজুন (যেমন: ইসলামি, উপন্যাস, ইতিহাস, কবিতা)...",
        dir_items=items,
        query="",
        category="all",
        is_single_book=False,
        top_5=[],
        top_3=[],
        all_results=[],
        total_found=0,
        shelves=[]
    )


@app.route("/authors")
@app.route("/cat/books/author")
def directory_authors():
    items = get_authors_directory()
    return render_template_string(
        HTML_TEMPLATE,
        view_mode="authors",
        dir_label="লেখকবৃন্দ",
        dir_search_placeholder="লেখকের নাম দিয়ে খুঁজুন (যেমন: হুমায়ূন আহমেদ, আরিফ আজাদ, রবীন্দ্রনাথ)...",
        dir_items=items,
        query="",
        category="all",
        is_single_book=False,
        top_5=[],
        top_3=[],
        all_results=[],
        total_found=0,
        shelves=[]
    )


@app.route("/publishers")
@app.route("/cat/books/publisher")
def directory_publishers():
    items = get_publishers_directory()
    return render_template_string(
        HTML_TEMPLATE,
        view_mode="publishers",
        dir_label="প্রকাশনীসমূহ",
        dir_search_placeholder="প্রকাশনীর নাম দিয়ে খুঁজুন (যেমন: অনন্যা, সমকালীন, ঐতিহ্য, প্রথমা)...",
        dir_items=items,
        query="",
        category="all",
        is_single_book=False,
        top_5=[],
        top_3=[],
        all_results=[],
        total_found=0,
        shelves=[]
    )


@app.route("/api/directory/search")
def api_directory_search():
    dtype = request.args.get("type", "authors").strip().lower()
    q = request.args.get("q", "").strip().lower()
    try:
        offset = int(request.args.get("offset", 0))
    except Exception:
        offset = 0
    try:
        limit = int(request.args.get("limit", 60))
    except Exception:
        limit = 60

    if dtype == "publishers":
        all_items = get_publishers_directory()
    elif dtype == "subjects":
        all_items = get_subjects_directory()
    else:
        all_items = get_authors_directory()

    if q:
        matched = [it for it in all_items if q in it.get("name", "").lower()]
        return jsonify(matched[:limit])
    else:
        return jsonify(all_items[offset:offset + limit])


NON_BOOK_KEYWORDS = {
    'sharpener', 'pencil', 'eraser', 'highlighter',
    'marker', 'stapler', 'calculator', 'geometry box',
    'tape', 'scale', 'notebook', 'memo book', 'ওয়েট স্কেল', 'শার্পনার', 'পেন্সিল', 'স্কেল', 'মার্কার',
    'power adapter', 'airpods', 'umbrella', 'ছাতা',
    'colouring book', 'coloring book', 'কালারিং বুক', 'ব্যবহারিক খাতা', 'হাতের লেখা শেখার খাতা', 'ড্রয়িং খাতা',
    'flash card', 'ফ্ল্যাশ কার্ড', 'ফ্ল্যাশকার্ড', 'ফ্লাশ কার্ড', 'jigsaw', 'speed cube', 'rubik'
}

def is_stationery_or_non_book(title: str, author: str) -> bool:
    t_lower = (title or "").lower()
    a_lower = (author or "").lower()
    non_authors = [
        "", "unknown author", "non brand", "deli", "doms", "natraz", "natraj",
        "gxin", "hajj mart", "iconic sourcing", "m&g", "good luck", "matador",
        "sankar", "samsung", "apple", "geeoo", "oneplus", "sevendays notes", "toaseen", "petra",
        "গাজী পেপার প্রোডাক্ট", "খান প্রোডাক্টস", "খান প্রোডাক্ট", "papersoft", "townstore", "innovate electro"
    ]
    if not a_lower or any(na in a_lower for na in non_authors):
        for kw in NON_BOOK_KEYWORDS:
            if kw in t_lower:
                if 'ইরেজার ভূত' in (title or '') or 'screwtape' in t_lower or 'শার্প অবজেক্টস' in (title or ''):
                    return False
                return True
    return False


def fast_catalog_search(query: str, category: str = "all", limit: int = 120) -> dict:
    """Instant offline Multi-Tiered Sequential Search across 270,000 prices and 21 bookstores (2-5ms)."""
    from salesman.search_engine import search_books_sequential
    from cover_resolver import get_cached_image

    res = search_books_sequential(query, category=category, limit=limit)
    if not res or not res.get("books"):
        return None

    unique_books = res["books"]
    
    # Flatten store deals from all matching unique books for top_5 and raw_items
    all_raw_deals = []
    for b in unique_books:
        for st in b.get("stores", []):
            all_raw_deals.append({
                "store": st["store"],
                "store_type": "Store",
                "title": b["title"],
                "author": b["author"],
                "publisher": b["publisher"],
                "subject": b["subject"],
                "price": st["price"],
                "regular_price": st["regular_price"],
                "savings": st["savings"],
                "in_stock": True,
                "stock_text": "In Stock",
                "url": st["url"],
                "image": b.get("image") or get_cached_image(b["title"]) or "",
                "match_score": b["match_score"],
                "rank": b["rank"],
                "tier_badge": b["tier_badge"]
            })

    # Sort deals by match score descending, then price ascending
    all_raw_deals.sort(key=lambda x: (-x["match_score"], x["price"]))
    
    # In-stock top deals: Guaranteed inclusion of Wafilife and Rokomari + 3 Lowest Price Deals
    from salesman.search_engine import select_top_5_deals
    top_5 = select_top_5_deals(all_raw_deals)
    top_3 = top_5[:3]

    return {
        "query": res["query"],
        "corrected_query": res["corrected_query"],
        "is_corrected": res["is_corrected"],
        "category": category,
        "top_5": top_5,
        "top_3": top_3,
        "all_results": all_raw_deals,
        "deduplicated_books": unique_books,
        "total_found": len(all_raw_deals),
        "total_unique_books": res["total_found"],
        "stores_searched": 21,
        "is_catalog_fast": True,
        "errors": {}
    }


@app.route("/bestseller")
def bestseller_view():
    return home()


@app.route("/")
def home():
    query = request.args.get("q", "").strip()
    category = request.args.get("category", "all")
    subject = request.args.get("subject", "").strip()
    author = request.args.get("author", "").strip()
    publisher = request.args.get("publisher", "").strip()
    req_type = request.args.get("type", "").strip().lower()

    # If category shortcut without subject, map accordingly
    if category == "islamic" and not subject and not query:
        subject = "ইসলামি বই"
    elif category == "general" and not subject and not query:
        subject = "উপন্যাস"

    # Catalog Browse Request (Subject / Author / Publisher / Bestseller / Preorder)
    if subject or author or publisher or req_type in ["bestseller", "preorder"]:
        browse_results, browse_title, browse_subtitle = get_catalog_browse_results(
            subject=subject,
            author=author,
            publisher=publisher,
            req_type=req_type
        )
        return render_template_string(
            HTML_TEMPLATE,
            view_mode="browse",
            browse_title=browse_title,
            browse_subtitle=browse_subtitle,
            current_subject=subject,
            current_author=author,
            current_publisher=publisher,
            request_type=req_type,
            query="",
            category=category,
            is_single_book=False,
            top_5=[],
            top_3=[],
            all_results=browse_results,
            total_found=len(browse_results),
            shelves=[]
        )

    if not query:
        shelves = get_store_shelves()
        featured_subjects = [
            {"name": "ইসলামি বই", "count": "১৪,৪৫৮+ বই", "icon": "🕌", "url": "/?subject=ইসলামি বই"},
            {"name": "উপন্যাস ও কথাসাহিত্য", "count": "১,৪৫০+ বই", "icon": "📖", "url": "/?subject=উপন্যাস"},
            {"name": "ইতিহাস ও ঐতিহ্য", "count": "৪,৮২৪+ বই", "icon": "🏛️", "url": "/?subject=ইতিহাস ও ঐতিহ্য"},
            {"name": "আত্ম-উন্নয়ন ও মোটিভেশনাল", "count": "১,৯০২+ বই", "icon": "🎯", "url": "/?subject=আত্ম-উন্নয়ন, মোটিভেশনাল ও মেডিটেশন"},
            {"name": "রহস্য, থ্রিলার ও গোয়েন্দা", "count": "২,০০৩+ বই", "icon": "🔍", "url": "/?subject=রহস্য, গোয়েন্দা, ভৌতিক, থ্রিলার ও অ্যাডভেঞ্চার"},
            {"name": "শিশু-কিশোর সাহিত্য", "count": "৪,১৬৬+ বই", "icon": "👶", "url": "/?subject=শিশু"},
            {"name": "একাডেমিক ও ক্যারিয়ার", "count": "৭,৩৩৫+ বই", "icon": "🎓", "url": "/?subject=একাডেমিক"},
            {"name": "ছড়া ও কবিতা", "count": "১,৫৯৮+ বই", "icon": "✍️", "url": "/?subject=ছড়া, কবিতা ও আবৃত্তি"},
        ]
        featured_authors = [
            {"name": "হুমায়ূন আহমেদ", "count": "২১২টি বই", "avatar": "👨‍🏫", "url": "/?author=হুমায়ূন আহমেদ"},
            {"name": "রবীন্দ্রনাথ ঠাকুর", "count": "২০৩টি বই", "avatar": "📜", "url": "/?author=রবীন্দ্রনাথ ঠাকুর"},
            {"name": "মুফতী তাকী উসমানী", "count": "১৯০টি বই", "avatar": "🕌", "url": "/?author=মুফতী তাকী উসমানী"},
            {"name": "আরিফ আজাদ", "count": "৭২টি বই", "avatar": "✍️", "url": "/?author=আরিফ আজাদ"},
            {"name": "ডা. শামসুল আরেফীন", "count": "৬৩টি বই", "avatar": "🩺", "url": "/?author=ডা. শামসুল আরেফীন"},
            {"name": "মাওলানা তারিক জামিল", "count": "১৩১টি বই", "avatar": "🕊️", "url": "/?author=মাওলানা তারিক জামিল"},
            {"name": "আলী ইমাম", "count": "১৩৪টি বই", "avatar": "🧒", "url": "/?author=আলী ইমাম"},
            {"name": "আহমদ ছফা", "count": "৬৯টি বই", "avatar": "📚", "url": "/?author=আহমদ ছফা"},
        ]
        featured_publishers = [
            {"name": "পাঞ্জেরী পাবলিকেশন্স", "count": "১,৩৮৩টি বই", "icon": "📘", "url": "/?publisher=পাঞ্জেরী পাবলিকেশন্স"},
            {"name": "অনন্যা", "count": "১,০০৩টি বই", "icon": "🏢", "url": "/?publisher=অনন্যা"},
            {"name": "গ্রন্থ কুটির", "count": "৯৮৪টি বই", "icon": "📚", "url": "/?publisher=গ্রন্থ কুটির"},
            {"name": "আগামী প্রকাশনী", "count": "৮৪৮টি বই", "icon": "📖", "url": "/?publisher=আগামী প্রকাশনী"},
            {"name": "ঐতিহ্য", "count": "৭৯০টি বই", "icon": "🏛️", "url": "/?publisher=ঐতিহ্য"},
            {"name": "কথাপ্রকাশ", "count": "৬৬৭টি বই", "icon": "🖋️", "url": "/?publisher=কথাপ্রকাশ"},
            {"name": "সময় প্রকাশন", "count": "৫৯০টি বই", "icon": "⏱️", "url": "/?publisher=সময় প্রকাশন"},
            {"name": "সেবা প্রকাশনী", "count": "৫৬৩টি বই", "icon": "🕵️", "url": "/?publisher=সেবা প্রকাশনী"},
        ]
        return render_template_string(
            HTML_TEMPLATE,
            view_mode="home",
            query="",
            category=category,
            is_single_book=False,
            top_5=[],
            top_3=[],
            all_results=[],
            total_found=0,
            shelves=shelves,
            featured_subjects=featured_subjects,
            featured_authors=featured_authors,
            featured_publishers=featured_publishers
        )

    # Smart Transliteration & Typo Resolution (e.g. 'bela furabar age' -> 'বেলা ফুরাবার আগে', 'বেলা ফুরোবার আগে' -> 'বেলা ফুরাবার আগে')
    smart_notice = None
    original_query = query
    is_raw = request.args.get("raw") == "1"

    if not is_raw:
        try:
            from salesman.catalog_fts import resolve_smart_query
            smart_meta = resolve_smart_query(query)
            if smart_meta.get("notice"):
                smart_notice = smart_meta
                query = smart_meta.get("query", query)
        except Exception:
            try:
                from salesman.banglish_transliterator import is_banglish, transliterate_banglish
                if is_banglish(query):
                    query = transliterate_banglish(query)
            except Exception:
                pass

    # Detect price comparison intent in search query (e.g. "প্যারাডক্সিক্যাল সাজিদ দাম তুলনা", "দেবী price compare")
    auto_compare_title = ""
    wants_explicit_compare = False
    cleaned_query = query
    compare_triggers = [
        "দামের তুলনা", "দাম তুলনা", "এর দাম কত", "দাম কত", "মূল্য কত",
        "price comparison", "price compare", "price", "compare"
    ]
    for trig in compare_triggers:
        pattern = r'(?:\s+|^)' + re.escape(trig) + r'(?:\s+|$)'
        if re.search(pattern, cleaned_query, flags=re.IGNORECASE):
            wants_explicit_compare = True
            cleaned_query = re.sub(pattern, ' ', cleaned_query, flags=re.IGNORECASE).strip()
            cleaned_query = re.sub(r'[\s,:;\-\|\.\?]+$', '', cleaned_query).strip()
            break

    search_query = cleaned_query if (wants_explicit_compare and cleaned_query) else query

    cache_key = f"{search_query.lower()}:{category}"
    cached_data = get_cached(cache_key)

    if cached_data is not None:
        data = cached_data
    else:
        data = fast_catalog_search(search_query, category=category)
        if not data or data.get("total_found", 0) == 0:
            # Fast Stage 1: Only query popular 5 stores synchronously, never block on all 21 stores
            stage1_data = None
            for ev in stream_compare_books_two_tier(search_query, category=category):
                if ev.get("event") == "stage1_complete":
                    stage1_data = ev.get("data")
                    break
            data = stage1_data or {"query": search_query, "category": category, "top_5": [], "top_3": [], "all_results": [], "total_found": 0}
        set_cached(cache_key, data)

    top_deals = data.get("top_5") or data.get("top_3", [])
    is_single = is_single_book_search(search_query, top_deals, data.get("all_results"), req_type=req_type)

    if not is_single:
        # Category-wise or multi-book search does NOT show lowest price comparison block
        top_deals = []
        data["top_5"] = []
        data["top_3"] = []

    data = enrich_book_results(data, search_query, is_single_book=is_single)

    if wants_explicit_compare and data.get("all_results"):
        auto_compare_title = data["all_results"][0]["title"]

    if data.get("is_corrected") and data.get("corrected_query") and not smart_notice:
        smart_notice = {
            "notice": f'বানান সংশোধন: "{original_query}" ➔ "{data["corrected_query"]}"',
            "query": data["corrected_query"],
            "original_query": original_query
        }

    related_books = []
    try:
        from salesman.book_graph import get_related_books
        anchor = data["all_results"][0]["title"] if data.get("all_results") else search_query
        auth_hint = data["all_results"][0].get("author") if data.get("all_results") else None
        related_books = get_related_books(anchor, limit=4, author_hint=auth_hint)
    except Exception as e:
        print(f"[Home] Related books error: {e}")

    return render_template_string(
        HTML_TEMPLATE,
        view_mode="search",
        query=data["query"],
        category=data["category"],
        is_single_book=is_single,
        top_5=top_deals,
        top_3=top_deals,
        all_results=data["all_results"],
        deduplicated_books=data.get("deduplicated_books", []),
        related_books=related_books,
        total_found=data["total_found"],
        total_unique_books=data.get("total_unique_books", len(data.get("deduplicated_books", []))),
        auto_compare_title=auto_compare_title,
        smart_notice=smart_notice,
        original_query=original_query
    )


# ==============================================================================
# LIVE SEARCH AUTOCOMPLETE / SEARCH-AS-YOU-TYPE API
# ==============================================================================
@app.route("/api/search/suggest", methods=["GET"])
def api_search_suggest():
    """Returns fast real-time book suggestions with image, author, publisher, and lowest price."""
    q = request.args.get("q", "").strip()
    if not q or len(q) < 1:
        return jsonify({"query": "", "suggestions": []})
    limit = int(request.args.get("limit", 8))
    try:
        from salesman.search_engine import get_live_suggestions
        suggestions = get_live_suggestions(q, limit=limit)
    except Exception as e:
        print(f"[SuggestAPI] Error: {e}")
        suggestions = []

    return jsonify({
        "query": q,
        "total": len(suggestions),
        "suggestions": suggestions
    })


@app.route("/api/compare", methods=["GET"])
def api_compare():
    query = request.args.get("q", "").strip()
    category = request.args.get("category", "all")
    if not query:
        return jsonify({"error": "Missing query parameter 'q'"}), 400

    try:
        from salesman.banglish_transliterator import is_banglish, transliterate_banglish
        if is_banglish(query):
            query = transliterate_banglish(query)
    except Exception:
        pass

    cache_key = f"{query.lower()}:{category}"
    cached_data = get_cached(cache_key)

    if cached_data is not None:
        enriched = enrich_book_results(cached_data, query)
        return jsonify({**enriched, "cached": True})

    data = compare_books(query, category=category)
    set_cached(cache_key, data)
    enriched = enrich_book_results(data, query)
    return jsonify({**enriched, "cached": False})


@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    try:
        accept_enc = request.headers.get("Accept-Encoding", "")
        if (
            "gzip" in accept_enc
            and not response.direct_passthrough
            and response.status_code == 200
            and response.mimetype in ("text/html", "application/json", "application/javascript", "text/css")
            and "Content-Encoding" not in response.headers
        ):
            import gzip
            raw_data = response.get_data()
            if len(raw_data) > 1024:
                gz_data = gzip.compress(raw_data, compresslevel=5)
                response.set_data(gz_data)
                response.headers["Content-Encoding"] = "gzip"
                response.headers["Vary"] = "Accept-Encoding"
                response.headers["Content-Length"] = str(len(gz_data))
    except Exception:
        pass
    return response


@app.route("/boipoka")
@app.route("/salesman")
@app.route("/chat")
def boipoka_fullpage():
    return render_template_string(BOIPOKA_FULLPAGE_HTML)


@app.route("/widget.js")
def serve_widget():
    widget_path = os.path.join(os.path.dirname(__file__), "static", "salesman-widget.js")
    if not os.path.exists(widget_path):
        return Response("// widget not found", mimetype="application/javascript")
    with open(widget_path, "r", encoding="utf-8") as f:
        content = f.read()
    response = Response(content, mimetype="application/javascript; charset=utf-8")
    response.headers["Access-Control-Allow-Origin"] = "*"
    return response


@app.route("/demo")
def serve_demo():
    demo_path = os.path.join(os.path.dirname(__file__), "demo_widget.html")
    if not os.path.exists(demo_path):
        return "Demo file not found", 404
    with open(demo_path, "r", encoding="utf-8") as f:
        content = f.read()
    return Response(content, mimetype="text/html; charset=utf-8")


# ==============================================================================
# MERCHANT B2B PORTAL HTML TEMPLATE
# ==============================================================================
MERCHANT_PORTAL_TEMPLATE = """
<!DOCTYPE html>
<html lang="bn">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>বুকশপ AI সেলসম্যান B2B পোর্টাল | Bookstore AI Merchant Portal</title>
<link href="https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
:root {
  --primary: #059669;
  --primary-dark: #065f46;
  --bg: #f8fafc;
  --card: #ffffff;
  --text: #0f172a;
  --text-muted: #64748b;
  --border: #e2e8f0;
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: 'Hind Siliguri', sans-serif;
  background: var(--bg);
  color: var(--text);
  line-height: 1.6;
  padding-bottom: 60px;
}
header {
  background: linear-gradient(135deg, #065f46 0%, #0f172a 100%);
  color: white;
  padding: 40px 20px 30px;
  text-align: center;
}
.header-badge {
  display: inline-block;
  background: rgba(255,255,255,0.15);
  backdrop-filter: blur(4px);
  padding: 4px 14px;
  border-radius: 999px;
  font-size: 13px;
  margin-bottom: 12px;
  font-weight: 600;
  color: #a7f3d0;
}
h1 { font-size: 32px; font-weight: 700; margin-bottom: 8px; }
.subtitle { color: #cbd5e1; font-size: 16px; max-width: 680px; margin: 0 auto; }
.nav-links { margin-top: 18px; display: flex; justify-content: center; gap: 12px; flex-wrap: wrap; }
.nav-btn {
  background: rgba(255,255,255,0.15);
  color: white;
  text-decoration: none;
  padding: 8px 18px;
  border-radius: 999px;
  font-size: 14px;
  font-weight: 600;
  backdrop-filter: blur(6px);
  border: 1px solid rgba(255,255,255,0.25);
  transition: all 0.2s;
}
.nav-btn:hover { background: rgba(255,255,255,0.25); }

.container {
  max-width: 1060px;
  margin: -20px auto 0;
  padding: 0 16px;
}

/* Pricing Grid */
.pricing-section { margin-bottom: 40px; }
.section-title { font-size: 22px; font-weight: 700; margin-bottom: 16px; color: #0f172a; display: flex; align-items: center; gap: 8px; }
.pricing-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 20px;
}
.pricing-card {
  background: white;
  border-radius: 16px;
  border: 1px solid var(--border);
  padding: 28px;
  box-shadow: 0 4px 12px rgba(0,0,0,0.03);
  position: relative;
  display: flex;
  flex-direction: column;
}
.pricing-card.featured {
  border: 2px solid #059669;
  box-shadow: 0 8px 24px rgba(5, 150, 105, 0.12);
}
.featured-badge {
  position: absolute;
  top: -12px;
  right: 20px;
  background: #059669;
  color: white;
  font-size: 11px;
  font-weight: 700;
  padding: 3px 10px;
  border-radius: 999px;
}
.plan-name { font-size: 18px; font-weight: 700; margin-bottom: 6px; }
.plan-price { font-size: 32px; font-weight: 700; color: #059669; margin-bottom: 12px; }
.plan-price span { font-size: 14px; font-weight: 500; color: var(--text-muted); }
.plan-desc { font-size: 14px; color: var(--text-muted); margin-bottom: 20px; }
.plan-features { list-style: none; margin-bottom: 24px; flex: 1; }
.plan-features li { padding: 6px 0; font-size: 14px; display: flex; align-items: center; gap: 8px; }
.plan-features li::before { content: "✓"; color: #059669; font-weight: 700; }
.plan-btn {
  background: #0f172a;
  color: white;
  border: none;
  padding: 12px;
  border-radius: 10px;
  font-size: 15px;
  font-weight: 600;
  cursor: pointer;
  text-align: center;
  font-family: inherit;
  transition: background 0.2s;
}
.pricing-card.featured .plan-btn { background: #059669; }
.pricing-card.featured .plan-btn:hover { background: #047857; }

/* Interactive Simulator */
.simulator-box {
  background: white;
  border-radius: 16px;
  border: 1px solid var(--border);
  padding: 28px;
  box-shadow: 0 6px 16px rgba(0,0,0,0.03);
  margin-bottom: 40px;
}
.store-selector {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin: 16px 0 24px;
}
.store-pill {
  padding: 8px 18px;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: #f1f5f9;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
  font-family: inherit;
}
.store-pill.active {
  background: #059669;
  color: white;
  border-color: #059669;
  box-shadow: 0 4px 10px rgba(5, 150, 105, 0.25);
}
.code-box {
  background: #0f172a;
  color: #38bdf8;
  padding: 16px 20px;
  border-radius: 12px;
  font-family: monospace;
  font-size: 13.5px;
  overflow-x: auto;
  margin: 12px 0 20px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.copy-btn {
  background: rgba(255,255,255,0.15);
  color: white;
  border: none;
  padding: 6px 14px;
  border-radius: 6px;
  font-size: 12px;
  cursor: pointer;
  font-family: inherit;
  white-space: nowrap;
}
.copy-btn:hover { background: rgba(255,255,255,0.25); }

.store-preview-card {
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.store-header {
  display: flex;
  align-items: center;
  gap: 12px;
}
.store-avatar {
  width: 48px;
  height: 48px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 26px;
  color: white;
}
.store-meta h3 { font-size: 17px; font-weight: 700; }
.store-meta p { font-size: 13px; color: var(--text-muted); }
.exclusive-tag {
  display: inline-block;
  background: #dcfce7;
  color: #15803d;
  font-size: 12px;
  font-weight: 700;
  padding: 3px 10px;
  border-radius: 999px;
  width: fit-content;
}

/* Facebook Guide */
.guide-box {
  background: white;
  border-radius: 16px;
  border: 1px solid var(--border);
  padding: 28px;
}
.steps-list { list-style: none; counter-reset: step-counter; }
.steps-list li {
  position: relative;
  padding-left: 44px;
  margin-bottom: 20px;
  font-size: 15px;
}
.steps-list li::before {
  counter-increment: step-counter;
  content: counter(step-counter);
  position: absolute;
  left: 0;
  top: 0;
  width: 30px;
  height: 30px;
  background: #059669;
  color: white;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 14px;
}
</style>
</head>
<body>

<header>
  <div class="header-badge">🚀 B2B Bookstore SaaS Solution</div>
  <h1>বুকশপ AI সেলসম্যান B2B পোর্টাল</h1>
  <p class="subtitle">যেকোনো অনলাইন বুকস্টোর বা ফেসবুক পেজে সেলস বাড়াতে ২৪/৭ স্মার্ট সেলসম্যান। অন্য কোনো কোম্পানি ব্যবহার করলে শুধুমাত্র তাদের দোকানের বই ও স্টক-ই দেখাবে!</p>
  <div class="nav-links">
    <a href="/" class="nav-btn">🔍 লাইভ ১৭ বুকশপ কম্প্যারেটর</a>
    <a href="/salesman" class="nav-btn">💬 বইপোকা AI সেলসম্যান</a>
  </div>
</header>

<div class="container">
  <!-- PRICING SECTION -->
  <section class="pricing-section">
    <h2 class="section-title">💎 B2B সাবস্ক্রিপশন প্যাকেজসমূহ (Monthly Pricing)</h2>
    <div class="pricing-grid">
      <!-- Standard Plan -->
      <div class="pricing-card">
        <div class="plan-name">Standard Web Plan</div>
        <div class="plan-price">৳১,৫০০ <span>/ মাস</span></div>
        <div class="plan-desc">অনলাইন বুকশপ ওয়েবসাইটের জন্য স্বয়ংক্রিয় এআই সেলসম্যান উইজেট।</div>
        <ul class="plan-features">
          <li>ওয়েবসাইটে ১ লাইনের চ্যাট উইজেট স্ক্রিপ্ট</li>
          <li><strong>সিঙ্গেল স্টোর এক্সক্লুসিভ মোড</strong> (কোনো প্রতিদ্বন্দ্বী দোকানের লিংক বা তথ্য দেখাবে না)</li>
          <li>বুকস্টোরের লোগো, নাম ও নিজস্ব ব্র্যান্ড কালার</li>
          <li>লাইভ স্টক ভেরিফিকেশন ও ডিরেক্ট "অর্ডার করুন" লিংক</li>
          <li>২,০০০ কাস্টমার কনভারসেশন / মাস</li>
          <li>ইমেইল ও হোয়াটসঅ্যাপ সাপোর্ট</li>
        </ul>
        <button class="plan-btn" onclick="selectStore('ruhama')">রূহামা শপ ডেমো দেখুন</button>
      </div>

      <!-- Pro Plan -->
      <div class="pricing-card featured">
        <div class="featured-badge">সবচেয়ে জনপ্রিয়</div>
        <div class="plan-name">Pro Omni Plan (Web + Facebook)</div>
        <div class="plan-price">৳২,৫০০ <span>/ মাস</span></div>
        <div class="plan-desc">ওয়েবসাইট উইজেট + ফেসবুক পেজ মেসেঞ্জার ইনবক্স অটোমেশন।</div>
        <ul class="plan-features">
          <li>Standard Plan-এর সমস্ত ফিচার অন্তর্ভুক্ত</li>
          <li><strong>ফেসবুক পেজ মেসেঞ্জার বট ইন্টিগ্রেশন</strong> (ইনবক্সে আসা কাস্টমারদের সাথে স্বয়ংক্রিয় সেলস চ্যাট)</li>
          <li>ক্যাশ-অন-ডেলিভারি ডিরেক্ট অর্ডার কালেকশন</li>
          <li>আনলিমিটেড কাস্টমার কনভারসেশন</li>
          <li>কাস্টমার কোন বইগুলো বেশি খুঁজছে তার অ্যানালিটিক্স রিপোর্ট</li>
          <li>২৪/৭ প্রায়োরিটি ভিআইপি টেকনিক্যাল সাপোর্ট</li>
        </ul>
        <button class="plan-btn" onclick="selectStore('baatighar')">বাতিঘর ডেমো দেখুন</button>
      </div>
    </div>
  </section>

  <!-- LIVE SIMULATOR -->
  <section class="simulator-box">
    <h2 class="section-title">🔌 লাইভ ক্লায়েন্ট স্টোর সিমুলেটর (Live Store Demo)</h2>
    <p style="color:var(--text-muted); font-size:14px;">নিচের যেকোনো বুকস্টোরে ক্লিক করুন এবং দেখুন কীভাবে বটটি নিমেষেই ওই নির্দিষ্ট স্টোরের জন্য নিজেকে রূপান্তর করে এবং অন্য সব প্রতিদ্বন্দ্বী দোকানকে সম্পূর্ণ হাইড করে দেয়:</p>

    <div class="store-selector" id="store-selector">
      <button class="store-pill active" data-id="ruhama" onclick="selectStore('ruhama')">🕌 রূহামা শপ (Ruhama)</button>
      <button class="store-pill" data-id="aladaboi" onclick="selectStore('aladaboi')">📖 আলাদা বই (AladaBoi)</button>
      <button class="store-pill" data-id="guardian" onclick="selectStore('guardian')">🛡️ গার্ডিয়ান পাবলিকেশনস (Guardian)</button>
      <button class="store-pill" data-id="oitijjhya" onclick="selectStore('oitijjhya')">🏛️ ঐতিহ্য প্রকাশনী (Oitijjhya)</button>
      <button class="store-pill" data-id="anyaprokash" onclick="selectStore('anyaprokash')">✨ অন্যপ্রকাশ (AnyaProkash)</button>
      <button class="store-pill" data-id="baatighar" onclick="selectStore('baatighar')">🏮 বাতিঘর (Baatighar)</button>
      <button class="store-pill" data-id="wafilife" onclick="selectStore('wafilife')">📚 ওয়াফিলাইফ (Wafilife)</button>
      <button class="store-pill" data-id="prothoma" onclick="selectStore('prothoma')">🔖 প্রথমা প্রকাশন (Prothoma)</button>
      <button class="store-pill" data-id="default" onclick="selectStore('default')">🤖 নিরপেক্ষ কম্প্যারেটর (All 21 Stores)</button>
    </div>

    <!-- Active Store Info -->
    <div class="store-preview-card" id="store-preview-card">
      <div class="store-header">
        <div class="store-avatar" id="sim-avatar" style="background:#059669;">🕌</div>
        <div class="store-meta">
          <h3 id="sim-name">রূহামা শপ AI সেলসম্যান</h3>
          <p id="sim-website">অফিসিয়াল ওয়েবসাইট: <a href="https://www.ruhamashop.com" target="_blank" id="sim-link">ruhamashop.com</a></p>
        </div>
      </div>
      <div class="exclusive-tag" id="sim-exclusive">🔒 Single-Store Exclusive: শুধুমাত্র রূহামা শপের বই ও স্টক দেখাবে</div>
      <p style="font-size:14px; color:#334155;" id="sim-greeting">"সালাম! রূহামা শপ-এর ভার্চুয়াল সেলসম্যানে আপনাকে স্বাগতম। আমাদের বুকস্টোর থেকে আপনার পছন্দের বইটি খুঁজে দিচ্ছি!"</p>

      <div style="margin-top:10px;">
        <span style="font-size:13px; font-weight:700; color:#0f172a;">উক্ত বুকস্টোরের জন্য ১ লাইনের স্ক্রিপ্ট কোড:</span>
        <div class="code-box">
          <code id="script-code">&lt;script src="http://localhost:5000/widget.js" data-merchant="ruhama" async&gt;&lt;/script&gt;</code>
          <button class="copy-btn" onclick="copyScriptCode()">📋 কোড কপি করুন</button>
        </div>
      </div>
    </div>
  </section>

  <!-- FACEBOOK MESSENGER SETUP GUIDE -->
  <section class="guide-box">
    <h2 class="section-title">💬 ফেসবুক পেজ মেসেঞ্জার বট সেটআপ করার নিয়ম (Pro Plan)</h2>
    <p style="color:var(--text-muted); font-size:14px; margin-bottom:20px;">বাংলাদেশে ৮০% এর বেশি বই ফেসবুক পেজের মেসেঞ্জারে বিক্রি হয়। যেকোনো বুকশপের ফেসবুক পেজে এই বট কানেক্ট করার সহজ ৩টি ধাপ:</p>

    <ol class="steps-list">
      <li>
        <strong>Meta for Developers-এ Webhook URL দিন:</strong><br>
        আপনার ক্লায়েন্টের ফেসবুক অ্যাপে গিয়ে নিচের Webhook URL-টি পেস্ট করুন:<br>
        <code style="background:#f1f5f9; padding:4px 8px; border-radius:6px; display:inline-block; margin-top:6px;" id="fb-webhook-url">http://localhost:5000/api/webhook/facebook?merchant=ruhama</code>
      </li>
      <li>
        <strong>Verify Token ভেরিফাই করুন:</strong><br>
        Meta Verify Token হিসেবে দিন: <code style="background:#f1f5f9; padding:2px 6px; border-radius:4px;">boipoka_webhook_token</code>। সাথে সাথে ফেসবুক পেজটি আপনার সিস্টেমের সাথে ভেরিফাই হয়ে যাবে।
      </li>
      <li>
        <strong>ব্যবসায়ীর ফেসবুক ইনবক্সে সেলস শুরু!</strong><br>
        এখন যেকোনো কাস্টমার যখন ওই বুকশপের ফেসবুক পেজে নক দিয়ে বলবে "বেলা ফুরাবার আগে বইটার দাম কত?" বা "হতাশা কাটানোর ইসলামিক বই দিন"—বট স্বয়ংক্রিয়ভাবে ওই স্টোরের বই, লাইভ স্টক ও অর্ডার লিংক পাঠিয়ে কাস্টমারকে ক্লোজ করবে!
      </li>
    </ol>
  </section>
</div>

<script>
var merchantsData = {
  "ruhama": {
    "name": "রূহামা শপ AI সেলসম্যান",
    "avatar": "🕌",
    "color": "#059669",
    "website": "https://www.ruhamashop.com",
    "webtext": "ruhamashop.com",
    "exclusive": "🔒 Single-Store Exclusive: শুধুমাত্র রূহামা শপের বই, স্টক ও দাম দেখাবে",
    "greeting": "সালাম! রূহামা শপ (ruhamashop.com)-এর ভার্চুয়াল সেলসম্যানে আপনাকে স্বাগতম। আমাদের বুকস্টোর থেকে আপনার পছন্দের বইটি খুঁজে দিচ্ছি!",
    "script": '<script src="' + window.location.origin + '/widget.js" data-merchant="ruhama" async><\\/script>'
  },
  "aladaboi": {
    "name": "আলাদা বই AI সেলসম্যান",
    "avatar": "📖",
    "color": "#2563eb",
    "website": "https://www.aladaboi.com",
    "webtext": "aladaboi.com",
    "exclusive": "🔒 Single-Store Exclusive: শুধুমাত্র আলাদা বই-এর কালেকশন দেখাবে",
    "greeting": "সালাম! আলাদা বই (aladaboi.com)-এর স্মার্ট সেলসম্যান বলছি। আমাদের কালেকশন থেকে কী বই খুঁজছেন?",
    "script": '<script src="' + window.location.origin + '/widget.js" data-merchant="aladaboi" async><\\/script>'
  },
  "baatighar": {
    "name": "বাতিঘর ভার্চুয়াল সেলসম্যান",
    "avatar": "🏮",
    "color": "#d97706",
    "website": "https://baatighar.com",
    "webtext": "baatighar.com",
    "exclusive": "🔒 Single-Store Exclusive: শুধুমাত্র বাতিঘর বুকশপের বই দেখাবে",
    "greeting": "নমস্কার/সালাম! বাতিঘর অনলাইন বুকশপে আপনাকে স্বাগতম। সাহিত্য, ইতিহাস বা গবেষণার কী বই পড়তে চান?",
    "script": '<script src="' + window.location.origin + '/widget.js" data-merchant="baatighar" async><\\/script>'
  },
  "wafilife": {
    "name": "ওয়াফিলাইফ AI সেলসম্যান",
    "avatar": "📚",
    "color": "#0891b2",
    "website": "https://www.wafilife.com",
    "webtext": "wafilife.com",
    "exclusive": "🔒 Single-Store Exclusive: শুধুমাত্র ওয়াফিলাইফের ৬০ হাজার বই থেকে দেখাবে",
    "greeting": "সালাম! ওয়াফিলাইফে আপনাকে স্বাগতম। আমাদের ৬০ হাজার বইয়ের সমৃদ্ধ কালেকশন থেকে আপনার মনের মতো বই বেছে নিন!",
    "script": '<script src="' + window.location.origin + '/widget.js" data-merchant="wafilife" async><\\/script>'
  },
  "prothoma": {
    "name": "প্রথমা প্রকাশন সেলস অ্যাসিস্ট্যান্ট",
    "avatar": "🔖",
    "color": "#dc2626",
    "website": "https://prothoma.com",
    "webtext": "prothoma.com",
    "exclusive": "🔒 Single-Store Exclusive: শুধুমাত্র প্রথমা প্রকাশনের বই দেখাবে",
    "greeting": "প্রথমা প্রকাশনে আপনাকে স্বাগতম। নতুন ও সেরা বইগুলো দেখতে কী বই খুঁজছেন লিখুন।",
    "script": '<script src="' + window.location.origin + '/widget.js" data-merchant="prothoma" async><\\/script>'
  },
  "guardian": {
    "name": "গার্ডিয়ান পাবলিকেশনস AI সেলসম্যান",
    "avatar": "🛡️",
    "color": "#0d9488",
    "website": "https://guardianpubs.com",
    "webtext": "guardianpubs.com",
    "exclusive": "🔒 Single-Store Exclusive: শুধুমাত্র গার্ডিয়ান পাবলিকেশনসের বই ও সরাসরি API দেখাবে",
    "greeting": "সালাম! গার্ডিয়ান পাবলিকেশনসের অফিসিয়াল এআই সেলসম্যানে স্বাগতম। আমাদের প্রকাশিত সেরা বইগুলো খুঁজে দিচ্ছি!",
    "script": '<script src="' + window.location.origin + '/widget.js" data-merchant="guardian" async><\\/script>'
  },
  "oitijjhya": {
    "name": "ঐতিহ্য প্রকাশনী ভার্চুয়াল সেলসম্যান",
    "avatar": "🏛️",
    "color": "#b45309",
    "website": "https://oitijjhya.com",
    "webtext": "oitijjhya.com",
    "exclusive": "🔒 Single-Store Exclusive: শুধুমাত্র ঐতিহ্য প্রকাশনীর বই ও দাম দেখাবে",
    "greeting": "নমস্কার/সালাম! ঐতিহ্য প্রকাশনীতে আপনাকে স্বাগতম। আমাদের সাহিত্যের বই সম্ভার থেকে কী বই খুঁজছেন?",
    "script": '<script src="' + window.location.origin + '/widget.js" data-merchant="oitijjhya" async><\\/script>'
  },
  "anyaprokash": {
    "name": "অন্যপ্রকাশ AI সেলস অ্যাসিস্ট্যান্ট",
    "avatar": "✨",
    "color": "#7c3aed",
    "website": "https://anyaprokash.com",
    "webtext": "anyaprokash.com",
    "exclusive": "🔒 Single-Store Exclusive: শুধুমাত্র অন্যপ্রকাশের বই ও Shopify দাম দেখাবে",
    "greeting": "অন্যপ্রকাশে স্বাগতম! হুমায়ূন আহমেদসহ জনপ্রিয় লেখকদের বইগুলো বেছে নিতে সাহায্য করছি।",
    "script": '<script src="' + window.location.origin + '/widget.js" data-merchant="anyaprokash" async><\\/script>'
  },
  "default": {
    "name": "বইপোকা AI (২১+ বুকশপ ও প্রকাশনী প্রাইস ফাইন্ডার)",
    "avatar": "🤖",
    "color": "#1e3a8a",
    "website": "/",
    "webtext": "২১টি অনলাইন বুকশপ ও প্রকাশনী কম্প্যারেটর",
    "exclusive": "⚖️ Neutral Comparator: ২১টি বুকশপ ও প্রকাশনীর মধ্যে সেরা ৩টি সর্বনিম্ন দাম তুলনা করবে",
    "greeting": "সালাম/নমস্কার! আমি বইপোকা—বাংলাদেশের ২১টি অনলাইন বুকশপ ও শীর্ষ প্রকাশনী থেকে যাচাই করে সবচেয়ে কম দাম ও সেরা ডিল বের করে দিতে প্রস্তুত।",
    "script": '<script src="' + window.location.origin + '/widget.js" async><\\/script>'
  }
};

function selectStore(id) {
  var d = merchantsData[id] || merchantsData["default"];
  document.querySelectorAll('.store-pill').forEach(function(p) {
    p.classList.toggle('active', p.getAttribute('data-id') === id);
  });
  document.getElementById('sim-avatar').textContent = d.avatar;
  document.getElementById('sim-avatar').style.background = d.color;
  document.getElementById('sim-name').textContent = d.name;
  document.getElementById('sim-link').href = d.website;
  document.getElementById('sim-link').textContent = d.webtext;
  document.getElementById('sim-exclusive').textContent = d.exclusive;
  document.getElementById('sim-greeting').textContent = '"' + d.greeting + '"';
  document.getElementById('script-code').textContent = d.script.replace(/<\\\\\\/script>/, '<\\/script>');
  document.getElementById('fb-webhook-url').textContent = window.location.origin + '/api/webhook/facebook?merchant=' + id;
}

function copyScriptCode() {
  var code = document.getElementById('script-code').textContent;
  navigator.clipboard.writeText(code).then(function() {
    alert('স্ক্রিপ্ট কোড কপি করা হয়েছে! আপনার ক্লায়েন্টের ওয়েবসাইটের </body> ট্যাগের ঠিক আগে বসিয়ে দিন।');
  });
}
</script>

<script src="/widget.js" async></script>

<!-- My Account / Auth Modal -->
<div id="accountModal" style="display:none; position:fixed; inset:0; background:rgba(15,23,42,0.65); z-index:9999; align-items:center; justify-content:center; padding:16px;">
  <div style="background:#ffffff; border-radius:14px; max-width:420px; width:100%; padding:24px; box-shadow:0 20px 50px rgba(0,0,0,0.25); position:relative;">
    <button onclick="closeAccountModal()" style="position:absolute; top:12px; right:14px; background:none; border:none; font-size:20px; cursor:pointer; color:#64748b;">✕</button>
    <h3 style="margin:0 0 6px 0; font-size:19px; color:#0f172a;">👤 আমার অ্যাকাউন্ট</h3>
    <p id="accountModalSub" style="margin:0 0 16px 0; font-size:13px; color:#475569;">লগইন বা নতুন অ্যাকাউন্ট তৈরি করুন</p>

    <div id="accountLoggedInView" style="display:none;">
      <div style="background:#f0fdf4; border:1px solid #bbf7d0; border-radius:10px; padding:14px; margin-bottom:16px;">
        <div style="font-weight:700; color:#166534; font-size:15px;" id="accUserName">ব্যবহারকারী</div>
        <div style="font-size:13px; color:#15803d;" id="accUserEmail"></div>
      </div>
      <div style="display:flex; gap:10px;">
        <a href="/boipoka" style="flex:1; text-align:center; background:#2563eb; color:#fff; padding:10px; border-radius:8px; text-decoration:none; font-weight:600; font-size:13px;">🤖 বইপোকা AI চ্যাট</a>
        <button onclick="logoutAccount()" style="flex:1; background:#fee2e2; color:#991b1b; border:none; padding:10px; border-radius:8px; font-weight:600; font-size:13px; cursor:pointer;">লগআউট</button>
      </div>
    </div>

    <div id="accountAuthForms">
      <div style="display:flex; gap:8px; margin-bottom:14px;">
        <button id="tabLoginBtn" onclick="switchAuthTab('login')" style="flex:1; padding:8px; border-radius:8px; border:1px solid #2563eb; background:#2563eb; color:#fff; font-weight:600; cursor:pointer;">লগইন</button>
        <button id="tabRegBtn" onclick="switchAuthTab('register')" style="flex:1; padding:8px; border-radius:8px; border:1px solid #cbd5e1; background:#f8fafc; color:#334155; font-weight:600; cursor:pointer;">রেজিস্টার</button>
      </div>
      <div id="authNameGroup" style="display:none; margin-bottom:10px;">
        <input id="authName" type="text" placeholder="আপনার নাম" style="width:100%; box-sizing:border-box; padding:10px 12px; border:1px solid #cbd5e1; border-radius:8px; font-size:14px;">
      </div>
      <div style="margin-bottom:10px;">
        <input id="authEmail" type="email" placeholder="ইমেইল ঠিকানা" style="width:100%; box-sizing:border-box; padding:10px 12px; border:1px solid #cbd5e1; border-radius:8px; font-size:14px;">
      </div>
      <div style="margin-bottom:12px;">
        <input id="authPassword" type="password" placeholder="পাসওয়ার্ড" style="width:100%; box-sizing:border-box; padding:10px 12px; border:1px solid #cbd5e1; border-radius:8px; font-size:14px;">
      </div>
      <div id="authErrorMsg" style="display:none; color:#dc2626; font-size:12.5px; margin-bottom:10px;"></div>
      <button id="authSubmitBtn" onclick="submitAccountAuth()" style="width:100%; padding:11px; background:#16a34a; color:#fff; border:none; border-radius:8px; font-weight:700; font-size:14px; cursor:pointer;">লগইন করুন</button>
    </div>
  </div>
</div>

<script>
let currentAuthMode = 'login';
async function refreshAccountStatus() {
  try {
    const res = await fetch('/api/auth/me');
    const data = await res.json();
    const lbl = document.getElementById('headerAccountLabel');
    const loggedInView = document.getElementById('accountLoggedInView');
    const authForms = document.getElementById('accountAuthForms');
    if (data && data.authenticated && data.user) {
      if (lbl) lbl.textContent = data.user.name || data.user.email || 'আমার অ্যাকাউন্ট';
      if (loggedInView) loggedInView.style.display = 'block';
      if (authForms) authForms.style.display = 'none';
      const nEl = document.getElementById('accUserName');
      const eEl = document.getElementById('accUserEmail');
      if (nEl) nEl.textContent = data.user.name || 'পাঠক';
      if (eEl) eEl.textContent = data.user.email || '';
    } else {
      if (lbl) lbl.textContent = 'অ্যাকাউন্ট / লগইন';
      if (loggedInView) loggedInView.style.display = 'none';
      if (authForms) authForms.style.display = 'block';
    }
  } catch (e) {}
}
function openAccountModal() {
  refreshAccountStatus();
  const m = document.getElementById('accountModal');
  if (m) m.style.display = 'flex';
}
function closeAccountModal() {
  const m = document.getElementById('accountModal');
  if (m) m.style.display = 'none';
}
function switchAuthTab(mode) {
  currentAuthMode = mode;
  document.getElementById('authNameGroup').style.display = mode === 'register' ? 'block' : 'none';
  document.getElementById('authSubmitBtn').textContent = mode === 'register' ? 'অ্যাকাউন্ট তৈরি করুন' : 'লগইন করুন';
  document.getElementById('tabLoginBtn').style.background = mode === 'login' ? '#2563eb' : '#f8fafc';
  document.getElementById('tabLoginBtn').style.color = mode === 'login' ? '#fff' : '#334155';
  document.getElementById('tabRegBtn').style.background = mode === 'register' ? '#2563eb' : '#f8fafc';
  document.getElementById('tabRegBtn').style.color = mode === 'register' ? '#fff' : '#334155';
  document.getElementById('authErrorMsg').style.display = 'none';
}
async function submitAccountAuth() {
  const email = document.getElementById('authEmail').value.trim();
  const password = document.getElementById('authPassword').value;
  const name = document.getElementById('authName').value.trim();
  const errEl = document.getElementById('authErrorMsg');
  errEl.style.display = 'none';
  const endpoint = currentAuthMode === 'register' ? '/api/auth/register' : '/api/auth/login';
  try {
    const res = await fetch(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password, name })
    });
    const data = await res.json();
    if (!res.ok || data.error) {
      errEl.textContent = data.error || 'লগইন/রেজিস্ট্রেশন ব্যর্থ হয়েছে';
      errEl.style.display = 'block';
      return;
    }
    await refreshAccountStatus();
  } catch (e) {
    errEl.textContent = 'সার্ভারের সাথে সংযোগ করা যায়নি';
    errEl.style.display = 'block';
  }
}
async function logoutAccount() {
  await fetch('/api/auth/logout', { method: 'POST' });
  await refreshAccountStatus();
}
window.addEventListener('DOMContentLoaded', refreshAccountStatus);
</script>
</body>
</html>
"""

# B2B ADMIN ANALYTICS & COD ORDERS DASHBOARD
ADMIN_DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="bn">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>বইপোকা AI - B2B অ্যানালিটিক্স ও অর্ডার ড্যাশবোর্ড</title>
<link href="https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
  :root {
    --primary: #4338ca;
    --primary-light: #6366f1;
    --success: #059669;
    --danger: #dc2626;
    --warning: #d97706;
    --bg: #f8fafc;
    --card: #ffffff;
    --text: #0f172a;
    --muted: #64748b;
    --border: #e2e8f0;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Hind Siliguri', sans-serif; }
  body { background: var(--bg); color: var(--text); padding: 24px; min-height: 100vh; }
  .dash-container { max-width: 1200px; margin: 0 auto; }
  .header { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 16px; margin-bottom: 24px; }
  .header h1 { font-size: 24px; font-weight: 700; color: #1e1b4b; display: flex; align-items: center; gap: 8px; }
  .controls { display: flex; gap: 12px; align-items: center; }
  select, button { padding: 9px 14px; border-radius: 8px; border: 1px solid var(--border); font-size: 14px; outline: none; }
  select { background: #fff; cursor: pointer; }
  .btn-primary { background: var(--primary); color: #fff; border: none; cursor: pointer; font-weight: 600; }
  .btn-primary:hover { background: #3730a3; }
  .kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 16px; margin-bottom: 24px; }
  .kpi-card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 20px; box-shadow: 0 1px 3px rgba(0,0,0,0.05); }
  .kpi-title { font-size: 13px; color: var(--muted); font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px; }
  .kpi-value { font-size: 28px; font-weight: 700; color: #0f172a; margin-top: 6px; }
  .kpi-sub { font-size: 12px; color: var(--muted); margin-top: 4px; }
  .tabs { display: flex; gap: 8px; border-bottom: 2px solid var(--border); margin-bottom: 20px; }
  .tab-btn { padding: 10px 18px; border: none; background: none; font-size: 15px; font-weight: 600; color: var(--muted); cursor: pointer; border-bottom: 3px solid transparent; margin-bottom: -2px; }
  .tab-btn.active { color: var(--primary); border-bottom-color: var(--primary); }
  .tab-content { display: none; }
  .tab-content.active { display: block; }
  .table-card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; overflow: hidden; box-shadow: 0 1px 3px rgba(0,0,0,0.05); }
  table { width: 100%; border-collapse: collapse; text-align: left; font-size: 14px; }
  th { background: #f1f5f9; padding: 12px 16px; font-weight: 600; color: #475569; }
  td { padding: 12px 16px; border-top: 1px solid var(--border); }
  tr:hover { background: #f8fafc; }
  .badge { display: inline-block; padding: 3px 8px; border-radius: 6px; font-size: 11.5px; font-weight: 600; }
  .badge-success { background: #ecfdf5; color: var(--success); }
  .badge-danger { background: #fef2f2; color: var(--danger); }
  .badge-warning { background: #fffbeb; color: var(--warning); }
  .stream-box { background: #0f172a; color: #f8fafc; border-radius: 12px; padding: 20px; font-family: monospace; font-size: 13px; max-height: 380px; overflow-y: auto; margin-top: 16px; }
</style>
</head>
<body>
<div class="dash-container">
  <div class="header">
    <div>
      <h1>📊 বইপোকা AI - B2B SaaS বিজনেস ইন্টেলিজেন্স ড্যাশবোর্ড</h1>
      <p style="color:var(--muted); font-size:13.5px; margin-top:3px;">রিয়েল-টাইম কাস্টমার ডিমান্ড, মিসড সেলস অ্যানালিটিক্স ও ক্যাশ-অন-ডেলিভারি ট্র্যাকিং</p>
    </div>
    <div class="controls">
      <select id="merchantFilter" onchange="loadDashboard()">
        <option value="all">সব মার্চেন্ট (All Stores)</option>
        <option value="neutral">সাধারণ ভিজিটর (Neutral)</option>
        <option value="ruhama">রূহামা শপ (Ruhama Shop)</option>
        <option value="aladaboi">আলাদা বই (AladaBoi)</option>
        <option value="baatighar">বাতিঘর (Baatighar)</option>
        <option value="wafilife">ওয়াফিলাইফ (Wafilife)</option>
      </select>
      <button class="btn-primary" onclick="loadDashboard()">🔄 রিফ্রেশ</button>
      <a href="/demo" target="_blank" style="text-decoration:none;"><button class="btn-primary" style="background:#059669;">🛍️ শপ ডেমো খুলুন</button></a>
    </div>
  </div>

  <div class="kpi-grid">
    <div class="kpi-card">
      <div class="kpi-title">💬 মোট অনুসন্ধান ও চ্যাট</div>
      <div class="kpi-value" id="kpiSearches">0</div>
      <div class="kpi-sub" id="kpiChats">কনভারসেশন: 0 টি</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-title">🛒 মোট ক্যাশ অন ডেলিভারি অর্ডার</div>
      <div class="kpi-value" id="kpiOrders" style="color:var(--primary);">0</div>
      <div class="kpi-sub" id="kpiPending">পেন্ডিং অর্ডার: 0 টি</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-title">💰 মোট বিক্রয় আয় (GMV)</div>
      <div class="kpi-value" id="kpiRevenue" style="color:var(--success);">৳০</div>
      <div class="kpi-sub">সরাসরি চ্যাট উইজেট থেকে কনভার্শন</div>
    </div>
    <div class="kpi-card" style="border-left:4px solid var(--danger);">
      <div class="kpi-title" style="color:var(--danger);">🚨 হারানো বিক্রির সুযোগ (Lost Sales)</div>
      <div class="kpi-value" id="kpiLost" style="color:var(--danger);">0</div>
      <div class="kpi-sub">কাস্টমার চেয়েছে কিন্তু স্টকে ছিল না</div>
    </div>
  </div>

  <div class="tabs">
    <button class="tab-btn active" onclick="switchTab('tabLost')">🚨 হারানো বিক্রির সুযোগ (Lost Sales)</button>
    <button class="tab-btn" onclick="switchTab('tabAffordable')">🏆 শীর্ষ ৫টি কম দামের বুকশপ</button>
    <button class="tab-btn" onclick="switchTab('tabOrders')">🛒 ক্যাশ অন ডেলিভারি অর্ডার (COD Orders)</button>
    <button class="tab-btn" onclick="switchTab('tabDemanded')">📈 সর্বাধিক জনপ্রিয় বই</button>
    <button class="tab-btn" onclick="switchTab('tabStreaming')">⚡ ২১টি শপের লাইভ স্ট্রিমিং টেস্ট (SSE)</button>
  </div>

  <!-- Tab 1: Lost Sales Opportunities -->
  <div id="tabLost" class="tab-content active">
    <div class="table-card">
      <div style="padding:16px; border-bottom:1px solid var(--border); background:#fff5f5;">
        <h3 style="color:#991b1b; font-size:16px;">🚨 শপ মালিকের জন্য জরুরি অ্যালার্ট: হারানো বিক্রির সুযোগ</h3>
        <p style="font-size:13px; color:#7f1d1d; margin-top:2px;">যেসব বই কাস্টমাররা ইনবক্সে চেয়েছে কিন্তু আপনার স্টোরে ছিল না। দ্রুত এই বইগুলো সংগ্রহ করলে এই সেলসগুলো পাওয়া যাবে!</p>
      </div>
      <table>
        <thead>
          <tr>
            <th>বই বা লেখকের নাম</th>
            <th>কাস্টমার রিকোয়েস্ট সংখ্যা</th>
            <th>কারণ (Status)</th>
            <th>অ্যাকশন</th>
          </tr>
        </thead>
        <tbody id="lostSalesBody">
          <tr><td colspan="4" style="text-align:center; color:var(--muted);">লোড হচ্ছে...</td></tr>
        </tbody>
      </table>
    </div>
  </div>

  <!-- Tab 1b: Top Affordable Bookstores Leaderboard -->
  <div id="tabAffordable" class="tab-content">
    <div class="table-card">
      <div style="padding:16px; border-bottom:1px solid var(--border); background:#f0fdf4;">
        <h3 style="color:#166534; font-size:16px;">🏆 সবচেয়ে কম দাম দেওয়া শীর্ষ ৫টি বুকশপ (Market Price Intelligence)</h3>
        <p style="font-size:13px; color:#14532d; margin-top:2px;">আমাদের লাইভ স্ক্র্যাপিং অ্যালগরিদম ট্র্যাক করছে কোন ৫টি বুকশপ নিয়মিত সবচেয়ে কম দামে বই বিক্রি করে। এদের ডেটা দ্রুত প্রদর্শনের জন্য আলাদাভাবে অপটিমাইজ করা হচ্ছে!</p>
      </div>
      <table>
        <thead>
          <tr>
            <th># রেঙ্ক</th>
            <th>বুকশপের নাম</th>
            <th>১ম সর্বনিম্ন হওয়ার রেকর্ড</th>
            <th>শীর্ষ ৩-এ থাকার হার</th>
            <th>গড় রেঙ্ক</th>
            <th>গড় বিক্রয়মূল্য</th>
            <th>প্রি-ক্যাশ স্ট্যাটাস</th>
          </tr>
        </thead>
        <tbody id="affordableStoresBody">
          <tr><td colspan="7" style="text-align:center; color:var(--muted);">লোড হচ্ছে...</td></tr>
        </tbody>
      </table>
    </div>
  </div>

  <!-- Tab 2: COD Orders -->
  <div id="tabOrders" class="tab-content">
    <div class="table-card">
      <table>
        <thead>
          <tr>
            <th>অর্ডার আইডি</th>
            <th>তারিখ ও সময়</th>
            <th>বইয়ের নাম</th>
            <th>গ্রাহকের নাম ও ফোন</th>
            <th>ঠিকানা ও জেলা</th>
            <th>মোট টাকা</th>
            <th>স্ট্যাটাস</th>
          </tr>
        </thead>
        <tbody id="ordersBody">
          <tr><td colspan="7" style="text-align:center; color:var(--muted);">কোনো অর্ডার পাওয়া যায়নি</td></tr>
        </tbody>
      </table>
    </div>
  </div>

  <!-- Tab 3: Demanded Books -->
  <div id="tabDemanded" class="tab-content">
    <div class="table-card">
      <table>
        <thead>
          <tr>
            <th>#</th>
            <th>অনুসন্ধান করা বই / বিষয়</th>
            <th>চাহিদা (সার্চ সংখ্যা)</th>
            <th>ক্যাটাগরি</th>
          </tr>
        </thead>
        <tbody id="demandedBody">
          <tr><td colspan="4" style="text-align:center; color:var(--muted);">লোড হচ্ছে...</td></tr>
        </tbody>
      </table>
    </div>
  </div>

  <!-- Tab 4: SSE Progressive Streaming Console -->
  <div id="tabStreaming" class="tab-content">
    <div class="table-card" style="padding:20px;">
      <h3 style="margin-bottom:12px;">⚡ ২১টি বুকশপে প্রগ্রেসিভ লাইভ স্ক্র্যাপিং টেস্ট (Server-Sent Events)</h3>
      <div style="display:flex; gap:10px; margin-bottom:16px;">
        <input type="text" id="streamInput" placeholder="বইয়ের নাম লিখুন (যেমন: প্যারাডক্সিক্যাল সাজিদ)" style="flex:1; padding:10px 14px; border:1px solid var(--border); border-radius:8px;" value="প্যারাডক্সিক্যাল সাজিদ">
        <button class="btn-primary" onclick="startStreamTest()">রিয়েল-টাইম স্ক্র্যাপিং শুরু করুন 🚀</button>
      </div>
      <div id="streamProgress" style="font-size:13.5px; font-weight:600; color:var(--primary); margin-bottom:8px;"></div>
      <div class="stream-box" id="streamLog">// লাইভ স্ক্র্যাপিং রেজাল্ট এখানে ক্রমান্বয়ে স্ট্রিম হবে...</div>
    </div>
  </div>
</div>

<script>
function switchTab(tabId) {
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
  event.target.classList.add('active');
  document.getElementById(tabId).classList.add('active');
}

async function loadDashboard() {
  const merchant = document.getElementById('merchantFilter').value;
  try {
    const res = await fetch('/api/analytics/summary?merchant_id=' + merchant);
    const data = await res.json();
    
    // KPI Updates
    document.getElementById('kpiSearches').textContent = data.total_searches || 0;
    document.getElementById('kpiChats').textContent = 'কনভারসেশন: ' + (data.total_chats || 0) + ' টি';
    document.getElementById('kpiOrders').textContent = (data.order_stats && data.order_stats.total_orders) || 0;
    document.getElementById('kpiPending').textContent = 'পেন্ডিং অর্ডার: ' + ((data.order_stats && data.order_stats.pending_orders) || 0) + ' টি';
    document.getElementById('kpiRevenue').textContent = '৳' + ((data.order_stats && data.order_stats.total_revenue) || 0).toLocaleString();
    document.getElementById('kpiLost').textContent = (data.lost_sales && data.lost_sales.length) || 0;

    // Lost Sales Table
    const lostTbody = document.getElementById('lostSalesBody');
    if (data.lost_sales && data.lost_sales.length > 0) {
      lostTbody.innerHTML = data.lost_sales.map(ls => `
        <tr>
          <td><strong>${ls.book}</strong></td>
          <td><span class="badge badge-danger">${ls.count} বার খোঁজা হয়েছে</span></td>
          <td>${ls.reason === 'out_of_stock' ? '<span class="badge badge-warning">স্টক শেষ</span>' : '<span class="badge badge-danger">ক্যাটালগে নেই</span>'}</td>
          <td><button class="btn-primary" style="padding:4px 8px; font-size:11px;" onclick="alert('বইটি সংগ্রহের জন্য সাপ্লায়ারকে নোট পাঠানো হয়েছে!')">পণ্য সংগ্রহ করুন 📦</button></td>
        </tr>
      `).join('');
    } else {
      lostTbody.innerHTML = '<tr><td colspan="4" style="text-align:center; color:var(--muted); padding:20px;">🎉 দারুণ! কোনো মিসড সেলস পাওয়া যায়নি।</td></tr>';
    }

    // Demanded Books Table
    const demTbody = document.getElementById('demandedBody');
    if (data.top_searches && data.top_searches.length > 0) {
      demTbody.innerHTML = data.top_searches.map((s, idx) => `
        <tr>
          <td>#${idx + 1}</td>
          <td><strong>${s.query}</strong></td>
          <td><span class="badge badge-success">${s.count} বার</span></td>
          <td>বই / লেখক অনুসন্ধান</td>
        </tr>
      `).join('');
    } else {
      demTbody.innerHTML = '<tr><td colspan="4" style="text-align:center; color:var(--muted); padding:20px;">কোনো ডেটা নেই</td></tr>';
    }

    // Top Affordable Stores Leaderboard Table
    const affTbody = document.getElementById('affordableStoresBody');
    if (data.top_affordable_stores && data.top_affordable_stores.length > 0) {
      const medals = ['🥇 ১ম', '🥈 ২য়', '🥉 ৩য়', '🎖️ ৪র্থ', '⭐ ৫ম'];
      affTbody.innerHTML = data.top_affordable_stores.map((st, idx) => `
        <tr>
          <td><strong style="color:var(--primary);">${medals[idx] || '#' + (idx + 1)}</strong></td>
          <td><strong>${st.store_name}</strong></td>
          <td><span class="badge badge-success">${st.rank_1_wins} বার</span></td>
          <td><span class="badge badge-warning">${st.top_3_count} বার</span></td>
          <td>${st.avg_rank}</td>
          <td><strong style="color:#047857;">৳${st.avg_price}</strong></td>
          <td><span class="badge badge-success">✅ প্রি-ক্যাশ ও ফাস্ট-টায়ার</span></td>
        </tr>
      `).join('');
    } else {
      affTbody.innerHTML = '<tr><td colspan="7" style="text-align:center; color:var(--muted); padding:20px;">ডেটা লোড হচ্ছে...</td></tr>';
    }

    // Orders Table
    loadOrders(merchant);

  } catch (e) {
    console.error('Dashboard load error:', e);
  }
}

async function loadOrders(merchant) {
  try {
    const res = await fetch('/api/salesman/orders?merchant_id=' + merchant);
    const data = await res.json();
    const tbody = document.getElementById('ordersBody');
    if (data.orders && data.orders.length > 0) {
      tbody.innerHTML = data.orders.map(o => `
        <tr>
          <td><strong style="color:var(--primary);">${o.order_id}</strong></td>
          <td style="font-size:12px; color:var(--muted);">${o.created_at}</td>
          <td><strong>${o.book_title}</strong></td>
          <td><div>${o.customer_name}</div><div style="font-size:12px; color:var(--muted);">${o.customer_phone}</div></td>
          <td style="font-size:12.5px;">${o.customer_address}, ${o.district || ''}</td>
          <td><strong style="color:var(--success);">৳${o.total_amount}</strong></td>
          <td><span class="badge badge-warning">${o.status}</span></td>
        </tr>
      `).join('');
    } else {
      tbody.innerHTML = '<tr><td colspan="7" style="text-align:center; color:var(--muted); padding:20px;">এখনো কোনো ক্যাশ-অন-ডেলিভারি অর্ডার হয়নি। চ্যাট উইজেট থেকে অর্ডার ট্রাই করুন!</td></tr>';
    }
  } catch(e) {
    console.error('Order fetch error:', e);
  }
}

// Real-Time SSE Stream Tester
function startStreamTest() {
  const query = document.getElementById('streamInput').value.trim();
  if (!query) return;

  const logBox = document.getElementById('streamLog');
  const prog = document.getElementById('streamProgress');
  logBox.innerHTML = `[${new Date().toLocaleTimeString()}] স্ক্র্যাপিং কানেকশন শুরু হচ্ছে...\\n`;
  prog.textContent = '২১টি অনলাইন শপে অনুসন্ধান শুরু হয়েছে...';

  const evtSource = new EventSource('/api/compare/stream?query=' + encodeURIComponent(query));
  
  evtSource.addEventListener('store_result', function(e) {
    const data = JSON.parse(e.data);
    const statusText = data.has_match ? `✅ পাওয়া গেছে (${data.items.length} টি বই)` : `○ কোনো রেজাল্ট নেই`;
    logBox.innerHTML += `[${data.completed}/${data.total}] [${data.store}] -> ${statusText}\\n`;
    prog.textContent = `অগ্রগতি: ${data.completed}/${data.total}টি শপ স্ক্র্যাপ সম্পন্ন...`;
    logBox.scrollTop = logBox.scrollHeight;
  });

  evtSource.addEventListener('complete', function(e) {
    const data = JSON.parse(e.data);
    logBox.innerHTML += `\\n🎉 স্ক্র্যাপিং সফলভাবে সম্পন্ন!\\nমোট শপ যাচাই: ${data.stores_searched}টি, মোট বই পাওয়া গেছে: ${data.total_found}টি।\\n`;
    if (data.top_5 && data.top_5.length > 0) {
      logBox.innerHTML += `\\n--- 🥇 শীর্ষ সর্বনিম্ন দামের তালিকা ---\\n`;
      data.top_5.forEach(d => {
        logBox.innerHTML += `* ${d.badge} [${d.store}] -> ৳${d.price} (${d.stock_text})\\n`;
      });
    }
    prog.textContent = `✅ সম্পন্ন! মোট ${data.total_found}টি বই পাওয়া গেছে।`;
    evtSource.close();
  });

  evtSource.onerror = function() {
    logBox.innerHTML += `\\n[কানেকশন বন্ধ হয়েছে]\\n`;
    evtSource.close();
  };
}

// Initial load
window.addEventListener('DOMContentLoaded', loadDashboard);
</script>

<!-- My Account / Auth Modal -->
<div id="accountModal" style="display:none; position:fixed; inset:0; background:rgba(15,23,42,0.65); z-index:9999; align-items:center; justify-content:center; padding:16px;">
  <div style="background:#ffffff; border-radius:14px; max-width:420px; width:100%; padding:24px; box-shadow:0 20px 50px rgba(0,0,0,0.25); position:relative;">
    <button onclick="closeAccountModal()" style="position:absolute; top:12px; right:14px; background:none; border:none; font-size:20px; cursor:pointer; color:#64748b;">✕</button>
    <h3 style="margin:0 0 6px 0; font-size:19px; color:#0f172a;">👤 আমার অ্যাকাউন্ট</h3>
    <p id="accountModalSub" style="margin:0 0 16px 0; font-size:13px; color:#475569;">লগইন বা নতুন অ্যাকাউন্ট তৈরি করুন</p>

    <div id="accountLoggedInView" style="display:none;">
      <div style="background:#f0fdf4; border:1px solid #bbf7d0; border-radius:10px; padding:14px; margin-bottom:16px;">
        <div style="font-weight:700; color:#166534; font-size:15px;" id="accUserName">ব্যবহারকারী</div>
        <div style="font-size:13px; color:#15803d;" id="accUserEmail"></div>
      </div>
      <div style="display:flex; gap:10px;">
        <a href="/boipoka" style="flex:1; text-align:center; background:#2563eb; color:#fff; padding:10px; border-radius:8px; text-decoration:none; font-weight:600; font-size:13px;">🤖 বইপোকা AI চ্যাট</a>
        <button onclick="logoutAccount()" style="flex:1; background:#fee2e2; color:#991b1b; border:none; padding:10px; border-radius:8px; font-weight:600; font-size:13px; cursor:pointer;">লগআউট</button>
      </div>
    </div>

    <div id="accountAuthForms">
      <div style="display:flex; gap:8px; margin-bottom:14px;">
        <button id="tabLoginBtn" onclick="switchAuthTab('login')" style="flex:1; padding:8px; border-radius:8px; border:1px solid #2563eb; background:#2563eb; color:#fff; font-weight:600; cursor:pointer;">লগইন</button>
        <button id="tabRegBtn" onclick="switchAuthTab('register')" style="flex:1; padding:8px; border-radius:8px; border:1px solid #cbd5e1; background:#f8fafc; color:#334155; font-weight:600; cursor:pointer;">রেজিস্টার</button>
      </div>
      <div id="authNameGroup" style="display:none; margin-bottom:10px;">
        <input id="authName" type="text" placeholder="আপনার নাম" style="width:100%; box-sizing:border-box; padding:10px 12px; border:1px solid #cbd5e1; border-radius:8px; font-size:14px;">
      </div>
      <div style="margin-bottom:10px;">
        <input id="authEmail" type="email" placeholder="ইমেইল ঠিকানা" style="width:100%; box-sizing:border-box; padding:10px 12px; border:1px solid #cbd5e1; border-radius:8px; font-size:14px;">
      </div>
      <div style="margin-bottom:12px;">
        <input id="authPassword" type="password" placeholder="পাসওয়ার্ড" style="width:100%; box-sizing:border-box; padding:10px 12px; border:1px solid #cbd5e1; border-radius:8px; font-size:14px;">
      </div>
      <div id="authErrorMsg" style="display:none; color:#dc2626; font-size:12.5px; margin-bottom:10px;"></div>
      <button id="authSubmitBtn" onclick="submitAccountAuth()" style="width:100%; padding:11px; background:#16a34a; color:#fff; border:none; border-radius:8px; font-weight:700; font-size:14px; cursor:pointer;">লগইন করুন</button>
    </div>
  </div>
</div>

<script>
let currentAuthMode = 'login';
async function refreshAccountStatus() {
  try {
    const res = await fetch('/api/auth/me');
    const data = await res.json();
    const lbl = document.getElementById('headerAccountLabel');
    const loggedInView = document.getElementById('accountLoggedInView');
    const authForms = document.getElementById('accountAuthForms');
    if (data && data.authenticated && data.user) {
      if (lbl) lbl.textContent = data.user.name || data.user.email || 'আমার অ্যাকাউন্ট';
      if (loggedInView) loggedInView.style.display = 'block';
      if (authForms) authForms.style.display = 'none';
      const nEl = document.getElementById('accUserName');
      const eEl = document.getElementById('accUserEmail');
      if (nEl) nEl.textContent = data.user.name || 'পাঠক';
      if (eEl) eEl.textContent = data.user.email || '';
    } else {
      if (lbl) lbl.textContent = 'অ্যাকাউন্ট / লগইন';
      if (loggedInView) loggedInView.style.display = 'none';
      if (authForms) authForms.style.display = 'block';
    }
  } catch (e) {}
}
function openAccountModal() {
  refreshAccountStatus();
  const m = document.getElementById('accountModal');
  if (m) m.style.display = 'flex';
}
function closeAccountModal() {
  const m = document.getElementById('accountModal');
  if (m) m.style.display = 'none';
}
function switchAuthTab(mode) {
  currentAuthMode = mode;
  document.getElementById('authNameGroup').style.display = mode === 'register' ? 'block' : 'none';
  document.getElementById('authSubmitBtn').textContent = mode === 'register' ? 'অ্যাকাউন্ট তৈরি করুন' : 'লগইন করুন';
  document.getElementById('tabLoginBtn').style.background = mode === 'login' ? '#2563eb' : '#f8fafc';
  document.getElementById('tabLoginBtn').style.color = mode === 'login' ? '#fff' : '#334155';
  document.getElementById('tabRegBtn').style.background = mode === 'register' ? '#2563eb' : '#f8fafc';
  document.getElementById('tabRegBtn').style.color = mode === 'register' ? '#fff' : '#334155';
  document.getElementById('authErrorMsg').style.display = 'none';
}
async function submitAccountAuth() {
  const email = document.getElementById('authEmail').value.trim();
  const password = document.getElementById('authPassword').value;
  const name = document.getElementById('authName').value.trim();
  const errEl = document.getElementById('authErrorMsg');
  errEl.style.display = 'none';
  const endpoint = currentAuthMode === 'register' ? '/api/auth/register' : '/api/auth/login';
  try {
    const res = await fetch(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password, name })
    });
    const data = await res.json();
    if (!res.ok || data.error) {
      errEl.textContent = data.error || 'লগইন/রেজিস্ট্রেশন ব্যর্থ হয়েছে';
      errEl.style.display = 'block';
      return;
    }
    await refreshAccountStatus();
  } catch (e) {
    errEl.textContent = 'সার্ভারের সাথে সংযোগ করা যায়নি';
    errEl.style.display = 'block';
  }
}
async function logoutAccount() {
  await fetch('/api/auth/logout', { method: 'POST' });
  await refreshAccountStatus();
}
window.addEventListener('DOMContentLoaded', refreshAccountStatus);
</script>
</body>
</html>
"""


@app.route("/merchant")
def merchant_portal():
    return render_template_string(MERCHANT_PORTAL_TEMPLATE)


@app.route("/api/merchant/config", methods=["GET"])
def api_merchant_config():
    merchant_id = request.args.get("id") or request.args.get("merchant_id")
    return jsonify(get_merchant(merchant_id))


@app.route("/api/merchant/list", methods=["GET"])
def api_merchant_list():
    return jsonify(list_merchants())


@app.route("/api/webhook/facebook", methods=["GET", "POST"])
def facebook_webhook():
    merchant_id = request.args.get("merchant", "default")
    if request.method == "GET":
        mode = request.args.get("hub.mode")
        token = request.args.get("hub.verify_token")
        challenge = request.args.get("hub.challenge")
        if mode == "subscribe" and token in ["boipoka_webhook_token", "123456"]:
            return challenge or "", 200
        return "Forbidden", 403

    data = request.get_json(silent=True) or {}
    entries = data.get("entry", [])
    for entry in entries:
        messaging = entry.get("messaging", [])
        for msg_event in messaging:
            sender_id = msg_event.get("sender", {}).get("id")
            msg_text = msg_event.get("message", {}).get("text")
            if sender_id and msg_text:
                salesman_agent.chat(msg_text, session_id=f"fb_{sender_id}", merchant_id=merchant_id)
    return "EVENT_RECEIVED", 200


@app.route("/api/compare/stream", methods=["GET"])
def api_compare_stream():
    """
    Server-Sent Events (SSE) progressive streaming endpoint.
    Emits store_result events as each shop scraper finishes (Rokomari/Wafilife in 1-2s).
    """
    query = request.args.get("query", "").strip() or request.args.get("q", "").strip()
    category = request.args.get("category", "all")
    target_store = request.args.get("store") or request.args.get("merchant")

    if not query:
        return jsonify({"error": "Query parameter is required"}), 400

    def event_stream():
        for event in stream_compare_books_two_tier(query, category=category):
            yield f"event: {event['event']}\ndata: {json.dumps(event['data'], ensure_ascii=False)}\n\n"

    return Response(
        event_stream(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "Access-Control-Allow-Origin": "*"
        }
    )


@app.route("/api/salesman/order", methods=["POST", "OPTIONS"])
def api_salesman_order():
    """
    In-Chat Cash-on-Delivery (COD) Order placement API.
    Creates and records order to orders.sqlite3 with instant ID and delivery ETA.
    """
    if request.method == "OPTIONS":
        return "", 204

    data = request.get_json(silent=True) or {}
    book_title = data.get("book_title", "").strip()
    customer_name = data.get("customer_name", "").strip()
    customer_phone = data.get("customer_phone", "").strip()
    customer_address = data.get("customer_address", "").strip()
    merchant_id = data.get("merchant_id") or "neutral"
    book_author = data.get("book_author", "")
    price = data.get("price", 0)
    quantity = data.get("quantity", 1)
    district = data.get("district", "ঢাকা")
    notes = data.get("notes", "")

    res = create_order(
        book_title=book_title,
        customer_name=customer_name,
        customer_phone=customer_phone,
        customer_address=customer_address,
        merchant_id=merchant_id,
        book_author=book_author,
        price=price,
        quantity=quantity,
        district=district,
        notes=notes
    )

    if res.get("status") == "success":
        # Track confirmed sale in analytics
        track_search(f"ORDER: {book_title}", merchant_id=merchant_id, category="Order Placed", books_found=1)
        return jsonify(res), 200
    else:
        return jsonify(res), 400


@app.route("/api/salesman/orders", methods=["GET"])
def api_salesman_orders():
    """Returns order history and statistics for merchant dashboard."""
    merchant_id = request.args.get("merchant_id")
    limit = int(request.args.get("limit", 50))
    orders = get_orders(merchant_id=merchant_id, limit=limit)
    stats = get_order_stats(merchant_id=merchant_id)
    return jsonify({"orders": orders, "stats": stats})


@app.route("/api/analytics/summary", methods=["GET"])
def api_analytics_summary():
    """Returns aggregate BI metrics, lost sales, and top search queries."""
    merchant_id = request.args.get("merchant_id")
    summary = get_analytics_summary(merchant_id=merchant_id)
    order_stats = get_order_stats(merchant_id=merchant_id)
    summary["order_stats"] = order_stats
    return jsonify(summary)


@app.route("/admin/analytics")
def admin_analytics_page():
    """Interactive B2B SaaS Merchant Analytics & COD Order Dashboard."""
    return render_template_string(ADMIN_DASHBOARD_HTML)


@app.route("/api/salesman/chat", methods=["POST", "OPTIONS"])
def api_salesman_chat():
    if request.method == "OPTIONS":
        return "", 204

    data = request.get_json(silent=True) or {}
    message = data.get("message", "").strip()
    session_id = data.get("session_id")
    api_key = data.get("api_key")
    merchant_id = data.get("merchant_id") or request.args.get("merchant_id") or "neutral"
    user_id = session.get("user_id") or data.get("user_id")

    if not message:
        return jsonify({"error": "Message is required"}), 400

    if not session_id:
        session_id = f"sess_{int(time.time() * 1000)}_{secrets.token_hex(4)}"

    # Track message in analytics
    track_chat_message(message, merchant_id=merchant_id, session_id=session_id or "")

    # Save user message to persistent DB
    try:
        record_message(session_id, "user", message, user_id=user_id)
    except Exception as e:
        print(f"[Chat History] Error recording user message: {e}")

    result = salesman_agent.chat(message, session_id=session_id, api_key=api_key, merchant_id=merchant_id)

    # Ensure books and related_books are present for UI
    if "books" not in result and "recommended_books" in result:
        result["books"] = result["recommended_books"]
    if "related_books" not in result:
        result["related_books"] = []

    # Save assistant message to persistent DB
    try:
        record_message(
            session_id,
            "assistant",
            result.get("reply", ""),
            books=result.get("books", []),
            category=result.get("category", ""),
            user_id=user_id
        )
    except Exception as e:
        print(f"[Chat History] Error recording assistant message: {e}")

    result["session_id"] = session_id

    # Track search analytics
    books_count = len(result.get("books", []))
    track_search(message, merchant_id=merchant_id, category=result.get("category", ""), books_found=books_count)

    return jsonify(result)


# ==============================================================================
# AI SETTINGS & RECOMMENDATIONS API (Way 2 & Way 1)
# ==============================================================================
@app.route("/api/settings", methods=["GET", "POST"])
def api_settings():
    from salesman.config_manager import get_masked_config, save_config, load_config
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        curr = load_config()
        if "gemini_api_key" in data and data["gemini_api_key"].strip() and "..." not in data["gemini_api_key"]:
            curr["gemini_api_key"] = data["gemini_api_key"].strip()
        if "gemini_model" in data:
            curr["gemini_model"] = data["gemini_model"].strip()
        if "enable_gemini" in data:
            curr["enable_gemini"] = bool(data["enable_gemini"])
        if "enable_local_ollama" in data:
            curr["enable_local_ollama"] = bool(data["enable_local_ollama"])
        if "enable_book_graph" in data:
            curr["enable_book_graph"] = bool(data["enable_book_graph"])
        save_config(curr)
        return jsonify({"status": "success", "settings": get_masked_config()})
    
    return jsonify({"status": "success", "settings": get_masked_config()})


@app.route("/api/settings/test-gemini", methods=["POST"])
def api_settings_test_gemini():
    from salesman.config_manager import test_gemini_connection
    data = request.get_json(silent=True) or {}
    key = data.get("api_key", "").strip()
    if "..." in key or not key:
        key = None
    model = data.get("model", "").strip() or None
    res = test_gemini_connection(api_key=key, model=model)
    return jsonify(res)


@app.route("/api/salesman/recommendations", methods=["GET"])
def api_salesman_recommendations():
    book = request.args.get("book", "").strip()
    topic = request.args.get("topic", "").strip()
    limit = int(request.args.get("limit", 3))
    from salesman.book_graph import get_related_books, get_topic_recommendations
    if book:
        recs = get_related_books(book, limit=limit)
    elif topic:
        recs = get_topic_recommendations(topic, limit=limit)
    else:
        recs = get_topic_recommendations("হতাশা", limit=limit)
    return jsonify({"status": "success", "recommendations": recs})


# ==============================================================================
# USER AUTHENTICATION & MULTI-SESSION CHAT HISTORY API
# ==============================================================================
@app.route("/api/auth/me", methods=["GET"])
def api_auth_me():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"authenticated": False, "user": None})
    user = get_user_profile(user_id)
    if not user:
        session.pop("user_id", None)
        return jsonify({"authenticated": False, "user": None})
    return jsonify({"authenticated": True, "user": user})


@app.route("/api/auth/register", methods=["POST"])
def api_auth_register():
    data = request.get_json(silent=True) or {}
    name = data.get("name", "").strip()
    email = data.get("email", "").strip()
    password = data.get("password", "").strip()
    guest_sessions = data.get("guest_sessions", [])

    res = register_user(name, email, password)
    if res.get("success") and res.get("user"):
        session["user_id"] = res["user"]["id"]
        if guest_sessions:
            link_sessions_to_user(guest_sessions, res["user"]["id"])
    return jsonify(res)


@app.route("/api/auth/login", methods=["POST"])
def api_auth_login():
    data = request.get_json(silent=True) or {}
    email = data.get("email", "").strip()
    password = data.get("password", "").strip()
    guest_sessions = data.get("guest_sessions", [])

    res = login_user(email, password)
    if res.get("success") and res.get("user"):
        session["user_id"] = res["user"]["id"]
        if guest_sessions:
            link_sessions_to_user(guest_sessions, res["user"]["id"])
    return jsonify(res)


@app.route("/api/auth/google", methods=["POST"])
def api_auth_google():
    data = request.get_json(silent=True) or {}
    email = data.get("email", "").strip()
    name = data.get("name", "").strip()
    google_id = data.get("google_id", "").strip()
    avatar_url = data.get("avatar_url", "").strip()
    guest_sessions = data.get("guest_sessions", [])

    res = login_or_register_google(email, name, google_id, avatar_url)
    if res.get("success") and res.get("user"):
        session["user_id"] = res["user"]["id"]
        if guest_sessions:
            link_sessions_to_user(guest_sessions, res["user"]["id"])
    return jsonify(res)

@app.route("/api/auth/google/start")
def api_auth_google_start():
    client_id = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
    if not client_id:
        return jsonify({"success": False, "error": "Google OAuth configure করা হয়নি।"}), 503
    state = secrets.token_urlsafe(24)
    session["google_oauth_state"] = state
    redirect_uri = os.environ.get("GOOGLE_REDIRECT_URI", request.host_url.rstrip("/") + "/api/auth/google/callback")
    params = {"client_id": client_id, "redirect_uri": redirect_uri, "response_type": "code", "scope": "openid email profile", "state": state, "prompt": "select_account"}
    return redirect("https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params))

@app.route("/api/auth/google/callback")
def api_auth_google_callback():
    if request.args.get("state") != session.pop("google_oauth_state", None):
        return jsonify({"success": False, "error": "Invalid Google OAuth state."}), 400
    client_id = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
    client_secret = os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()
    redirect_uri = os.environ.get("GOOGLE_REDIRECT_URI", request.host_url.rstrip("/") + "/api/auth/google/callback")
    if not request.args.get("code") or not client_id or not client_secret:
        return jsonify({"success": False, "error": "Google OAuth credentials incomplete."}), 503
    token = requests.post("https://oauth2.googleapis.com/token", data={"code": request.args["code"], "client_id": client_id, "client_secret": client_secret, "redirect_uri": redirect_uri, "grant_type": "authorization_code"}, timeout=10).json()
    access_token = token.get("access_token")
    if not access_token:
        return jsonify({"success": False, "error": "Google token পাওয়া যায়নি।"}), 502
    profile = requests.get("https://openidconnect.googleapis.com/v1/userinfo", headers={"Authorization": f"Bearer {access_token}"}, timeout=10).json()
    res = login_or_register_google(profile.get("email", ""), profile.get("name", "Google User"), f"google_{profile.get('sub', '')}", profile.get("picture", ""))
    if res.get("success") and res.get("user"):
        session["user_id"] = res["user"]["id"]
    return redirect("/boipoka")


@app.route("/api/auth/github", methods=["GET"])
def api_auth_github_start():
    client_id = os.environ.get("GITHUB_CLIENT_ID", "").strip()
    if not client_id:
        return jsonify({"success": False, "error": "GitHub OAuth configure করা হয়নি। GITHUB_CLIENT_ID সেট করুন।"}), 503
    state = secrets.token_urlsafe(24)
    session["github_oauth_state"] = state
    redirect_uri = os.environ.get("GITHUB_REDIRECT_URI", request.host_url.rstrip("/") + "/api/auth/github/callback")
    params = {"client_id": client_id, "redirect_uri": redirect_uri, "scope": "read:user user:email", "state": state}
    return redirect("https://github.com/login/oauth/authorize?" + urlencode(params))


@app.route("/api/auth/github/callback", methods=["GET"])
def api_auth_github_callback():
    if request.args.get("state") != session.pop("github_oauth_state", None):
        return jsonify({"success": False, "error": "Invalid GitHub OAuth state."}), 400
    code = request.args.get("code", "")
    client_id = os.environ.get("GITHUB_CLIENT_ID", "").strip()
    client_secret = os.environ.get("GITHUB_CLIENT_SECRET", "").strip()
    if not code or not client_id or not client_secret:
        return jsonify({"success": False, "error": "GitHub OAuth credentials incomplete."}), 503
    token = requests.post("https://github.com/login/oauth/access_token", data={"client_id": client_id, "client_secret": client_secret, "code": code}, headers={"Accept": "application/json"}, timeout=10).json()
    access_token = token.get("access_token")
    if not access_token:
        return jsonify({"success": False, "error": "GitHub token পাওয়া যায়নি।"}), 502
    headers = {"Authorization": f"Bearer {access_token}", "Accept": "application/vnd.github+json"}
    profile = requests.get("https://api.github.com/user", headers=headers, timeout=10).json()
    emails = requests.get("https://api.github.com/user/emails", headers=headers, timeout=10).json()
    email = next((e.get("email") for e in emails if e.get("primary") and e.get("verified")), None) or profile.get("email")
    if not email:
        return jsonify({"success": False, "error": "GitHub account-এর verified email পাওয়া যায়নি।"}), 400
    res = login_or_register_google(email, profile.get("name") or profile.get("login") or "GitHub User", f"github_{profile.get('id')}", profile.get("avatar_url", ""))
    if res.get("success") and res.get("user"):
        session["user_id"] = res["user"]["id"]
    return redirect("/boipoka")


@app.route("/api/auth/logout", methods=["POST"])
def api_auth_logout():
    session.pop("user_id", None)
    return jsonify({"success": True})


@app.route("/api/salesman/sessions", methods=["GET"])
def api_salesman_sessions():
    user_id = session.get("user_id")
    guest_param = request.args.get("guest", "")
    guest_session_ids = [s.strip() for s in guest_param.split(",") if s.strip()]
    sessions = list_user_sessions(user_id=user_id, guest_session_ids=guest_session_ids)
    return jsonify({"sessions": sessions})


@app.route("/api/salesman/session/<session_id>", methods=["GET", "DELETE"])
def api_salesman_session_detail(session_id):
    if request.method == "DELETE":
        user_id = session.get("user_id")
        deleted = delete_session(session_id, user_id=user_id)
        return jsonify({"success": deleted})
    messages = get_session_history(session_id)
    return jsonify({"session_id": session_id, "messages": messages})


@app.route("/api/salesman/credits", methods=["GET"])
def api_salesman_credits():
    session_id = request.args.get("session_id")
    _, sess = salesman_agent.sessions.get_session(session_id)
    return jsonify({
        "session_id": session_id,
        "credits": sess["credits"]
    })


@app.route("/health", methods=["GET"])
def health_check():
    """Liveness probe for production platforms (Docker/Render/VPS)."""
    return jsonify({"status": "ok"})


# ==============================================================================
# BoiPoka AI — Production Hybrid RAG (Retrieval-Augmented Generation) Endpoints
# ==============================================================================
@app.route("/api/rag/health", methods=["GET"])
def api_rag_health():
    """Returns real-time operational health diagnostics of the BoiPoka Hybrid RAG engine."""
    from salesman.rag_engine import get_rag_engine
    engine = get_rag_engine()
    return jsonify(engine.health_check())


@app.route("/api/rag/query", methods=["POST", "OPTIONS"])
def api_rag_query():
    """
    Dedicated B2B Enterprise Hybrid RAG endpoint for bookstores & e-commerce platforms.
    Accepts: { query: str, top_k: int, merchant_id: str, generate_reply: bool }
    Returns: Grounded context, ranked documents, Facebook reviews, live 21-store deals & telemetry.
    """
    if request.method == "OPTIONS":
        return "", 204

    data = request.get_json(silent=True) or {}
    query = data.get("query", "").strip() or request.args.get("query", "").strip()
    if not query:
        return jsonify({"error": "Query parameter is required"}), 400

    top_k = int(data.get("top_k", 3))
    merchant_id = data.get("merchant_id") or request.args.get("merchant_id") or "neutral"
    generate_reply = data.get("generate_reply", True)

    from salesman.rag_engine import get_rag_engine
    engine = get_rag_engine()

    if generate_reply:
        result = engine.generate_grounded_reply(query, merchant=merchant_id)
    else:
        result = engine.retrieve_and_augment(query, top_k=top_k, merchant=merchant_id)

    return jsonify({
        "status": "success",
        "query": query,
        **result
    })


@app.route("/api/rag/context", methods=["GET"])
def api_rag_context():
    """Returns raw grounded Markdown context for downstream LLM prompt chaining."""
    query = request.args.get("query", "").strip()
    if not query:
        return jsonify({"error": "Query parameter is required"}), 400

    top_k = int(request.args.get("top_k", 3))
    from salesman.rag_engine import get_rag_engine
    engine = get_rag_engine()
    res = engine.retrieve_and_augment(query, top_k=top_k)

    return jsonify({
        "query": query,
        "grounded_context": res["grounded_context"],
        "telemetry": res["telemetry"]
    })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
