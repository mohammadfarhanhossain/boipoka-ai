"""
BoiPoka AI — Standalone Dedicated Full-Screen Chat Application UI
Features:
- Multi-session chat history sidebar (load, delete, new chat)
- Google & Email Authentication modal & user profile management
- Real-time communication with BoiPoka AI RAG Engine
- Interactive book cards with 21-store price comparison & COD order integration
"""

BOIPOKA_FULLPAGE_HTML = """<!DOCTYPE html>
<html lang="bn">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>বইপোকা AI | BoiPoka AI Book Salesman & Chat</title>
<link href="https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@400;500;600;700&display=swap" rel="stylesheet">
<!-- Google Identity Services (GIS) Client Library -->
<script src="https://accounts.google.com/gsi/client" async defer></script>
<style>
:root {
  --primary: #1e3a8a;
  --primary-light: #2563eb;
  --primary-hover: #1d4ed8;
  --bg-sidebar: #0f172a;
  --bg-chat: #f8fafc;
  --border: #e2e8f0;
  --border-dark: #334155;
  --text-main: #0f172a;
  --text-muted: #64748b;
  --text-light: #94a3b8;
  --green: #166534;
  --green-bg: #dcfce7;
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: 'Hind Siliguri', -apple-system, BlinkMacSystemFont, sans-serif;
  background: var(--bg-chat);
  color: var(--text-main);
  height: 100vh;
  display: flex;
  overflow: hidden;
}

/* 1. SIDEBAR */
.sidebar {
  width: 290px;
  background: var(--bg-sidebar);
  color: white;
  display: flex;
  flex-direction: column;
  border-right: 1px solid var(--border-dark);
  transition: transform 0.3s ease;
  z-index: 100;
  flex-shrink: 0;
}
.sidebar-header {
  padding: 16px 18px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid rgba(255,255,255,0.08);
}
.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  text-decoration: none;
  color: white;
}
.brand-icon {
  font-size: 26px;
  background: linear-gradient(135deg, #2563eb, #1e3a8a);
  width: 42px;
  height: 42px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 4px 10px rgba(0,0,0,0.3);
}
.brand-text h1 {
  font-size: 17px;
  font-weight: 700;
  line-height: 1.2;
}
.brand-text p {
  font-size: 11px;
  color: var(--text-light);
}

.new-chat-wrap {
  padding: 14px 16px;
}
.btn-new-chat {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  color: white;
  border: 1px solid rgba(255,255,255,0.15);
  border-radius: 10px;
  padding: 10px 14px;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
  font-family: inherit;
  box-shadow: 0 2px 8px rgba(37,99,235,0.3);
}
.btn-new-chat:hover {
  background: linear-gradient(135deg, #1d4ed8, #1e40af);
  transform: translateY(-1px);
}

/* History List */
.history-section {
  flex: 1;
  overflow-y: auto;
  padding: 8px 12px;
}
.history-section::-webkit-scrollbar {
  width: 5px;
}
.history-section::-webkit-scrollbar-thumb {
  background: rgba(255,255,255,0.15);
  border-radius: 4px;
}
.history-title {
  font-size: 11.5px;
  font-weight: 600;
  text-transform: uppercase;
  color: var(--text-light);
  padding: 6px 8px;
  letter-spacing: 0.5px;
}
.history-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-top: 4px;
}
.history-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 9px 12px;
  border-radius: 8px;
  color: #e2e8f0;
  cursor: pointer;
  transition: all 0.15s;
  font-size: 13.5px;
  position: relative;
}
.history-item:hover {
  background: rgba(255,255,255,0.08);
  color: white;
}
.history-item.active {
  background: rgba(37, 99, 235, 0.22);
  color: #93c5fd;
  border: 1px solid rgba(59, 130, 246, 0.3);
  font-weight: 600;
}
.history-item-content {
  display: flex;
  align-items: center;
  gap: 8px;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
  flex: 1;
}
.history-item-icon {
  font-size: 14px;
  opacity: 0.7;
}
.btn-del-history {
  display: none;
  background: none;
  border: none;
  color: #94a3b8;
  cursor: pointer;
  padding: 4px;
  border-radius: 4px;
}
.history-item:hover .btn-del-history {
  display: block;
}
.btn-del-history:hover {
  color: #f87171;
  background: rgba(239,68,68,0.15);
}

/* User Profile / Auth Area */
.sidebar-footer {
  padding: 14px 16px;
  border-top: 1px solid rgba(255,255,255,0.08);
  background: rgba(0,0,0,0.15);
}
.user-profile-box {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.user-avatar-wrap {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  overflow: hidden;
  background: #3b82f6;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  color: white;
  font-size: 14px;
}
.user-avatar-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.user-info {
  flex: 1;
  overflow: hidden;
}
.user-name {
  font-size: 13px;
  font-weight: 600;
  color: white;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.user-email {
  font-size: 11px;
  color: var(--text-light);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.btn-auth-open {
  width: 100%;
  background: rgba(255,255,255,0.1);
  border: 1px solid rgba(255,255,255,0.15);
  color: white;
  padding: 9px 12px;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  transition: all 0.2s;
  font-family: inherit;
}
.btn-auth-open:hover {
  background: rgba(255,255,255,0.18);
}
.btn-logout {
  background: none;
  border: none;
  color: #94a3b8;
  cursor: pointer;
  padding: 6px;
  border-radius: 6px;
}
.btn-logout:hover {
  color: #f87171;
  background: rgba(255,255,255,0.06);
}
.back-to-store-link {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--text-light);
  text-decoration: none;
  margin-top: 10px;
  padding-left: 2px;
}
.back-to-store-link:hover {
  color: #60a5fa;
}

/* 2. MAIN CHAT AREA */
.chat-main {
  flex: 1;
  display: flex;
  flex-direction: column;
  height: 100vh;
  position: relative;
  background: var(--bg-chat);
}

/* Chat Header */
.chat-header {
  height: 60px;
  background: white;
  border-bottom: 1px solid var(--border);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 20px;
  z-index: 10;
}
.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}
.btn-menu-toggle {
  display: none;
  background: none;
  border: none;
  font-size: 20px;
  cursor: pointer;
  color: var(--text-main);
  padding: 4px;
}
.active-chat-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-main);
}
.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}
.status-pill {
  font-size: 12px;
  font-weight: 600;
  color: #166534;
  background: #dcfce7;
  padding: 4px 10px;
  border-radius: 999px;
  display: flex;
  align-items: center;
  gap: 6px;
}
.status-dot {
  width: 7px;
  height: 7px;
  background: #22c55e;
  border-radius: 50%;
  box-shadow: 0 0 6px #22c55e;
}

/* Chat Messages Scroll View */
.chat-scroll-container {
  flex: 1;
  overflow-y: auto;
  padding: 24px 20px;
  display: flex;
  flex-direction: column;
  gap: 20px;
  scroll-behavior: smooth;
}
.chat-content-max {
  max-width: 860px;
  width: 100%;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

/* Welcome Hero Box */
.welcome-hero {
  text-align: center;
  padding: 36px 20px 24px;
  max-width: 680px;
  margin: auto auto;
}
.welcome-hero-icon {
  font-size: 48px;
  background: white;
  width: 80px;
  height: 80px;
  border-radius: 24px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 10px 25px rgba(37,99,235,0.12);
  margin-bottom: 16px;
}
.welcome-hero h2 {
  font-size: 24px;
  font-weight: 700;
  color: #0f172a;
  margin-bottom: 8px;
}
.welcome-hero p {
  font-size: 14.5px;
  color: var(--text-muted);
  line-height: 1.6;
  margin-bottom: 24px;
}
.prompt-chips-grid {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 10px;
}
.prompt-chip-btn {
  background: white;
  border: 1px solid var(--border);
  padding: 8px 16px;
  border-radius: 999px;
  font-size: 13.5px;
  font-weight: 500;
  color: #334155;
  cursor: pointer;
  transition: all 0.2s;
  box-shadow: 0 2px 4px rgba(0,0,0,0.02);
  font-family: inherit;
}
.prompt-chip-btn:hover {
  background: #eff6ff;
  border-color: #93c5fd;
  color: #1d4ed8;
  transform: translateY(-1px);
}

/* Message Rows */
.message-row {
  display: flex;
  gap: 12px;
  animation: fadeIn 0.25s ease-out;
}
@keyframes fadeIn {
  from { opacity: 0; transform: translateY(6px); }
  to { opacity: 1; transform: translateY(0); }
}
.message-row.user {
  justify-content: flex-end;
}
.msg-avatar {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  flex-shrink: 0;
}
.msg-avatar.ai {
  background: linear-gradient(135deg, #1e3a8a, #2563eb);
  color: white;
  box-shadow: 0 2px 6px rgba(30,58,138,0.25);
}
.msg-bubble {
  max-width: 82%;
  padding: 14px 18px;
  border-radius: 16px;
  font-size: 15px;
  line-height: 1.65;
}
.message-row.user .msg-bubble {
  background: linear-gradient(135deg, #1e3a8a, #2563eb);
  color: white;
  border-bottom-right-radius: 4px;
  box-shadow: 0 4px 12px rgba(37,99,235,0.18);
}
.message-row.ai .msg-bubble {
  background: white;
  color: #0f172a;
  border: 1px solid var(--border);
  border-bottom-left-radius: 4px;
  box-shadow: 0 4px 12px rgba(0,0,0,0.03);
}

/* Recommendation Book Cards inside Chat */
.chat-books-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 12px;
  margin-top: 14px;
}
.chat-book-card {
  background: #f8fafc;
  border: 1px solid #cbd5e1;
  border-radius: 12px;
  padding: 12px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 10px;
  transition: all 0.2s;
}
.chat-book-card:hover {
  border-color: #3b82f6;
  background: #ffffff;
  box-shadow: 0 4px 12px rgba(0,0,0,0.06);
}
.chat-book-meta {
  display: flex;
  gap: 10px;
}
.chat-book-img {
  width: 52px;
  height: 72px;
  object-fit: cover;
  border-radius: 6px;
  border: 1px solid #e2e8f0;
  flex-shrink: 0;
  background: #e2e8f0;
}
.chat-book-info {
  flex: 1;
  overflow: hidden;
}
.chat-book-title {
  font-size: 14px;
  font-weight: 700;
  color: #0f172a;
  line-height: 1.3;
  margin-bottom: 4px;
}
.chat-book-author {
  font-size: 12px;
  color: var(--text-muted);
  margin-bottom: 6px;
}
.chat-book-pricing {
  font-size: 14px;
  font-weight: 700;
  color: #166534;
}
.chat-book-store {
  font-size: 11px;
  color: #2563eb;
  font-weight: 600;
}
.chat-book-actions {
  display: flex;
  gap: 6px;
  margin-top: 4px;
}
.btn-chat-compare {
  flex: 1;
  background: #eff6ff;
  border: 1px solid #bfdbfe;
  color: #1d4ed8;
  padding: 6px 8px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  text-align: center;
  font-family: inherit;
}
.btn-chat-compare:hover {
  background: #dbeafe;
}
.btn-chat-order {
  flex: 1;
  background: #166534;
  border: none;
  color: white;
  padding: 6px 8px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  text-align: center;
  font-family: inherit;
}
.btn-chat-order:hover {
  background: #14532d;
}

/* Typing Dots */
.typing-indicator {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 10px 16px;
  background: white;
  border: 1px solid var(--border);
  border-radius: 16px;
  width: fit-content;
}
.dot {
  width: 7px;
  height: 7px;
  background: #94a3b8;
  border-radius: 50%;
  animation: bounce 1.4s infinite;
}
.dot:nth-child(2) { animation-delay: 0.2s; }
.dot:nth-child(3) { animation-delay: 0.4s; }
@keyframes bounce {
  0%, 80%, 100% { transform: scale(0.6); opacity: 0.4; }
  40% { transform: scale(1); opacity: 1; }
}

/* Chat Input Bar */
.chat-input-area {
  padding: 16px 20px 20px;
  background: white;
  border-top: 1px solid var(--border);
}
.chat-input-wrapper {
  max-width: 860px;
  width: 100%;
  margin: 0 auto;
}
.input-box {
  display: flex;
  align-items: center;
  background: #f8fafc;
  border: 1.5px solid #cbd5e1;
  border-radius: 16px;
  padding: 6px 8px 6px 18px;
  transition: all 0.2s;
  box-shadow: 0 2px 6px rgba(0,0,0,0.03);
}
.input-box:focus-within {
  border-color: #2563eb;
  background: white;
  box-shadow: 0 0 0 3px rgba(37,99,235,0.12);
}
.chat-input-field {
  flex: 1;
  border: none;
  background: transparent;
  font-size: 15px;
  font-family: inherit;
  outline: none;
  padding: 8px 0;
  color: var(--text-main);
}
.chat-input-field::placeholder {
  color: #94a3b8;
}
.btn-send-msg {
  background: linear-gradient(135deg, #1e3a8a, #2563eb);
  color: white;
  border: none;
  width: 42px;
  height: 42px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.2s;
  flex-shrink: 0;
}
.btn-send-msg:hover {
  background: linear-gradient(135deg, #1d4ed8, #1e40af);
  transform: scale(1.04);
}
.input-disclaimer {
  text-align: center;
  font-size: 11.5px;
  color: var(--text-muted);
  margin-top: 8px;
}

/* 3. AUTH MODAL (Google & Email Login/Register) */
.modal-overlay {
  display: none;
  position: fixed;
  top: 0; left: 0; right: 0; bottom: 0;
  background: rgba(15, 23, 42, 0.65);
  backdrop-filter: blur(5px);
  z-index: 1000;
  align-items: center;
  justify-content: center;
  padding: 16px;
}
.modal-overlay.active {
  display: flex;
}
.auth-card {
  background: white;
  width: 100%;
  max-width: 420px;
  border-radius: 20px;
  padding: 28px 24px;
  box-shadow: 0 20px 40px rgba(0,0,0,0.25);
  position: relative;
  animation: modalScale 0.25s ease-out;
}
@keyframes modalScale {
  from { opacity: 0; transform: scale(0.95); }
  to { opacity: 1; transform: scale(1); }
}
.modal-close-btn {
  position: absolute;
  top: 18px; right: 18px;
  background: #f1f5f9;
  border: none;
  font-size: 16px;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #64748b;
}
.modal-close-btn:hover { background: #e2e8f0; color: #0f172a; }

.auth-header {
  text-align: center;
  margin-bottom: 20px;
}
.auth-header h3 {
  font-size: 21px;
  font-weight: 700;
  color: #0f172a;
}
.auth-header p {
  font-size: 13px;
  color: var(--text-muted);
  margin-top: 4px;
}

/* Google Sign In Button */
.btn-google-login {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  background: white;
  border: 1.5px solid #cbd5e1;
  padding: 11px 16px;
  border-radius: 12px;
  font-size: 14.5px;
  font-weight: 600;
  color: #1e293b;
  cursor: pointer;
  transition: all 0.2s;
  font-family: inherit;
  box-shadow: 0 2px 4px rgba(0,0,0,0.03);
}
.btn-google-login:hover {
  background: #f8fafc;
  border-color: #94a3b8;
  transform: translateY(-1px);
}
.google-icon-svg {
  width: 20px;
  height: 20px;
}

.auth-divider {
  display: flex;
  align-items: center;
  text-align: center;
  margin: 18px 0;
  color: #94a3b8;
  font-size: 12px;
}
.auth-divider::before, .auth-divider::after {
  content: '';
  flex: 1;
  border-bottom: 1px solid #e2e8f0;
}
.auth-divider span {
  padding: 0 10px;
}

/* Tabs */
.auth-tabs {
  display: flex;
  background: #f1f5f9;
  border-radius: 10px;
  padding: 4px;
  margin-bottom: 18px;
}
.auth-tab {
  flex: 1;
  text-align: center;
  padding: 7px;
  font-size: 13.5px;
  font-weight: 600;
  color: #64748b;
  border-radius: 8px;
  cursor: pointer;
  border: none;
  background: none;
  font-family: inherit;
}
.auth-tab.active {
  background: white;
  color: #0f172a;
  box-shadow: 0 2px 5px rgba(0,0,0,0.06);
}

.auth-form-group {
  margin-bottom: 14px;
}
.auth-form-group label {
  display: block;
  font-size: 12.5px;
  font-weight: 600;
  color: #334155;
  margin-bottom: 6px;
}
.auth-input {
  width: 100%;
  padding: 10px 14px;
  border: 1.5px solid #cbd5e1;
  border-radius: 10px;
  font-size: 14px;
  font-family: inherit;
  outline: none;
}
.auth-input:focus {
  border-color: #2563eb;
  box-shadow: 0 0 0 3px rgba(37,99,235,0.12);
}
.btn-auth-submit {
  width: 100%;
  background: #1e3a8a;
  color: white;
  border: none;
  padding: 12px;
  border-radius: 10px;
  font-size: 15px;
  font-weight: 600;
  cursor: pointer;
  margin-top: 6px;
  font-family: inherit;
  transition: background 0.2s;
}
.btn-auth-submit:hover {
  background: #1d4ed8;
}
.auth-error-msg {
  display: none;
  background: #fef2f2;
  border: 1px solid #fecaca;
  color: #dc2626;
  font-size: 12.5px;
  padding: 8px 12px;
  border-radius: 8px;
  margin-bottom: 14px;
}

/* 4. RESPONSIVE */
@media (max-width: 768px) {
  .sidebar {
    position: fixed;
    top: 0; bottom: 0; left: 0;
    transform: translateX(-100%);
  }
  .sidebar.open {
    transform: translateX(0);
    box-shadow: 0 0 30px rgba(0,0,0,0.5);
  }
  .btn-menu-toggle {
    display: block;
  }
}
/* 5. BOOK-TO-BOOK RECOMMENDATION SECTION (Way 1) */
.chat-related-section {
  margin-top: 14px;
  background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%);
  border: 1.5px solid #cbd5e1;
  border-radius: 14px;
  padding: 12px 14px;
}
.chat-related-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
  flex-wrap: wrap;
  gap: 6px;
}
.chat-related-badge {
  font-size: 13px;
  font-weight: 700;
  color: #1e3a8a;
  display: flex;
  align-items: center;
  gap: 6px;
}
.chat-related-sub {
  font-size: 11px;
  color: #64748b;
  font-weight: 500;
}
.chat-related-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 10px;
}
.chat-related-card {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 10px 12px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  box-shadow: 0 1px 3px rgba(0,0,0,0.04);
  transition: all 0.2s;
}
.chat-related-card:hover {
  border-color: #3b82f6;
  box-shadow: 0 4px 10px rgba(59,130,246,0.12);
  transform: translateY(-2px);
}
.chat-related-top {
  display: flex;
  gap: 10px;
  align-items: flex-start;
}
.chat-related-img {
  width: 44px;
  height: 60px;
  object-fit: cover;
  border-radius: 6px;
  border: 1px solid #e2e8f0;
  flex-shrink: 0;
  background: #f1f5f9;
}
.chat-related-details {
  flex: 1;
  min-width: 0;
}
.chat-related-title {
  font-size: 13.5px;
  font-weight: 700;
  color: #0f172a;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  margin-bottom: 2px;
}
.chat-related-author {
  font-size: 11.5px;
  color: #64748b;
  margin-bottom: 4px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.chat-related-price {
  display: flex;
  align-items: center;
  gap: 8px;
}
.chat-related-price-val {
  font-size: 13.5px;
  font-weight: 800;
  color: #059669;
}
.chat-related-store {
  font-size: 11px;
  color: #64748b;
}
.chat-related-reason {
  margin-top: 8px;
  font-size: 11.5px;
  color: #334155;
  background: #f8fafc;
  padding: 6px 8px;
  border-left: 2.5px solid #2563eb;
  border-radius: 4px;
  line-height: 1.45;
}
.chat-related-actions {
  display: flex;
  gap: 6px;
  margin-top: 10px;
}
.btn-related-chat {
  flex: 1;
  background: #eff6ff;
  color: #1d4ed8;
  border: 1px solid #bfdbfe;
  padding: 6px 8px;
  border-radius: 6px;
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.15s;
  font-family: inherit;
}
.btn-related-chat:hover {
  background: #dbeafe;
  border-color: #93c5fd;
}
.btn-related-compare {
  background: #f8fafc;
  color: #475569;
  border: 1px solid #cbd5e1;
  padding: 6px 8px;
  border-radius: 6px;
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.15s;
  font-family: inherit;
}
.btn-related-compare:hover {
  background: #f1f5f9;
  color: #0f172a;
}

/* 6. AI SETTINGS & CONFIGURATION MODAL (Way 2) */
.btn-settings-toggle {
  background: #f8fafc;
  border: 1px solid #cbd5e1;
  color: #334155;
  padding: 6px 12px;
  border-radius: 9999px;
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 6px;
  transition: all 0.2s;
  font-family: inherit;
}
.btn-settings-toggle:hover {
  background: #e2e8f0;
  color: #0f172a;
}
.settings-card {
  max-width: 520px !important;
  max-height: 90vh;
  overflow-y: auto;
}
.settings-engine-banner {
  background: #ecfdf5;
  border: 1px solid #a7f3d0;
  border-radius: 10px;
  padding: 10px 14px;
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 18px;
  font-size: 13px;
  color: #065f46;
  font-weight: 600;
}
.engine-indicator-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: #10b981;
  box-shadow: 0 0 8px #10b981;
  flex-shrink: 0;
}
.setting-group {
  margin-bottom: 18px;
}
.setting-label-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 6px;
}
.setting-label {
  font-size: 13px;
  font-weight: 700;
  color: #1e293b;
  display: flex;
  align-items: center;
  gap: 6px;
}
.setting-help-link {
  font-size: 11.5px;
  color: #2563eb;
  text-decoration: none;
  font-weight: 600;
}
.setting-help-link:hover {
  text-decoration: underline;
}
.setting-input-wrap {
  position: relative;
  display: flex;
  align-items: center;
}
.setting-input {
  width: 100%;
  padding: 10px 42px 10px 12px;
  border: 1.5px solid #cbd5e1;
  border-radius: 10px;
  font-size: 13.5px;
  font-family: inherit;
  outline: none;
}
.setting-input:focus {
  border-color: #2563eb;
  box-shadow: 0 0 0 3px rgba(37,99,235,0.12);
}
.btn-toggle-key {
  position: absolute;
  right: 10px;
  background: none;
  border: none;
  cursor: pointer;
  font-size: 15px;
  color: #64748b;
}
.setting-hint {
  font-size: 11.5px;
  color: #64748b;
  margin-top: 5px;
  line-height: 1.4;
}
.setting-select {
  width: 100%;
  padding: 10px 12px;
  border: 1.5px solid #cbd5e1;
  border-radius: 10px;
  font-size: 13.5px;
  font-family: inherit;
  outline: none;
  background: white;
}
.toggle-group {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 10px 12px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  gap: 12px;
}
.toggle-info {
  flex: 1;
}
.toggle-title {
  font-size: 13px;
  font-weight: 700;
  color: #0f172a;
}
.toggle-desc {
  font-size: 11.5px;
  color: #64748b;
  margin-top: 2px;
  line-height: 1.4;
}
.switch {
  position: relative;
  display: inline-block;
  width: 44px;
  height: 24px;
  flex-shrink: 0;
}
.switch input { opacity: 0; width: 0; height: 0; }
.slider {
  position: absolute;
  cursor: pointer;
  top: 0; left: 0; right: 0; bottom: 0;
  background-color: #cbd5e1;
  transition: .3s;
  border-radius: 24px;
}
.slider:before {
  position: absolute;
  content: "";
  height: 18px;
  width: 18px;
  left: 3px;
  bottom: 3px;
  background-color: white;
  transition: .3s;
  border-radius: 50%;
}
input:checked + .slider { background-color: #2563eb; }
input:checked + .slider:before { transform: translateX(20px); }

.test-conn-result {
  padding: 10px 14px;
  border-radius: 8px;
  font-size: 12.5px;
  margin-top: 12px;
  font-weight: 600;
}
.test-conn-result.success {
  background: #ecfdf5;
  border: 1px solid #6ee7b7;
  color: #065f46;
}
.test-conn-result.error {
  background: #fef2f2;
  border: 1px solid #fca5a5;
  color: #991b1b;
}

.modal-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px solid #e2e8f0;
  flex-wrap: wrap;
  gap: 10px;
}
.btn-test-conn {
  background: #f1f5f9;
  border: 1px solid #cbd5e1;
  color: #334155;
  padding: 9px 14px;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
  font-family: inherit;
}
.btn-test-conn:hover { background: #e2e8f0; color: #0f172a; }
.btn-primary-save {
  background: #1e3a8a;
  border: none;
  color: white;
  padding: 9px 18px;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
  font-family: inherit;
}
.btn-primary-save:hover { background: #1d4ed8; }
.btn-secondary {
  background: transparent;
  border: 1px solid #cbd5e1;
  color: #64748b;
  padding: 9px 14px;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  font-family: inherit;
}
.btn-secondary:hover { background: #f8fafc; color: #334155; }
</style>
</head>
<body>

<!-- SIDEBAR -->
<aside class="sidebar" id="appSidebar">
  <div class="sidebar-header">
    <a href="/boipoka" class="brand">
      <div class="brand-icon">🤖</div>
      <div class="brand-text">
        <h1>বইপোকা AI</h1>
        <p>স্মার্ট বই কনসালট্যান্ট ও সেলসম্যান</p>
      </div>
    </a>
  </div>

  <div class="new-chat-wrap">
    <button class="btn-new-chat" onclick="startNewChat()">
      <span style="font-size:16px;">+</span> নতুন চ্যাট শুরু করুন
    </button>
  </div>

  <div class="history-section">
    <div class="history-title">সাম্প্রতিক চ্যাট হিস্ট্রি</div>
    <div class="history-list" id="historyList">
      <div style="padding:16px 8px; font-size:12px; color:var(--text-light); text-align:center;">
        হিস্ট্রি লোড হচ্ছে...
      </div>
    </div>
  </div>

  <div class="sidebar-footer">
    <!-- Non-authenticated UI -->
    <div id="unauthBox">
      <button class="btn-auth-open" onclick="openAuthModal()">
        <span>👤</span> সাইন ইন / লগইন করুন
      </button>
      <div style="font-size:11px; color:var(--text-light); text-align:center; margin-top:6px;">
        Google বা Email দিয়ে হিস্ট্রি সংরক্ষণ করুন
      </div>
    </div>

    <!-- Authenticated UI -->
    <div id="authBox" style="display:none;">
      <div class="user-profile-box">
        <div class="user-avatar-wrap" id="userAvatar">U</div>
        <div class="user-info">
          <div class="user-name" id="userName">User</div>
          <div class="user-email" id="userEmail">user@example.com</div>
        </div>
        <button class="btn-logout" title="লগআউট করুন" onclick="handleLogout()">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"></path><polyline points="16 17 21 12 16 7"></polyline><line x1="21" y1="12" x2="9" y2="12"></line></svg>
        </button>
      </div>
    </div>

    <a href="/" class="back-to-store-link">
      <span>🏪</span> মূল বুকস্টোরে ফিরে যান →
    </a>
  </div>
</aside>

<!-- MAIN CHAT CONTAINER -->
<main class="chat-main">
  <!-- Header -->
  <header class="chat-header">
    <div class="header-left">
      <button class="btn-menu-toggle" onclick="toggleSidebar()">☰</button>
      <div class="active-chat-title" id="activeChatHeaderTitle">বইপোকা AI এর সাথে চ্যাট</div>
    </div>
    <div class="header-right" style="display:flex; align-items:center; gap:8px;">
      <div class="status-pill" id="aiStatusPill" onclick="openSettingsModal()" style="cursor:pointer;" title="AI মডেল ও নলেজ গ্রাফ দেখতে ক্লিক করুন">
        <span class="status-dot" id="aiStatusDot" style="background:#10b981;"></span> <span id="aiStatusText">AI ইঞ্জিন</span>
      </div>
      <button class="btn-settings-toggle" onclick="openSettingsModal()" title="AI মডেল ও সেটিংস পরিবর্তন করুন">
        ⚙️ AI সেটিংস
      </button>
      <div class="status-pill">
        <span class="status-dot"></span> ২১টি বুকশপ
      </div>
    </div>
  </header>

  <!-- Messages Scroll Area -->
  <div class="chat-scroll-container" id="chatScroll">
    <div class="chat-content-max" id="chatContent">
      <!-- Default Welcome Hero -->
      <div class="welcome-hero" id="welcomeHero">
        <div class="welcome-hero-icon">🤖</div>
        <h2>বইপোকা AI তে স্বাগতম!</h2>
        <p>আমি আপনার সার্বক্ষণিক পার্সোনাল বই সেলসম্যান। আপনার অনুভূতি, বাজেট বা প্রয়োজন অনুযায়ী বাংলাদেশের <strong>২১টি বুকশপ</strong> থেকে সেরা দামে বই খুঁজে দিতে পারি।</p>
        <div class="prompt-chips-grid">
          <button class="prompt-chip-btn" onclick="sendQuickPrompt('হতাশা ও দুশ্চিন্তা কাটানোর ভালো বই')">🌱 হতাশা ও আত্ম-উন্নয়ন</button>
          <button class="prompt-chip-btn" onclick="sendQuickPrompt('৫০০ টাকার মধ্যে সেরা ইসলামিক বই')">📖 ৫০০ টাকার মধ্যে ইসলামিক বই</button>
          <button class="prompt-chip-btn" onclick="sendQuickPrompt('রহস্য রোমাঞ্চ ও থ্রিলার বই')">🕵️‍♂️ থ্রিলার ও গোয়েন্দা বই</button>
          <button class="prompt-chip-btn" onclick="sendQuickPrompt('হুমায়ূন আহমেদের সেরা উপন্যাস')">✨ হুমায়ূন আহমেদের উপন্যাস</button>
          <button class="prompt-chip-btn" onclick="sendQuickPrompt('ক্যারিয়ার গড়ার সেরা বই')">🎯 ক্যারিয়ার ও স্কিল</button>
          <button class="prompt-chip-btn" onclick="sendQuickPrompt('প্রোগ্রামিং ও পাইথন শেখার বই')">💻 প্রোগ্রামিং বই</button>
        </div>
      </div>
    </div>
  </div>

  <!-- Chat Input Bar -->
  <div class="chat-input-area">
    <div class="chat-input-wrapper">
      <form class="input-box" onsubmit="handleChatSubmit(event)">
        <input type="text" class="chat-input-field" id="chatInputField" placeholder="আপনার অনুভূতি, বাজেট বা বইয়ের নাম লিখুন (যেমন: হতাশা কাটানোর জন্য ৪০০ টাকার মধ্যে বই...)" autocomplete="off">
        <button type="submit" class="btn-send-msg" id="btnSend">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="22" y1="2" x2="11" y2="13"></line><polygon points="22 2 15 22 11 13 2 9 22 2"></polygon></svg>
        </button>
      </form>
      <div class="input-disclaimer">
        বইপোকা AI • বাংলাদেশের ২১টি অনলাইন বুকশপ ও ১,৩৬,০০০+ বইয়ের লাইভ ডাটাবেজ দ্বারা চালিত
      </div>
    </div>
  </div>
</main>

<!-- AUTH MODAL (Google & Email) -->
<div class="modal-overlay" id="authModal" onclick="closeAuthModal(event)">
  <div class="auth-card" onclick="event.stopPropagation();">
    <button class="modal-close-btn" onclick="closeAuthModal()">✕</button>

    <div class="auth-header">
      <div style="font-size:32px; margin-bottom:8px;">🤖</div>
      <h3>বইপোকা AI অ্যাকাউন্টে সাইন ইন</h3>
      <p>আপনার সকল চ্যাট হিস্ট্রি স্থায়ীভাবে ক্লাউডে সংরক্ষণ করুন</p>
    </div>

    <!-- Google Sign-In Button -->
    <button class="btn-google-login" onclick="triggerGoogleSignIn()">
      <svg class="google-icon-svg" viewBox="0 0 48 48">
        <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"/>
        <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"/>
        <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"/>
        <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"/>
      </svg>
      Google দিয়ে চালিয়ে যান
    </button>
    <button class="btn-google-login" style="background:#111827; margin-top:8px;" onclick="window.location.href='/api/auth/github'">
      GitHub দিয়ে চালিয়ে যান
    </button>

    <div class="auth-divider">
      <span>অথবা ইমেইল ব্যবহার করুন</span>
    </div>

    <!-- Segmented Tabs -->
    <div class="auth-tabs">
      <button class="auth-tab active" id="tabLoginBtn" onclick="switchAuthTab('login')">লগইন (Sign In)</button>
      <button class="auth-tab" id="tabRegisterBtn" onclick="switchAuthTab('register')">নতুন অ্যাকাউন্ট (Sign Up)</button>
    </div>

    <div class="auth-error-msg" id="authErrorMsg"></div>

    <!-- Login Form -->
    <form id="loginForm" onsubmit="handleEmailLogin(event)">
      <div class="auth-form-group">
        <label>ইমেইল অ্যাড্রেস</label>
        <input type="email" class="auth-input" id="loginEmail" placeholder="example@email.com" required>
      </div>
      <div class="auth-form-group">
        <label>পাসওয়ার্ড</label>
        <input type="password" class="auth-input" id="loginPassword" placeholder="আপনার পাসওয়ার্ড" required>
      </div>
      <button type="submit" class="btn-auth-submit" id="btnLoginSubmit">লগইন করুন</button>
    </form>

    <!-- Register Form -->
    <form id="registerForm" style="display:none;" onsubmit="handleEmailRegister(event)">
      <div class="auth-form-group">
        <label>আপনার পূর্ণ নাম</label>
        <input type="text" class="auth-input" id="regName" placeholder="যেমন: ফারহান আহমেদ" required>
      </div>
      <div class="auth-form-group">
        <label>ইমেইল অ্যাড্রেস</label>
        <input type="email" class="auth-input" id="regEmail" placeholder="example@email.com" required>
      </div>
      <div class="auth-form-group">
        <label>নতুন পাসওয়ার্ড (কমপক্ষে ৬ অক্ষর)</label>
        <input type="password" class="auth-input" id="regPassword" placeholder="পাসওয়ার্ড লিখুন" minlength="6" required>
      </div>
      <button type="submit" class="btn-auth-submit" id="btnRegSubmit">অ্যাকাউন্ট তৈরি করুন</button>
    </form>
  </div>
</div>

<!-- AI SETTINGS MODAL (Way 2 & Way 1) -->
<div class="modal-overlay" id="settingsModal" onclick="closeSettingsModal(event)">
  <div class="auth-card settings-card" onclick="event.stopPropagation();">
    <button class="modal-close-btn" onclick="closeSettingsModal()">✕</button>

    <div class="auth-header" style="text-align:left; margin-bottom:16px;">
      <div style="display:flex; align-items:center; gap:10px;">
        <span style="font-size:26px;">⚙️</span>
        <div>
          <h3 style="font-size:18px; margin:0; color:#0f172a;">AI মডেল ও রেকমেন্ডেশন সেটিংস</h3>
          <p style="font-size:12px; margin:2px 0 0; color:#64748b;">Google Gemini Flash ও লোকাল নলেজ গ্রাফ কনফিগারেশন</p>
        </div>
      </div>
    </div>

    <!-- Active Engine Status Banner -->
    <div class="settings-engine-banner" id="settingsEngineBanner">
      <span class="engine-indicator-dot" id="bannerDot"></span>
      <div id="bannerText">লোড হচ্ছে...</div>
    </div>

    <!-- Gemini API Key Input -->
    <div class="setting-group">
      <div class="setting-label-row">
        <label class="setting-label" for="inputGeminiKey">
          <span>⚡</span> Google Gemini API Key
        </label>
        <a href="https://aistudio.google.com/app/apikey" target="_blank" class="setting-help-link">
          ফ্রি API Key নিন (AI Studio) ↗
        </a>
      </div>
      <div class="setting-input-wrap">
        <input type="password" id="inputGeminiKey" class="setting-input" placeholder="AIzaSy... কী পেস্ট করুন (বিনামূল্যে ১৫০০ রিকোয়েস্ট/দিন)">
        <button type="button" class="btn-toggle-key" onclick="toggleKeyVisibility()">👁️</button>
      </div>
      <div class="setting-hint">
        API Key দিলে বইপোকা সরাসরি দ্রুতগতির <strong>Gemini 1.5/2.0 Flash</strong> দিয়ে চিন্তা করবে। কী না থাকলে আমাদের স্মার্ট বাংলা হিউরিস্টিক ইঞ্জিন কাজ করবে।
      </div>
    </div>

    <!-- Gemini Model Dropdown -->
    <div class="setting-group">
      <label class="setting-label" for="selectGeminiModel" style="margin-bottom:6px;">
        <span>🧠</span> Gemini মডেল সংস্করণ
      </label>
      <select id="selectGeminiModel" class="setting-select">
        <option value="gemini-1.5-flash">Gemini 1.5 Flash (সুপার ফাস্ট ও নির্ভুল বাংলা)</option>
        <option value="gemini-2.0-flash">Gemini 2.0 Flash (উন্নত লজিক ও রেশনিং)</option>
        <option value="gemini-2.5-flash">Gemini 2.5 Flash (নতুন সংস্করণ)</option>
      </select>
    </div>

    <!-- Book-to-Book Graph Toggle -->
    <div class="setting-group toggle-group">
      <div class="toggle-info">
        <div class="toggle-title">📚 বুক-টু-বুক নলেজ গ্রাফ ও কোলাবোরেটিভ ফিল্টারিং</div>
        <div class="toggle-desc">যেকোনো বইয়ের সাথে সম্পর্কিত বই (যেমন: সাজিদ ⇄ ডাবল স্ট্যান্ডার্ড ⇄ বেলা ফুরাবার আগে) ১ms-এ লাইভ দামসহ সুপারিশ করবে।</div>
      </div>
      <label class="switch">
        <input type="checkbox" id="checkBookGraph" checked>
        <span class="slider"></span>
      </label>
    </div>

    <!-- Local Ollama Toggle -->
    <div class="setting-group toggle-group" style="margin-bottom:12px;">
      <div class="toggle-info">
        <div class="toggle-title">💻 Local Ollama (অফলাইন মোড)</div>
        <div class="toggle-desc">আপনার পিসিতে GPU থাকলে অন করতে পারেন। CPU-তে চালালে গতি কিছুটা ধীর হতে পারে।</div>
      </div>
      <label class="switch">
        <input type="checkbox" id="checkOllama">
        <span class="slider"></span>
      </label>
    </div>

    <!-- Test Connection Result Notification -->
    <div id="testConnResult" class="test-conn-result" style="display:none;"></div>

    <div class="modal-footer">
      <button type="button" class="btn-test-conn" id="btnTestConn" onclick="handleTestGeminiConnection()">
        🔌 টেস্ট কানেকশন
      </button>
      <div style="display:flex; gap:8px;">
        <button type="button" class="btn-secondary" onclick="closeSettingsModal()">বাতিল</button>
        <button type="button" class="btn-primary-save" id="btnSaveSettings" onclick="handleSaveSettings()">
          💾 সংরক্ষণ করুন
        </button>
      </div>
    </div>
  </div>
</div>

<script>
// ==============================================================================
// APP STATE & INITIALIZATION
// ==============================================================================
let currentSessionId = localStorage.getItem('boipoka_current_session') || '';
let currentUser = null;
let guestSessionList = JSON.parse(localStorage.getItem('boipoka_guest_sessions') || '[]');

document.addEventListener('DOMContentLoaded', async () => {
  await checkAuthStatus();
  await loadSessionList();
  await loadSettings();
  
  if (currentSessionId) {
    await loadSessionChat(currentSessionId);
  } else {
    startNewChat();
  }
});

function toggleSidebar() {
  document.getElementById('appSidebar').classList.toggle('open');
}

// ==============================================================================
// AI SETTINGS & CONFIGURATION (Way 2 & Way 1)
// ==============================================================================
let currentSettings = null;

async function loadSettings() {
  try {
    const res = await fetch('/api/settings');
    const data = await res.json();
    if (data.settings) {
      currentSettings = data.settings;
      updateSettingsUI(currentSettings);
    }
  } catch (err) {
    console.error('Settings load error:', err);
  }
}

function updateSettingsUI(cfg) {
  const statusPill = document.getElementById('aiStatusPill');
  const statusDot = document.getElementById('aiStatusDot');
  const statusText = document.getElementById('aiStatusText');
  const bannerDot = document.getElementById('bannerDot');
  const bannerText = document.getElementById('bannerText');

  if (cfg.has_gemini_key && cfg.enable_gemini) {
    if (statusDot) {
      statusDot.style.background = '#10b981';
      statusDot.style.boxShadow = '0 0 8px #10b981';
    }
    if (statusText) statusText.textContent = '⚡ ' + (cfg.gemini_model || 'Gemini Flash');
    if (bannerDot) bannerDot.style.background = '#10b981';
    if (bannerText) bannerText.innerHTML = '<strong>Google Gemini Flash সক্রিয়</strong> (মডেল: ' + (cfg.gemini_model || 'gemini-1.5-flash') + ')';
  } else if (cfg.enable_local_ollama) {
    if (statusDot) {
      statusDot.style.background = '#8b5cf6';
      statusDot.style.boxShadow = '0 0 8px #8b5cf6';
    }
    if (statusText) statusText.textContent = '💻 Ollama (Local)';
    if (bannerDot) bannerDot.style.background = '#8b5cf6';
    if (bannerText) bannerText.innerHTML = '<strong>Local Ollama সক্রিয়</strong> (অফলাইন মোড)';
  } else {
    if (statusDot) {
      statusDot.style.background = '#3b82f6';
      statusDot.style.boxShadow = '0 0 8px #3b82f6';
    }
    if (statusText) statusText.textContent = '⚡ স্মার্ট বাংলা এআই';
    if (bannerDot) bannerDot.style.background = '#3b82f6';
    if (bannerText) bannerText.innerHTML = '<strong>স্মার্ট বাংলা হিউরিস্টিক ইঞ্জিন সক্রিয়</strong> (জিরো লেটেন্সি ও নির্ভুল বাংলা)';
  }

  // Populate modal inputs
  const keyInput = document.getElementById('inputGeminiKey');
  const modelSelect = document.getElementById('selectGeminiModel');
  const graphCheck = document.getElementById('checkBookGraph');
  const ollamaCheck = document.getElementById('checkOllama');

  if (keyInput) {
    if (cfg.has_gemini_key && cfg.gemini_api_key_masked) {
      keyInput.placeholder = 'সংরক্ষিত কী: ' + cfg.gemini_api_key_masked;
    } else {
      keyInput.placeholder = 'AIzaSy... কী পেস্ট করুন (বিনামূল্যে ১৫০০ রিকোয়েস্ট/দিন)';
    }
  }
  if (modelSelect) modelSelect.value = cfg.gemini_model || 'gemini-1.5-flash';
  if (graphCheck) graphCheck.checked = cfg.enable_book_graph !== false;
  if (ollamaCheck) ollamaCheck.checked = !!cfg.enable_local_ollama;
}

function openSettingsModal() {
  const modal = document.getElementById('settingsModal');
  if (modal) {
    modal.classList.add('active');
    const resDiv = document.getElementById('testConnResult');
    if (resDiv) resDiv.style.display = 'none';
    if (currentSettings) updateSettingsUI(currentSettings);
  }
}

function closeSettingsModal(event) {
  if (event && event.target && event.target !== event.currentTarget) return;
  const modal = document.getElementById('settingsModal');
  if (modal) modal.classList.remove('active');
}

function toggleKeyVisibility() {
  const keyInput = document.getElementById('inputGeminiKey');
  if (keyInput) {
    keyInput.type = keyInput.type === 'password' ? 'text' : 'password';
  }
}

async function handleTestGeminiConnection() {
  const btn = document.getElementById('btnTestConn');
  const resultDiv = document.getElementById('testConnResult');
  const keyInput = document.getElementById('inputGeminiKey');
  const modelSelect = document.getElementById('selectGeminiModel');

  btn.disabled = true;
  btn.textContent = '⏳ যাচাই হচ্ছে...';
  resultDiv.style.display = 'none';

  try {
    const rawKey = keyInput ? keyInput.value.trim() : '';
    const model = modelSelect ? modelSelect.value : 'gemini-1.5-flash';

    const res = await fetch('/api/settings/test-gemini', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ api_key: rawKey, model: model })
    });
    const data = await res.json();

    resultDiv.style.display = 'block';
    if (data.success) {
      resultDiv.className = 'test-conn-result success';
      resultDiv.innerHTML = '✅ ' + data.message;
    } else {
      resultDiv.className = 'test-conn-result error';
      resultDiv.innerHTML = '❌ ' + (data.message || 'কানেকশন ব্যর্থ হয়েছে।');
    }
  } catch (err) {
    resultDiv.style.display = 'block';
    resultDiv.className = 'test-conn-result error';
    resultDiv.innerHTML = '❌ টেস্ট করতে গিয়ে ত্রুটি ঘটেছে: ' + err.message;
  } finally {
    btn.disabled = false;
    btn.textContent = '🔌 টেস্ট কানেকশন';
  }
}

async function handleSaveSettings() {
  const btn = document.getElementById('btnSaveSettings');
  const keyInput = document.getElementById('inputGeminiKey');
  const modelSelect = document.getElementById('selectGeminiModel');
  const graphCheck = document.getElementById('checkBookGraph');
  const ollamaCheck = document.getElementById('checkOllama');
  const resultDiv = document.getElementById('testConnResult');

  btn.disabled = true;
  btn.textContent = 'সংরক্ষণ হচ্ছে...';

  try {
    const payload = {
      gemini_model: modelSelect ? modelSelect.value : 'gemini-1.5-flash',
      enable_gemini: true,
      enable_book_graph: graphCheck ? graphCheck.checked : true,
      enable_local_ollama: ollamaCheck ? ollamaCheck.checked : false
    };

    const rawKey = keyInput ? keyInput.value.trim() : '';
    if (rawKey && !rawKey.includes('...')) {
      payload.gemini_api_key = rawKey;
    }

    const res = await fetch('/api/settings', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const data = await res.json();

    if (data.status === 'success' && data.settings) {
      currentSettings = data.settings;
      updateSettingsUI(currentSettings);
      if (keyInput) keyInput.value = '';
      resultDiv.style.display = 'block';
      resultDiv.className = 'test-conn-result success';
      resultDiv.innerHTML = '✅ সেটিংস সফলভাবে সংরক্ষিত হয়েছে!';
      setTimeout(() => {
        closeSettingsModal();
      }, 1200);
    }
  } catch (err) {
    alert('সেটিংস সংরক্ষণে সমস্যা হয়েছে: ' + err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = '💾 সংরক্ষণ করুন';
  }
}

// ==============================================================================
// AUTHENTICATION MANAGEMENT
// ==============================================================================
async function checkAuthStatus() {
  try {
    const res = await fetch('/api/auth/me');
    const data = await res.json();
    if (data.authenticated && data.user) {
      currentUser = data.user;
      renderUserAuth();
    } else {
      currentUser = null;
      renderUserAuth();
    }
  } catch (err) {
    currentUser = null;
    renderUserAuth();
  }
}

function renderUserAuth() {
  const unauthBox = document.getElementById('unauthBox');
  const authBox = document.getElementById('authBox');
  const userNameEl = document.getElementById('userName');
  const userEmailEl = document.getElementById('userEmail');
  const userAvatarEl = document.getElementById('userAvatar');

  if (currentUser) {
    unauthBox.style.display = 'none';
    authBox.style.display = 'block';
    userNameEl.textContent = currentUser.name;
    userEmailEl.textContent = currentUser.email;
    if (currentUser.avatar_url) {
      userAvatarEl.innerHTML = `<img src="${currentUser.avatar_url}" class="user-avatar-img" alt="${currentUser.name}">`;
    } else {
      userAvatarEl.textContent = (currentUser.name || 'U').charAt(0).toUpperCase();
    }
  } else {
    unauthBox.style.display = 'block';
    authBox.style.display = 'none';
  }
}

function openAuthModal() {
  document.getElementById('authErrorMsg').style.display = 'none';
  document.getElementById('authModal').classList.add('active');
}

function closeAuthModal(event) {
  if (!event || event.target.id === 'authModal' || event.target.classList.contains('modal-close-btn')) {
    document.getElementById('authModal').classList.remove('active');
  }
}

function switchAuthTab(tab) {
  const loginBtn = document.getElementById('tabLoginBtn');
  const regBtn = document.getElementById('tabRegisterBtn');
  const loginForm = document.getElementById('loginForm');
  const regForm = document.getElementById('registerForm');
  document.getElementById('authErrorMsg').style.display = 'none';

  if (tab === 'login') {
    loginBtn.classList.add('active');
    regBtn.classList.remove('active');
    loginForm.style.display = 'block';
    regForm.style.display = 'none';
  } else {
    regBtn.classList.add('active');
    loginBtn.classList.remove('active');
    loginForm.style.display = 'none';
    regForm.style.display = 'block';
  }
}

function showAuthError(msg) {
  const el = document.getElementById('authErrorMsg');
  el.textContent = msg;
  el.style.display = 'block';
}

async function handleEmailLogin(e) {
  e.preventDefault();
  const email = document.getElementById('loginEmail').value.trim();
  const password = document.getElementById('loginPassword').value.trim();
  const btn = document.getElementById('btnLoginSubmit');
  btn.textContent = 'লগইন হচ্ছে...';
  btn.disabled = true;

  try {
    const res = await fetch('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password, guest_sessions: guestSessionList })
    });
    const data = await res.json();
    if (data.success && data.user) {
      currentUser = data.user;
      renderUserAuth();
      closeAuthModal();
      await loadSessionList();
    } else {
      showAuthError(data.error || 'লগইন ব্যর্থ হয়েছে।');
    }
  } catch (err) {
    showAuthError('সার্ভার এরর, পুনরায় চেষ্টা করুন।');
  } finally {
    btn.textContent = 'লগইন করুন';
    btn.disabled = false;
  }
}

async function handleEmailRegister(e) {
  e.preventDefault();
  const name = document.getElementById('regName').value.trim();
  const email = document.getElementById('regEmail').value.trim();
  const password = document.getElementById('regPassword').value.trim();
  const btn = document.getElementById('btnRegSubmit');
  btn.textContent = 'অ্যাকাউন্ট তৈরি হচ্ছে...';
  btn.disabled = true;

  try {
    const res = await fetch('/api/auth/register', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, email, password, guest_sessions: guestSessionList })
    });
    const data = await res.json();
    if (data.success && data.user) {
      currentUser = data.user;
      renderUserAuth();
      closeAuthModal();
      await loadSessionList();
    } else {
      showAuthError(data.error || 'রেজিস্ট্রেশন ব্যর্থ হয়েছে।');
    }
  } catch (err) {
    showAuthError('সার্ভার এরর, পুনরায় চেষ্টা করুন।');
  } finally {
    btn.textContent = 'অ্যাকাউন্ট তৈরি করুন';
    btn.disabled = false;
  }
}

// Google Sign-In Trigger
async function triggerGoogleSignIn() {
  window.location.href = '/api/auth/google/start';
  return;

  try {
    const res = await fetch('/api/auth/google', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        email: promptEmail,
        name: promptEmail.split('@')[0],
        google_id: 'gid_' + Math.random().toString(36).substring(2, 10),
        avatar_url: `https://api.dicebear.com/7.x/initials/svg?seed=${promptEmail}&backgroundColor=1e3a8a`,
        guest_sessions: guestSessionList
      })
    });
    const data = await res.json();
    if (data.success && data.user) {
      currentUser = data.user;
      renderUserAuth();
      closeAuthModal();
      await loadSessionList();
    } else {
      showAuthError(data.error || 'Google সাইন ইন ব্যর্থ হয়েছে।');
    }
  } catch (err) {
    showAuthError('Google সার্ভার সংযোগে সমস্যা হয়েছে।');
  }
}

async function handleLogout() {
  if (!confirm('আপনি কি নিশ্চিত যে লগআউট করতে চান?')) return;
  try {
    await fetch('/api/auth/logout', { method: 'POST' });
    currentUser = null;
    renderUserAuth();
    await loadSessionList();
  } catch (err) {
    console.error('Logout error:', err);
  }
}

// ==============================================================================
// CHAT SESSION & HISTORY MANAGEMENT
// ==============================================================================
async function loadSessionList() {
  const container = document.getElementById('historyList');
  try {
    const res = await fetch('/api/salesman/sessions?guest=' + encodeURIComponent(guestSessionList.join(',')));
    const data = await res.json();
    const sessions = data.sessions || [];

    if (sessions.length === 0) {
      container.innerHTML = '<div style="padding:14px 8px; font-size:12px; color:var(--text-light); text-align:center;">কোনো পূর্ববর্তী চ্যাট নেই।</div>';
      return;
    }

    container.innerHTML = sessions.map(s => `
      <div class="history-item ${s.session_id === currentSessionId ? 'active' : ''}" onclick="selectSession('${s.session_id}', '${escapeQuotes(s.title)}')">
        <div class="history-item-content">
          <span class="history-item-icon">💬</span>
          <span title="${s.title}">${s.title}</span>
        </div>
        <button class="btn-del-history" title="চ্যাট মুছুন" onclick="event.stopPropagation(); handleDeleteSession('${s.session_id}');">
          ✕
        </button>
      </div>
    `).join('');
  } catch (err) {
    container.innerHTML = '<div style="padding:14px 8px; font-size:12px; color:#f87171; text-align:center;">হিস্ট্রি লোড করা সম্ভব হয়নি।</div>';
  }
}

function startNewChat() {
  currentSessionId = 'sess_' + Date.now() + '_' + Math.random().toString(36).substring(2, 7);
  localStorage.setItem('boipoka_current_session', currentSessionId);
  
  if (!guestSessionList.includes(currentSessionId)) {
    guestSessionList.unshift(currentSessionId);
    localStorage.setItem('boipoka_guest_sessions', JSON.stringify(guestSessionList.slice(0, 30)));
  }

  document.getElementById('activeChatHeaderTitle').textContent = 'নতুন চ্যাট';
  const chatContent = document.getElementById('chatContent');
  chatContent.innerHTML = `
    <div class="welcome-hero" id="welcomeHero">
      <div class="welcome-hero-icon">🤖</div>
      <h2>বইপোকা AI তে স্বাগতম!</h2>
      <p>আমি আপনার সার্বক্ষণিক পার্সোনাল বই সেলসম্যান। আপনার অনুভূতি, বাজেট বা প্রয়োজন অনুযায়ী বাংলাদেশের <strong>২১টি বুকশপ</strong> থেকে সেরা দামে বই খুঁজে দিতে পারি।</p>
      <div class="prompt-chips-grid">
        <button class="prompt-chip-btn" onclick="sendQuickPrompt('হতাশা ও দুশ্চিন্তা কাটানোর ভালো বই')">🌱 হতাশা ও আত্ম-উন্নয়ন</button>
        <button class="prompt-chip-btn" onclick="sendQuickPrompt('৫০০ টাকার মধ্যে সেরা ইসলামিক বই')">📖 ৫০০ টাকার মধ্যে ইসলামিক বই</button>
        <button class="prompt-chip-btn" onclick="sendQuickPrompt('রহস্য রোমাঞ্চ ও থ্রিলার বই')">🕵️‍♂️ থ্রিলার ও গোয়েন্দা বই</button>
        <button class="prompt-chip-btn" onclick="sendQuickPrompt('হুমায়ূন আহমেদের সেরা উপন্যাস')">✨ হুমায়ূন আহমেদের উপন্যাস</button>
        <button class="prompt-chip-btn" onclick="sendQuickPrompt('ক্যারিয়ার গড়ার সেরা বই')">🎯 ক্যারিয়ার ও স্কিল</button>
        <button class="prompt-chip-btn" onclick="sendQuickPrompt('প্রোগ্রামিং ও পাইথন শেখার বই')">💻 প্রোগ্রামিং বই</button>
      </div>
    </div>
  `;
  loadSessionList();
  if (window.innerWidth <= 768) {
    document.getElementById('appSidebar').classList.remove('open');
  }
  document.getElementById('chatInputField').focus();
}

async function selectSession(sessionId, title) {
  currentSessionId = sessionId;
  localStorage.setItem('boipoka_current_session', currentSessionId);
  document.getElementById('activeChatHeaderTitle').textContent = title || 'বইপোকা AI এর সাথে চ্যাট';
  await loadSessionChat(sessionId);
  await loadSessionList();
  if (window.innerWidth <= 768) {
    document.getElementById('appSidebar').classList.remove('open');
  }
}

async function loadSessionChat(sessionId) {
  const chatContent = document.getElementById('chatContent');
  chatContent.innerHTML = '<div style="text-align:center; padding:40px; color:var(--text-muted);">মেসেজগুলো লোড হচ্ছে...</div>';

  try {
    const res = await fetch('/api/salesman/session/' + encodeURIComponent(sessionId));
    const data = await res.json();
    const messages = data.messages || [];

    if (messages.length === 0) {
      startNewChat();
      return;
    }

    chatContent.innerHTML = '';
    messages.forEach(msg => {
      if (msg.role === 'user') {
        appendUserMessage(msg.content, false);
      } else {
        appendAssistantMessage(msg.content, msg.books || [], msg.related_books || [], false);
      }
    });
    scrollToBottom();
  } catch (err) {
    chatContent.innerHTML = '<div style="text-align:center; padding:40px; color:#ef4444;">কথোপকথন লোড করতে সমস্যা হয়েছে।</div>';
  }
}

async function handleDeleteSession(sessionId) {
  if (!confirm('আপনি কি এই চ্যাটটি মুছে ফেলতে চান?')) return;
  try {
    await fetch('/api/salesman/session/' + encodeURIComponent(sessionId), { method: 'DELETE' });
    guestSessionList = guestSessionList.filter(s => s !== sessionId);
    localStorage.setItem('boipoka_guest_sessions', JSON.stringify(guestSessionList));

    if (currentSessionId === sessionId) {
      startNewChat();
    } else {
      await loadSessionList();
    }
  } catch (err) {
    alert('চ্যাট মুছতে ব্যর্থ হয়েছে।');
  }
}

// ==============================================================================
// CHAT MESSAGE RENDERING & SUBMISSION
// ==============================================================================
function scrollToBottom() {
  const scrollEl = document.getElementById('chatScroll');
  scrollEl.scrollTop = scrollEl.scrollHeight;
}

function sendQuickPrompt(text) {
  document.getElementById('chatInputField').value = text;
  handleChatSubmit();
}

async function handleChatSubmit(e) {
  if (e) e.preventDefault();
  const inputEl = document.getElementById('chatInputField');
  const message = inputEl.value.trim();
  if (!message) return;

  // Remove welcome hero if present
  const hero = document.getElementById('welcomeHero');
  if (hero) hero.remove();

  inputEl.value = '';
  appendUserMessage(message, true);
  scrollToBottom();

  const typingId = showTypingIndicator();
  scrollToBottom();

  try {
    const payload = {
      message: message,
      session_id: currentSessionId,
      merchant_id: 'neutral',
      user_id: currentUser ? currentUser.id : null
    };

    const res = await fetch('/api/salesman/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    removeTypingIndicator(typingId);

    if (data.reply) {
      appendAssistantMessage(data.reply, data.books || data.recommended_books || [], data.related_books || [], true);
      // Refresh session title in sidebar
      await loadSessionList();
    } else {
      appendAssistantMessage('দুঃখিত, বর্তমানে তথ্য আনতে সাময়িক সমস্যা হয়েছে। দয়া করে আবার চেষ্টা করুন।', [], [], true);
    }
  } catch (err) {
    removeTypingIndicator(typingId);
    appendAssistantMessage('সার্ভারে সংযোগ পেতে সমস্যা হয়েছে। অনুগ্রহ করে ইন্টারনেট সংযোগ চেক করে আবার চেষ্টা করুন।', [], [], true);
  } finally {
    scrollToBottom();
  }
}

function appendUserMessage(text, autoScroll = true) {
  const chatContent = document.getElementById('chatContent');
  const row = document.createElement('div');
  row.className = 'message-row user';
  row.innerHTML = `<div class="msg-bubble">${escapeHtml(text).replace(/\\n/g, '<br>')}</div>`;
  chatContent.appendChild(row);
  if (autoScroll) scrollToBottom();
}

function appendAssistantMessage(text, books = [], relatedBooks = [], autoScroll = true) {
  const chatContent = document.getElementById('chatContent');
  const row = document.createElement('div');
  row.className = 'message-row ai';

  let booksHtml = '';
  if (books && books.length > 0) {
    booksHtml = '<div class="chat-books-grid">' + books.map(b => `
      <div class="chat-book-card">
        <div class="chat-book-meta">
          <img src="${b.image || ''}" class="chat-book-img" alt="${escapeHtml(b.title)}" onerror="this.src='data:image/svg+xml;utf8,<svg xmlns=\\'http://www.w3.org/2000/svg\\' width=\\'52\\' height=\\'72\\' viewBox=\\'0 0 52 72\\'><rect width=\\'52\\' height=\\'72\\' fill=\\'%23e2e8f0\\'/><text x=\\'26\\' y=\\'40\\' font-size=\\'20\\' text-anchor=\\'middle\\'>📖</text></svg>'">
          <div class="chat-book-info">
            <div class="chat-book-title" title="${escapeHtml(b.title)}">${escapeHtml(b.title)}</div>
            <div class="chat-book-author">👤 ${escapeHtml(b.author || 'জনপ্রিয় লেখক')}</div>
            <div class="chat-book-pricing">৳${b.price || b.min_price || '১২০'}</div>
            <div class="chat-book-store">🏪 ${escapeHtml(b.store || 'শীর্ষ বুকশপ')}</div>
          </div>
        </div>
        <div class="chat-book-actions">
          <button class="btn-chat-compare" onclick="window.open('/?q=' + encodeURIComponent('${escapeQuotes(b.title)}') + '&compare=1', '_blank');">
            ⚡ দাম তুলনা
          </button>
          <button class="btn-chat-order" onclick="openDirectOrderModal('${escapeQuotes(b.title)}', '${b.price || 150}', '${escapeQuotes(b.store || 'সেরা বুকশপ')}');">
            🛒 অর্ডার (COD)
          </button>
        </div>
      </div>
    `).join('') + '</div>';
  }

  let relatedHtml = '';
  if (relatedBooks && relatedBooks.length > 0) {
    relatedHtml = `
      <div class="chat-related-section">
        <div class="chat-related-header">
          <span class="chat-related-badge">📚 পাঠকরা এই বইটির সাথে আরও পড়েছেন</span>
          <span class="chat-related-sub">বইপোকা বুক-গ্রাফ ও ক্যাটালগ রিকমেন্ডেশন</span>
        </div>
        <div class="chat-related-grid">
          ${relatedBooks.map(rb => `
            <div class="chat-related-card">
              <div class="chat-related-top">
                <img src="${rb.image || ''}" class="chat-related-img" alt="${escapeHtml(rb.title)}" onerror="this.src='data:image/svg+xml;utf8,<svg xmlns=\\'http://www.w3.org/2000/svg\\' width=\\'44\\' height=\\'60\\' viewBox=\\'0 0 44 60\\'><rect width=\\'44\\' height=\\'60\\' fill=\\'%23e2e8f0\\'/><text x=\\'22\\' y=\\'35\\' font-size=\\'18\\' text-anchor=\\'middle\\'>📖</text></svg>'">
                <div class="chat-related-details">
                  <div class="chat-related-title" title="${escapeHtml(rb.title)}">${escapeHtml(rb.title)}</div>
                  <div class="chat-related-author">👤 ${escapeHtml(rb.author || 'জনপ্রিয় লেখক')}</div>
                  <div class="chat-related-price">
                    <span class="chat-related-price-val">৳${rb.price || 150}</span>
                    <span class="chat-related-store">🏪 ${escapeHtml(rb.store || 'সেরা বুকশপ')}</span>
                  </div>
                </div>
              </div>
              ${rb.reason ? `<div class="chat-related-reason">💡 <em>${escapeHtml(rb.reason)}</em></div>` : ''}
              <div class="chat-related-actions">
                <button class="btn-related-chat" onclick="sendQuickPrompt('${escapeQuotes(rb.title)} বইটির বিস্তারিত বলো')">
                  💬 বিস্তারিত জানুন
                </button>
                <button class="btn-related-compare" onclick="window.open('/?q=' + encodeURIComponent('${escapeQuotes(rb.title)}') + '&compare=1', '_blank');">
                  ⚡ দাম তুলনা
                </button>
              </div>
            </div>
          `).join('')}
        </div>
      </div>
    `;
  }

  const formattedText = formatMarkdown(text);
  row.innerHTML = `
    <div class="msg-avatar ai">🤖</div>
    <div class="msg-bubble">
      ${formattedText}
      ${booksHtml}
      ${relatedHtml}
    </div>
  `;
  chatContent.appendChild(row);
  if (autoScroll) scrollToBottom();
}

function showTypingIndicator() {
  const chatContent = document.getElementById('chatContent');
  const id = 'typing_' + Date.now();
  const row = document.createElement('div');
  row.className = 'message-row ai';
  row.id = id;
  row.innerHTML = `
    <div class="msg-avatar ai">🤖</div>
    <div class="typing-indicator">
      <span class="dot"></span>
      <span class="dot"></span>
      <span class="dot"></span>
    </div>
  `;
  chatContent.appendChild(row);
  return id;
}

function removeTypingIndicator(id) {
  const el = document.getElementById(id);
  if (el) el.remove();
}

// Markdown formatting helper
function formatMarkdown(text) {
  if (!text) return '';
  let safe = text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  safe = safe.replace(/\\*\\*(.*?)\\*\\*/g, '<strong>$1</strong>');
  safe = safe.replace(/\\*(.*?)\\*/g, '<em>$1</em>');
  safe = safe.replace(/\\[([^\\]]+)\\]\\(([^)]+)\\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1 ↗</a>');
  safe = safe.replace(/^[•\\-\\*]\\s+(.*)$/gm, '<li style="margin-left:18px;">$1</li>');
  safe = safe.replace(/\\n\\n+/g, '</p><p style="margin-top:8px;">');
  safe = safe.replace(/\\n/g, '<br>');
  return '<p>' + safe + '</p>';
}

function escapeHtml(str) {
  if (!str) return '';
  return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function escapeQuotes(str) {
  if (!str) return '';
  return str.replace(/'/g, "\\'").replace(/"/g, '&quot;');
}

function openDirectOrderModal(title, price, store) {
  const name = prompt('ক্যাশ অন ডেলিভারিতে অর্ডার করতে আপনার নাম লিখুন:');
  if (!name) return;
  const phone = prompt('আপনার ১১ ডিজিটের মোবাইল নম্বর লিখুন (যেমন: 01711000000):');
  if (!phone) return;
  const address = prompt('ডেলিভারি ঠিকানা ও জেলা লিখুন:');
  if (!address) return;

  fetch('/api/salesman/order', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      customer_name: name,
      customer_phone: phone,
      delivery_address: address,
      customer_district: 'ঢাকা',
      book_title: title,
      price: parseInt(price) || 0,
      store: store,
      merchant_id: 'neutral'
    })
  }).then(r => r.json()).then(data => {
    if (data.status === 'ok') {
      alert('✅ ধন্যবাদ! আপনার অর্ডারটি নিশ্চিত হয়েছে (অর্ডার আইডি: #' + data.order_id + ')। ২-৩ দিনের মধ্যে ডেলিভারি পাবেন।');
    } else {
      alert('অর্ডার করতে সমস্যা হয়েছে: ' + (data.message || 'আবার চেষ্টা করুন'));
    }
  }).catch(err => {
    alert('সার্ভার এরর, পুনরায় চেষ্টা করুন।');
  });
}
</script>
</body>
</html>
"""
