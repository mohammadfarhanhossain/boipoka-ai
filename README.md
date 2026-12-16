# BoiPoka AI (বইপোকা এআই) - অল-ইন-ওয়ান স্মার্ট বুকস্টোর ও এআই সেলসম্যান প্ল্যাটফর্ম

বইপোকা এআই হলো বাংলাদেশের প্রথম পূর্ণাঙ্গ মাল্টি-বুকশপ এআই সেলসম্যান, হাইব্রিড RAG নলেজ ইঞ্জিন ও ২-ধাপের প্রোগ্রেসিভ প্রাইস কম্প্যারিজন সিস্টেম।

---

## 🌟 প্রধান মডিউল ও সুবিধাসমূহ:

### ১. এআই সেলসম্যান ও চ্যাট অ্যাসিস্ট্যান্ট (`/boipoka`, `/chat`, `/salesman`)
- সম্পূর্ণ বাংলা ন্যাচারাল ল্যাঙ্গুয়েজ প্রসেসিং (NLP) ও ব্যাংলিশ ট্রান্সলিটারেশন।
- ইউজারের বাজেট, রুচি, পছন্দের লেখক ও জনরা অনুযায়ী বুদ্ধিমান বইয়ের রেকমেন্ডেশন।
- গুগল অথেন্টিকেশন ও ইমেইল/পাসওয়ার্ড লগইন সহ মাল্টি-সেশন চ্যাট হিস্ট্রি।

### ২. ২-ধাপের প্রোগ্রেসিভ লাইভ প্রাইস কম্প্যারেটর (২১টি বুকশপ)
- **ধাপ ১:** ইউজার কোনো বইয়ের দাম জানতে চাইলে প্রথমে তাৎক্ষণিকভাবে ৫টি প্রধান বুকশপ (**ওয়াফিলাইফ, রকমারি, আলাদা বই, প্রথমা, ই-বইঘর**) থেকে লাইভ রেসপন্স নিয়ে সর্বনিম্ন দাম প্রদর্শন করে।
- **ধাপ ২:** ব্যাকগ্রাউন্ডে স্বয়ংক্রিয়ভাবে বাকি ১৬টি বুকশপ স্ক্র্যাপ হয়ে Server-Sent Events (SSE) এর মাধ্যমে চ্যাটে রিয়েল-টাইম ফলাফল আপডেট হয়।

### ৩. সোশ্যাল ও ফেসবুক রিভিউ ইন্টিগ্রেশন
- ফেসবুক বুক কমিউনিটি গ্রুপসমূহ এবং গুডরিডস থেকে সংগৃহীত রিয়েল ভেরিফাইড রিভিউ।
- স্প্যাম ও নয়েজ ফিল্টারিং সহ বাংলা সেন্টিমেন্ট স্কোরিং।

### ৪. ইন-চ্যাট ক্যাশ অন ডেলিভারি (COD) চেকআউট
- চ্যাটবক্সের ভেতর থেকেই সরাসরি ক্যাশ অন ডেলিভারিতে পছন্দের বই অর্ডার করার সুবিধা।
- মোবাইল নম্বর ভ্যালিডেশন, জেলাভিত্তিক শিপিং চার্জ এবং স্বয়ংক্রিয় অর্ডার ট্র্যাকিং।

### ৫. এমবেডেবল উইজেট ও মার্চেন্ট পোর্টাল (`/widget.js`, `/merchant`)
- যেকোনো অনলাইন বুকশপ বা ওয়েবসাইটে মাত্র ১ লাইনের স্ক্রিপ্ট ট্যাগে বইপোকা এআই চ্যাটবট ইন্টিগ্রেশন।
- বুকশপ মার্চেন্টদের জন্য পার্টনারশিপ ড্যাশবোর্ড ও অ্যানালিটিক্স।

---

## 🚀 চালু করার নিয়ম:
```bash
python run.py
```
সার্ভারটি ডিফল্টভাবে `http://localhost:5000` এ রান হবে।

- **প্রধান ওয়েবসাইট:** `http://localhost:5000/`
- **বইপোকা এআই চ্যাটবট:** `http://localhost:5000/boipoka`
- **মার্চেন্ট পোর্টাল:** `http://localhost:5000/merchant`
- **অ্যানালিটিক্স ড্যাশবোর্ড:** `http://localhost:5000/admin/analytics`
- **উইজেট ডেমো পেজ:** `http://localhost:5000/demo`

## 🚀 Production deployment (Docker)

```bash
docker compose up -d --build
```

- Entry: `wsgi.py` → `gunicorn wsgi:app` (2 workers × 4 threads; long timeout for SSE price streams). `run.py` (Flask dev server) is development-only.
- Required env (`.env.local`, gitignored): `FLASK_SECRET_KEY` (mandatory when `FLASK_ENV=production` — app refuses to start without it), `DATABASE_URL` (Neon), `GOOGLE_*`/`GITHUB_*` OAuth (redirect URIs must use your deployed origin).
- Secrets: `config.json` and `.env.local` are dockerignored; compose mounts `config.json` read-only at runtime. Alternatively set `GEMINI_API_KEY` env and skip the file.
- Data: SQLite DBs (`catalog_fts.sqlite3` ~308MB, caches, orders, users/chats) are baked into the image from the build context. For persistence across container rebuilds, mount them as volumes or migrate to Postgres (`DATABASE_URL`) — see `plan.md` Track D.
- `master_combined_catalog.csv` is only needed to rebuild the catalogue index; page/search serving uses the prebuilt `catalog_fts.sqlite3`. Without the DB files the catalogue starts empty.
- Health: `GET /health` (liveness) and `GET /api/rag/health` (RAG diagnostics).
