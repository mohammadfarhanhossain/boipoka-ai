# 📚 BoiPoka AI (বইপোকা এআই) — Omni-Store Book Intelligence & AI Sales Agent

> **Enterprise Architecture Document & Engineering Roadmap**  
> **Role Context:** Forward Deployment Engineering (FDE) | AI Solutions Engineering (SE) | Product Engineering (PE)  
> **Platform Version:** 2.5.0-Production  
> **Target Ecosystem:** 21+ Leading Bangladeshi Online Bookstores & Publishers  

---

## 📑 সূচিপত্র (Table of Contents)
1. [Executive Summary & Value Proposition](#1-executive-summary--value-proposition)
2. [Market Intelligence: রকমারি ও ওয়াফিলাইফ বাদে সবচেয়ে সাশ্রয়ী ৩টি বুকশপ](#2-market-intelligence-cheapest-bookstores-analysis)
3. [End-to-End System Architecture](#3-end-to-end-system-architecture)
4. [Wafilife-Style E-Commerce Storefront & UX Specification](#4-wafilife-style-e-commerce-storefront--ux-specification)
5. [Foundational AI & LLM Training Pipeline (FDE Dataset Pipeline)](#5-foundational-ai--llm-training-pipeline)
6. [Forward Deployment & B2B Client Integration Playbook](#6-forward-deployment--b2b-client-integration-playbook)
7. [API Reference & Technical Specifications](#7-api-reference--technical-specifications)
8. [Developer Quickstart & Verification](#8-developer-quickstart--verification)

---

## 1. Executive Summary & Value Proposition

**BoiPoka AI** হলো বাংলাদেশের সর্বপ্রথম **অমনি-চ্যানেল বুক প্রাইস ইন্টেলিজেন্স প্ল্যাটফর্ম এবং ডোমেন-স্পেসিফিক AI বুক সেলসম্যান**।

### 🎯 সমাধানের মূল চ্যালেঞ্জ (The Problem)
বাংলাদেশের অনলাইন বইয়ের বাজার অত্যন্ত খণ্ডিত (Fragmented)। ২১টিরও বেশি শীর্ষ অনলাইন বুকশপ ও প্রকাশনী (যেমন: রকমারি, ওয়াফিলাইফ, প্রথমা, বাতিঘর, মাকতাবাতুল আশরাফ, আলাদাবই ইত্যাদি) বিদ্যমান থাকা সত্ত্বেও:
1. **ভিন্ন ভিন্ন মূল্য ও ছাড়:** একই বই এক দোকানে ২৫% ছাড়ে পাওয়া গেলেও অন্য দোকানে ১৫% ছাড়ে বিক্রি হয়।
2. **স্টক ঘাটতি:** এক দোকানে স্টক আউট থাকলে গ্রাহককে ম্যানুয়ালি বাকি ২০টি ওয়েবসাইট ঘুরে দেখতে হয়।
3. **অনুপস্থিত ভার্চুয়াল সেলসম্যান:** প্রচলিত বুকশপ ওয়েবসাইটগুলোতে শুধুই ক্যাটালগ সার্চ থাকে; কোনো অভিজ্ঞ সেলসম্যানের মতো বাজেট, জঁনরা বা লেখকের বই সাজেস্ট করার এবং চ্যাট থেকেই সেলস ক্লোজ করার ব্যবস্থা নেই।

### 💡 আমাদের সমাধান (The Solution)
- **ইনস্ট্যান্ট অফলাইন সার্চ (১-২ মিলিসেকেন্ড):** ২,৭০,০০০+ বইয়ের প্রি-স্ক্র্যাপড SQLite FTS5 ডাটাবেজ থেকে নিমেষেই রকমারি, ওয়াফিলাইফ, প্রথমা ও অন্যান্য শীর্ষ স্টোরের প্রাথমিক মূল্য প্রদর্শন।
- **২১টি বুকশপের প্যারালাল লাইভ স্ক্র্যাপিং ও SSE স্ট্রিমিং:** ব্যাকগ্রাউন্ডে প্যারালাল থ্রেডিংয়ের মাধ্যমে লাইভ স্টক ও মূল্য স্ক্র্যাপ করে **সেরা ৫টি কম দাম (Top 5 Lowest Prices)** শীর্ষে ব্যাজসহ সাজানো।
- **বাংলিশ ফনেটিক ও ফাজি সার্চ:** কাস্টমার ইংরেজিতে বা ভুল বানানে লিখলেও (যেমন: `amk shonkhonil karagar boi ta daw`) স্বয়ংক্রিয়ভাবে সঠিক বইটি শনাক্তকরণ।
- **ওয়াকাফিলাইফ-অনুপ্রাণিত স্বয়ংসম্পূর্ণ বুকস্টোর ফ্রন্টএন্ড:** বুক কাভার ইমেজ, সর্বনিম্ন মূল্য ব্যাজ, 'একটু পড়ুন' প্রিভিউ মোডাল এবং চ্যাট থেকেই ১-ক্লিক ক্যাশ-অন-ডেলিভারি (COD) অর্ডার।
- **ফাউন্ডেশনাল বাংলা বুক LLM ট্রেনিং পাইপলাইন:** যেকোনো বুকশপে প্লাগ-অ্যান্ড-প্লে বসানোর জন্য ১,২৮,০০০+ ক্যানোনিকাল বইয়ের ডেটাসেট থেকে Alpaca ও ShareGPT ফরম্যাটে ইনস্ট্রাকশন টিউনিং জেনারেশন।

---

## 2. Market Intelligence: রকমারি ও ওয়াফিলাইফ বাদে সবচেয়ে সাশ্রয়ী ৩টি বুকশপ

আমাদের ২১টি স্ক্র্যাপড ডাটাবেজের (SQLite3 ও CSV) বাস্তবসম্মত ফিল্টারিং অ্যানালাইসিস (`main_price >= 100` এবং `main_price <= 1500`) চালিয়ে দেখা গেছে, রকমারি ও ওয়াফিলাইফ ছাড়াও নিচের ৩টি বুকশপে গড়ে সবচেয়ে বেশি ছাড় ও সর্বনিম্ন গড় মূল্যে বই পাওয়া যায়:

| র‍্যাঙ্ক | বুকশপের নাম | ডোমেন | গড় ডিসকাউন্ট | গড় বইয়ের বিক্রয়মূল্য | ক্যাটালগ সাইজ | বিশেষত্ব |
|:---:|:---|:---|:---:|:---:|:---:|:---|
| 🥇 **১ম** | **মাকতাবাতুল আশরাফ** | `maktabatulashraf.com` | **২৫.১২%** | **৳২৪৮.২** | ২,২৩৭+ বই | ইসলামিক, ইতিহাস ও অনুবাদ সাহিত্যে নিয়মিত ফ্ল্যাট ২৫% ছাড় |
| 🥈 **২য়** | **প্রথমা** | `prothoma.com` | **২৫.১১%** | **৳২৮৮.৮** | ৫৪৮+ বই | সমকালীন সাহিত্য, রাজনীতি, ইতিহাস ও গবেষণাগ্রন্থে সর্বোচ্চ ছাড় |
| 🥉 **৩য়** | **আলাদাবই / বইবাড়ি** | `aladaboi.com` / `boibari.com` | **২২.২০%** | **৳২৩৯.৬ - ৳২৯৭.১** | ৯,০৫০+ বই | মাল্টি-পাবলিশার বইয়ের বিশাল স্টক এবং রকমারির চেয়ে বেশি ছাড় |

> 📌 **বিশেষ পর্যবেক্ষণ:** একক প্রকাশনীর ক্ষেত্রে **ঐতিহ্য (`oitijjhya.com`)** (গড় মূল্য ৳২১৭.০) এবং **অনিন্দ্য প্রকাশ (`anindyaprokash.com`)** (গড় মূল্য ৳২২৬.৮) সবচেয়ে সাশ্রয়ী হলেও মাল্টি-ভেন্ডার বুকশপ হিসেবে উপরোক্ত ৩টি সাইটই সেরা।

---

## 3. End-to-End System Architecture

```mermaid
flowchart TD
    User["👤 কাস্টমার / ইউজার"] --> WebUI["🌐 Wafilife-Style Storefront UI\n(বুক কাভার, সর্বনিম্ন মূল্য ব্যাজ)"]
    User --> Chatbot["💬 BoiPoka AI Floating Widget"]

    subgraph FastTier ["⚡ ইনস্ট্যান্ট অফলাইন টিয়ার (1-2 ms)"]
        WebUI -->|অনুসন্ধান| FTS5["📂 SQLite FTS5 Master Catalog\n(270,000+ Records Across 21 Stores)"]
        FTS5 --> InstantDeals["রকমারি, ওয়াফিলাইফ, প্রথমা, মাকতাবাতুল আশরাফ, আলাদাবই"]
    end

    subgraph LiveTier ["🔄 ব্যাকগ্রাউন্ড লাইভ স্ক্র্যাপিং টিয়ার (SSE Stream)"]
        WebUI -->|Parallel Query| ThreadPool["🧵 ThreadPoolExecutor (21 Workers)"]
        ThreadPool --> Store1["রকমারি"]
        ThreadPool --> Store2["ওয়াফিলাইফ"]
        ThreadPool --> Store3["প্রথমা"]
        ThreadPool --> Store4["বাতিঘর / পিবিএস / অন্যান্য ২১টি..."]
    end

    subgraph IntelligenceEngine ["🧠 Salesman & Data Engine"]
        Chatbot --> Banglish["🔤 Banglish Transliterator\n(Phonetic Disambiguation)"]
        Banglish --> SalesmanEngine["👔 Salesman Reasoning Engine\n(Intent Detection & Sales Closing)"]
        SalesmanEngine --> Cache["💾 Hybrid SQLite Cache (book_cache.sqlite3)"]
        SalesmanEngine --> Analytics["📊 Analytics Tracker (Lost Sales & Trends)"]
    end

    InstantDeals --> Merge["🏆 রেজাল্ট মার্জিং ও র‍্যাংকিং"]
    Store1 & Store2 & Store3 & Store4 --> Merge
    Merge --> OutputView["🥇 Top 5 Lowest Price Deals\n📊 বাকি সব বুকশপের পূর্ণাঙ্গ তালিকা"]
    OutputView --> WebUI
    WebUI --> COD["🛒 1-Click Cash on Delivery Order\n(orders.sqlite3)"]
```

---

## 4. Wafilife-Style E-Commerce Storefront & UX Specification

আমাদের মূল ফ্রন্টএন্ডটি (`app.py` এ পরিবেশিত) বাংলাদেশি পাঠকদের অত্যন্ত পছন্দের **ওয়াফিলাইফ (Wafilife.com)** ডিজাইন ল্যাঙ্গুয়েজকে আধুনিক ও রেসপনসিভ আর্কিটেকচারে রূপান্তর করেছে:

### ৪.১ বুক কাভার ও সর্বনিম্ন মূল্য প্রদর্শন (Book Card Specification)
প্রতিটি বইয়ের কার্ডে নিম্নলিখিত তথ্য ও ফিচার সন্নিবেশিত:
1. **প্রকৃত বুক কাভার ইমেজ:** `cover_resolver.py` এবং `book_images.sqlite3` থেকে লাইভ ও ক্যাশড হাই-রেজোলিউশন কাভার ইমেজ।
2. **সর্বনিম্ন মূল্য ব্যাজ:** `সর্বনিম্ন মূল্য: ৳২১০` (গাঢ় সবুজ ব্যাকগ্রাউন্ড ও বোল্ড ফন্ট), পাশাপাশি নিয়মিত মূল্য (কাটা দাগে) এবং ছাড়ের শতাংশ (`-২৫% ছাড়`)।
3. **দ্বৈত ক্লিক ইন্টারেকশন (Dual-Click UX):**
   - **বইয়ের কার্ড বা কাভারে ক্লিক:** সরাসরি **"📖 একটু পড়ে দেখুন (Sample Look-Inside Preview)"** মোডাল ওপেন হবে।
   - **মূল্য বা "⚡ দাম তুলনা" বাটনে ক্লিক:** সরাসরি **"🏷️ দাম তুলনা (Top 5 Lowest Prices + 21 Stores Table)"** ভিউ ওপেন হবে।
   - **"🛒 অর্ডার করুন (COD)" বাটনে ক্লিক:** পপআপ উইন্ডো থেকেই সরাসরি ক্যাশ-অন-ডেলিভারি ফর্ম ওপেন হবে।

### ৪.২ থ্রি-ট্যাব ইন্টারঅ্যাক্টিভ মোডাল (Interactive Three-Tab Modal)
- **ট্যাব ১ (দাম তুলনা):** ২১টি বুকশপের মধ্যে সেরা ৫টি কম দাম (স্বর্ণপদক 🥇, রৌপ্য 🥈, ব্রোঞ্জ 🥉 ব্যাজসহ) এবং নিচে বাকি সব শপের ড্রপডাউন টেবিল।
- **ট্যাব ২ (একটু পড়ে দেখুন):** বইয়ের ভূমিকা, সূচিপত্র ও প্রথম অধ্যায়ের নমুনা টেক্সট।
- **ট্যাব ৩ (পাঠক রিভিউ):** পাঠকদের ৫-স্টার রেটিং এবং কাস্টম রিভিউ সাবমিট করার ব্যবস্থা।

### ৪.৩ ফ্লোটিং AI সেলসম্যান উইজেট
স্ক্রিনের নিচে ডানপাশে স্থায়ীভাবে ডক করা **"বইপোকা AI"** চ্যাট বাবল। যেখান থেকে কাস্টমার যেকোনো মুহূর্তে বাংলায় বা বাংলিশে কথা বলে বইয়ের পরামর্শ নিতে পারে।

---

## 5. Production Hybrid RAG Architecture (Retrieval-Augmented Generation)

BoiPoka AI-এর মূল মস্তিষ্ক একটি **এন্টারপ্রাইজ-গ্রেড প্রোডাকশন হাইব্রিড RAG (Retrieval-Augmented Generation)** আর্কিটেকচার দ্বারা চালিত: [`salesman/rag_engine.py`](file:///c:/Automation_project/on%20time%20book%20data%20scraping/salesman/rag_engine.py)। এটি কোনো হ্যালুসিনেশন ছাড়াই ২৭০,০০০+ লাইভ ডাটাবেজ রেকর্ড ও ফেসবুক পাঠক ফোরামের মতামত বিশ্লেষণ করে নির্ভুল তথ্য পরিবেশন করে।

```mermaid
flowchart TD
    UserQuery["👤 গ্রাহকের প্রশ্ন / ইনপুট<br/>(যেমন: 'হতাশা কাটানোর বই ফেসবুক রিভিউ সহ দাম কত')"] --> Preprocessing["🔤 কোয়েরি নরমালাইজেশন ও বাংলিশ ট্রান্সলিটারেশন"]
    
    subgraph HybridRetrieval["🚀 স্টেজ ১: হাইব্রিড রিট্রিভাল লেয়ার (সাব-২০ মিলিমেকেন্ড)"]
        Preprocessing --> SparseRetriever["🔍 Sparse Lexical Retriever<br/>• SQLite FTS5 (BM25)<br/>• ইনডেক্সড মাস্টার ক্যাটালগ (269k+)<br/>• বাংলা ফোনেটিক ম্যাচিং"]
        Preprocessing --> DenseRetriever["🧠 Dense Semantic Retriever<br/>• সাবওয়ার্ড N-Gram TF-IDF ভেক্টর স্পেস<br/>• ইন-মেমরি কন্টেন্ট এম্বেডিংস<br/>• কোসাইন সিমিলারিটি স্কোরিং"]
    end
    
    SparseRetriever --> RRF["⚖️ স্টেজ ২: Reciprocal Rank Fusion (RRF)<br/>RRF(d) = Σ w / (k + rank(d))<br/>(k=60, ডাইনামিক ইনটেন্ট ওয়েইটিং)"]
    DenseRetriever --> RRF
    
    subgraph Augmentation["📦 স্টেজ ৩: রিয়েল নলেজ অগমেন্টেশন"]
        RRF --> SocialEnrich["💬 ফেসবুক ও গুডরিডস পাঠক রিভিউ<br/>(বইপোকা ও পাঠশালা ফেসবুক গ্রুপ)"]
        RRF --> PriceEnrich["🏷️ ২১টি বুকশপের লাইভ দরদাম ও সেরা ৫ অফার<br/>(1ms ইনডেক্সড লুকআপ)"]
        RRF --> TOCEnrich["📑 সূচিপত্র ও অভ্যন্তরীণ অধ্যায় ডসিয়ার"]
    end
    
    SocialEnrich --> ContextAssembler["📄 স্টেজ ৪: গ্রাউন্ডেড কনটেক্সট ডসিয়ার এসেম্বলার<br/>(অ্যান্টি-হ্যালুসিনেশন গার্ডরেইল)"]
    PriceEnrich --> ContextAssembler
    TOCEnrich --> ContextAssembler
    
    subgraph Generation["🤖 স্টেজ ৫: প্লাগেবল জেনারেশন লেয়ার"]
        ContextAssembler --> Ollama["Priority 1: Local Ollama (qwen2.5:3b)"]
        ContextAssembler --> Gemini["Priority 2: Cloud Gemini 1.5 Flash API"]
        ContextAssembler --> Heuristic["Priority 3: জিরো-হ্যালুসিনেশন সেলসম্যান সিন্থেসাইজার (100% আপটাইম)"]
    end
    
    Ollama --> Out["💬 গ্রাউন্ডেড রেসপন্স + রিয়েল রিট্রিভাল টেলিমেট্রি"]
    Gemini --> Out
    Heuristic --> Out
```

### ৫.১ হাইব্রিড RAG ইঞ্জিনের ৫টি কোর পিলার
1. **মাল্টি-মডেল নলেজ স্টোর (Multi-Modal Knowledge Store):**
   - **মাস্টার ক্যাটালগ (269,845 রেকর্ডস):** ২১টি বুকশপের বর্তমান দাম, পূর্বের দাম, লিংক ও স্টক স্ট্যাটাস।
   - **এফটিএস৫ ভার্চুয়াল ইনডেক্স (136,019 রেকর্ডস):** বাংলা বই, লেখক ও ক্যাটাগরির জন্য সাব-মিলিমেকেন্ড ফুল-টেক্সট সার্চ।
   - **সোশ্যাল পাঠক ফোরাম রিভিউ (`book_reviews`):** ফেসবুকের শীর্ষ বই গ্রুপ (*বইপোকা, রকমারি বুক ক্লাব, পাঠশালা*) ও গুডরিডস বিডি থেকে ফিল্টারকৃত খাঁটি রিভিউ।
2. **ডেন্স সেমান্টিক ভেক্টরাইজার (Dense Semantic Vectorizer):**
   - পিউর-পাইথন সাবওয়ার্ড ক্যারেক্টার ৩-গ্রাম ও ৪-গ্রাম এবং শব্দ-টোকেন ভেক্টরাইজেশন। কোনো ভারী C-এক্সটেনশন বা ক্র্যাশ ঝুঁকি ছাড়া ১০০% লোকাল কোসাইন সিমিলারিটি ক্যালকুলেশন (<১০ মিলিমেকেন্ড)।
   - সাহিত্যের বিষয়ভিত্তিক সিনোনিম এক্সপানশন (যেমন: হতাশা $\to$ মন খারাপ, ডিপ্রেশন, মানসিক স্বাস্থ্য, প্রশান্তি, আত্মশুদ্ধি)।
3. **রিসিপ্রোকাল র‍্যাঙ্ক ফিউশন (RRF Re-ranker):**
   - স্পার্স ও ডেন্স রিট্রিভাল থেকে পাওয়া ক্যান্ডিডেটদের $RRF(d) = \sum_{m \in \{sparse, dense\}} \frac{w_m}{k + rank_m(d)}$ ফর্মুলা অনুযায়ী একত্রিত করা হয় ($k=60$ স্ট্যান্ডার্ড)।
4. **গ্রাউন্ডেড কনটেক্সট ডসিয়ার (Grounded Context Dossier):**
   - এলএলএম (LLM)-এর জন্য একটি সুনির্দিষ্ট মার্কডাউন ডসিয়ার তৈরি করা হয় যেখানে বইয়ের সারসংক্ষেপ, সূচিপত্র, ফেসবুক রিভিউয়ারদের নাম ও কোট এবং ২১টি শপের দরদাম সংরক্ষিত থাকে। মডেলকে কঠোর নির্দেশ দেওয়া হয় ডসিয়ারের বাইরের কোনো তথ্য বানিয়ে না বলার জন্য।
5. **এন্টারপ্রাইজ টেলিমেট্রি ও অবজারভেবিলিটি (Telemetry & Explainability):**
   - প্রতিটি কোয়েরির জন্য `retrieval_ms`, `sparse_ms`, `dense_ms`, `rrf_fusion_ms`, `total_latency_ms`, `average_confidence` এবং সোর্স অ্যাট্রিবিউশন ট্র্যাক করা হয়।

---

## 6. Foundational AI & LLM Training Pipeline

Forward Deployment Engineer (FDE) এবং AI Solutions Engineer হিসেবে, আমরা একটি ডেডিকেটেড ইনস্ট্রাকশন সিন্থেসিস পাইপলাইন তৈরি করেছি: [`salesman/dataset_pipeline.py`](file:///c:/Automation_project/on%20time%20book%20data%20scraping/salesman/dataset_pipeline.py)।

### ৫.১ ডেটা পাইপলাইনের ধাপসমূহ (Pipeline Stages)
1. **Corpus Extraction & Deduplication:** `master_store_catalog` থেকে ১,২৮,৭৫৬টি অনন্য বাংলা বইয়ের মেটাডেটা (বই, লেখক, প্রকাশনী, বিষয়, ২১টি শপের মূল্য) এক্সট্র্যাক্ট করা।
2. **Synthetic Instruction Synthesis (৫টি ডোমেন সিনারিও):**
   - **Scenario 1 (Price Comparison):** নির্দিষ্ট বইয়ের দাম ও সর্বনিম্ন মূল্যের দোকান জানতে চাওয়া।
   - **Scenario 2 (Budget Recommendations):** নির্দিষ্ট বাজেটের (যেমন: ৳১৫০, ৳২৫০, ৳৫০০) মধ্যে সেরা ৩টি বইয়ের সাজেশনের অনুরোধ।
   - **Scenario 3 (Author Discovery):** নির্দিষ্ট লেখকের বইয়ের তালিকা ও কম দামের শপ বের করা।
   - **Scenario 4 (Banglish Typo-Tolerance):** বাংলিশে বা বানানে ভুল করে বই খোঁজার পর সঠিক বই শনাক্তকরণ।
   - **Scenario 5 (Head-to-Head Comparison):** নির্দিষ্ট দুটি বুকশপের (যেমন: রকমারি বনাম ওয়াফিলাইফ/প্রথমা) মধ্যে বইয়ের দামের তুলনা।
3. **ডুয়াল এক্সপোর্ট ফরম্যাট:**
   - **Alpaca Format (`alpaca_bangla_book_instructions.jsonl`):** QLoRA / SFTTrainer এর জন্য `instruction`, `input`, `output` ফিল্ড।
   - **ShareGPT Format (`sharegpt_bangla_book_instructions.jsonl`):** Conversational multi-turn টিউনিংয়ের জন্য `conversations` ফিল্ড।

### ৫.২ পাইপলাইন এক্সিকিউশন ও বর্তমান ডেটাসেট পরিসংখ্যান
```bash
python salesman/dataset_pipeline.py --samples 1500 --output-dir dataset/
```
- **মোট স্যাম্পল সংখ্যা:** ১,৫০০টি উচ্চমানের বাংলা ইনস্ট্রাকশন পেয়ার।
- **আনুমানিক টোকেন সংখ্যা:** ~৩,৩২,২৩২ টোকেন।
- **টার্গেট মডেল:** `Qwen/Qwen2.5-7B-Instruct`, `meta-llama/Llama-3.1-8B-Instruct`, `mistralai/Mistral-7B-Instruct-v0.3`।

---

## 7. Forward Deployment & B2B Client Integration Playbook

যেকোনো ক্লায়েন্ট বা পার্টনার বুকশপ (যেমন: রূহামা শপ, মাকতাবাতুল আশরাফ, বা নতুন কোনো অনলাইন শপ)-এর জন্য ৩টি উপায়ে BoiPoka ডিপ্লয় করা যায়:

### পদ্ধতি ১: ১-লাইন জাভাস্ক্রিপ্ট উইজেট এম্বেড (Shopify / WooCommerce / Custom)
যেকোনো ওয়েবসাইটে ফুটারের ঠিক পূর্বে নিচের কোডটি বসালেই উইজেট চালু হয়ে যাবে:
```html
<script 
  src="https://your-domain.com/widget.js" 
  data-store="ruhamashop" 
  data-api-key="bb_live_merchant_key" 
  data-exclusive="true"
  defer>
</script>
```
> **Single-Store Exclusive Mode:** যখন `data-exclusive="true"` সেট করা থাকে, তখন বটটি শুধুমাত্র ওই পার্টনার স্টোরের বই, স্টক ও দাম রেকমেন্ড করে।

### পদ্ধতি ২: B2B Enterprise Hybrid RAG API Integration
বুকশপ বা অ্যাপের যেকোনো নিজস্ব চ্যাটবট বা সার্চ বারে BoiPoka-র গ্রাউন্ডেড জ্ঞান ইন্টিগ্রেট করতে:
```bash
curl -X POST http://127.0.0.1:5000/api/rag/query \
  -H "Content-Type: application/json" \
  -d '{"query": "হতাশা কাটানোর বই ফেসবুক রিভিউ সহ দাম কত", "top_k": 3}'
```

### পদ্ধতি ৩: ফেসবুক মেসেঞ্জার ও হোয়াটসঅ্যাপ ওয়েবহুক
- এন্ডপয়েন্ট: `/api/webhook/facebook`
- মেটা ডেভেলপমেন্ট পোর্টালে ওয়েবহুক ভেরিফিকেশন টোকেন দিয়ে কানেক্ট করলেই ফেসবুক পেজের ইনবক্সে বট অটোমেটিক উত্তর দেবে ও অর্ডার গ্রহণ করবে।

---

## 8. API Reference & Technical Specifications

| এন্ডপয়েন্ট | মেথড | ডেসক্রিপশন | রেসপন্স টাইপ |
|:---|:---:|:---|:---:|
| `/` | `GET` | ওয়াফিলাইফ স্টাইলের হোমপেজ, বুকশেলফ ও ব্রাউজ ভিউ | HTML |
| `/subjects`, `/cat/books/subject` | `GET` | ৪৩+ বিষয়ের পূর্ণাঙ্গ ডিরেক্টরি ও লাইভ সার্চ ফিল্টার | HTML |
| `/authors`, `/cat/books/author` | `GET` | ২৫০+ শীর্ষ জনপ্রিয় লেখকের ডিরেক্টরি ও লাইভ ফিল্টার | HTML |
| `/publishers`, `/cat/books/publisher` | `GET` | ২৫০+ প্রকাশনীর পূর্ণাঙ্গ ডিরেক্টরি ও লাইভ ফিল্টার | HTML |
| `/?type=bestseller` | `GET` | রকমারি ও ওয়াফিলাইফ স্টাইলের সর্বাধিক বিক্রিত বেস্টসেলার বই | HTML |
| `/?type=preorder` | `GET` | নতুন রিলিজ ও আসন্ন বইয়ের প্রি-অর্ডার বুকিং ভিউ | HTML |
| `/?subject=<name>` | `GET` | বিষয়ভিত্তিক সকল বইয়ের গ্রিড (কোনো অপ্রাসঙ্গিক দাম তুলনা নেই) | HTML |
| `/?author=<name>` | `GET` | নির্দিষ্ট লেখকের সকল বই ও সর্বনিম্ন মূল্যের গ্রিড | HTML |
| `/?publisher=<name>` | `GET` | নির্দিষ্ট প্রকাশনীর সকল বইয়ের ক্যাটালগ ভিউ | HTML |
| `/api/compare` | `GET` | বইয়ের নাম দিয়ে ২১টি শপে তুলনা | JSON |
| `/api/compare/stream` | `GET` | রিয়েলটাইম সার্ভার-সেন্ট ইভেন্টস (SSE) স্ট্রিমিং | `text/event-stream` |
| `/api/book/compare` | `GET` | নির্দিষ্ট বইয়ের সেরা ৫টি কম দাম ও কাভার ইমেজ | JSON |
| `/api/book/preview` | `GET` | নমুনা অধ্যায় ও সূচিপত্র প্রিভিউ | JSON |
| `/api/book/reviews` | `GET`, `POST` | পাঠক রিভিউ ফেচ ও নতুন রিভিউ সাবমিট | JSON |
| `/api/rag/health` | `GET` | হাইব্রিড RAG ইঞ্জিন হেলথ ও ডাটাবেজ ডায়াগনস্টিকস | JSON |
| `/api/rag/query` | `POST` | এন্টারপ্রাইজ B2B RAG রিট্রিভাল ও গ্রাউন্ডেড জেনারেশন | JSON |
| `/api/rag/context` | `GET` | ডাউনস্ট্রিম এলএলএম-এর জন্য পিউর গ্রাউন্ডেড মার্কডাউন ডসিয়ার | JSON |
| `/api/salesman/chat` | `POST` | AI সেলসম্যান চ্যাট মেসেজ, ChatGPT-স্টাইল অনুসন্ধান ও রেকমেন্ডেশন | JSON |
| `/api/salesman/order` | `POST` | ১-ক্লিক ক্যাশ অন ডেলিভারি (COD) অর্ডার | JSON |
| `/admin/analytics` | `GET` | বিটুবি বিজনেস ইন্টেলিজেন্স ও মোস্ট ডিমান্ডেড ড্যাশবোর্ড | HTML / JSON |

---

## 9. Developer Quickstart & Verification

### ৯.১ ডিপেন্ডেন্সি ইনস্টলেশন
```bash
cd "c:\Automation_project\on time book data scraping"
pip install flask requests beautifulsoup4
```

### ৯.২ RAG টেস্ট স্যুট চালানো (১০/১০ ভেরিফিকেশন)
```bash
python test_rag_pipeline.py
```
> এই টেস্টটি হাইব্রিড রিট্রিভাল, ডেন্স ভেক্টরাইজার, RRF ফিউশন, ফেসবুক রিভিউ হার্ভেস্টিং ও সমস্ত B2B API এন্ডপয়েন্ট স্বয়ংক্রিয়ভাবে যাচাই করে।

### ৯.৩ অ্যাপ্লিকেশন রান করা
```bash
python app.py
```
সার্ভারটি চালু হবে: `http://127.0.0.1:5000`

### ৯.৪ AI ট্রেনিং ডেটাসেট তৈরি করা
```bash
python salesman/dataset_pipeline.py --samples 2000
```
ফাইলগুলো তৈরি হবে `dataset/` ফোল্ডারে:
- `dataset/alpaca_bangla_book_instructions.jsonl`
- `dataset/sharegpt_bangla_book_instructions.jsonl`
- `dataset/dataset_manifest.json`

---

*Authored by the BoiPoka AI Forward Deployment Engineering Team.*
