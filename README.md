<p align="center">
  <h1 align="center">📰 News Digest Emailer</h1>
  <p align="center">
    <em>A personalized, AI-powered daily news digest delivered straight to your inbox.</em>
  </p>
  <p align="center">
    <img src="https://img.shields.io/badge/Python-3.10+-blue?logo=python&logoColor=white" alt="Python 3.10+">
    <img src="https://img.shields.io/badge/Flask-3.1-black?logo=flask&logoColor=white" alt="Flask">
    <img src="https://img.shields.io/badge/Celery-5.5-green?logo=celery&logoColor=white" alt="Celery">
    <img src="https://img.shields.io/badge/Redis-7.x-red?logo=redis&logoColor=white" alt="Redis">
    <img src="https://img.shields.io/badge/Gemini%20AI-3.1%20Flash%20Lite-orange?logo=google&logoColor=white" alt="Gemini AI">
  </p>
</p>

---

## Overview

**News Digest Emailer** is a full-stack Python web application that aggregates news articles from Google News RSS feeds, summarizes them using **Google Gemini AI**, and delivers formatted, personalized email digests to subscribers on a scheduled basis. It also includes a newspaper-style web dashboard for browsing live news with real-time weather integration.

![Dashboard Screenshot](docs/images/dashboard_screenshot.png)
*The dashboard with a dark-themed, newspaper-style layout showing categorized news, weather widget, and subscription form.*

---

## Key Features

| Feature | Description |
|---|---|
| **Live News Dashboard** | Newspaper-style, multi-column layout with category filtering (Technology, Politics, Science, Business, Sports, World News, Health, Entertainment) |
| **AI-Powered Summaries** | Google Gemini 3.1 Flash Lite generates categorized, bulleted summaries and motivational quotes for email digests |
| **Automated Email Digests** | Celery Beat schedules periodic digest generation and delivery via SMTP (Gmail) |
| **Weather Integration** | OpenWeatherMap API provides real-time weather data with weather-based suggestions (umbrella reminders, sunscreen tips, etc.) |
| **Dark/Light Theme** | Theme toggle with weather-adaptive header gradients and persistent preference via `localStorage` |
| **Subscription Management** | Subscribe/unsubscribe with category preferences from the web UI or via email unsubscribe links |
| **Deduplication Engine** | SHA-256 URL hashing prevents sending duplicate articles across digests |
| **Deep Scraping** | Optional deep-scrape mode visits individual article pages to extract richer titles, images, and snippets via BeautifulSoup |

---

## Architecture

The system follows a **multi-process architecture** with three main components communicating through a Redis message broker:

![System Architecture](docs/images/architecture_diagram.png)
*C4 Container-level architecture showing the Flask web app, Celery workers, and external service integrations.*

### Component Breakdown

| Component | Technology | Role |
|---|---|---|
| **Web Application** | Flask | Serves the dashboard UI, REST API endpoints, and handles user subscriptions |
| **Task Scheduler** | Celery Beat | Triggers periodic digest generation tasks (configurable via crontab) |
| **Background Worker** | Celery Worker | Executes news fetching, AI summarization, and email delivery asynchronously |
| **Message Broker** | Redis | Facilitates task queuing and result storage between Flask and Celery |
| **Database** | SQLite (dev) / PostgreSQL (prod) | Stores user data, preferences, and sent article history |
| **AI Engine** | Google Gemini 3.1 Flash Lite | Generates categorized news summaries and motivational quotes |
| **Weather API** | OpenWeatherMap | Provides real-time weather data for dashboard and email digests |
| **Email Service** | SMTP (Gmail) | Delivers formatted HTML email digests to subscribers |

---

## Application Flow

![Application Flow](docs/images/flow_diagram.png)
*Left: The automated Celery Beat digest pipeline. Right: User interaction flows for subscribing, browsing, and unsubscribing.*

### Automated Digest Flow
1. **Celery Beat** triggers the `send_all_subscribed_digests_task` on schedule
2. The worker **fetches news** from Google News for each subscriber's preferred categories
3. Articles are **deduplicated** against previously sent articles (via SHA-256 hashing)
4. **Google Gemini AI** generates a categorized summary and a motivational quote
5. A formatted **HTML email** is rendered (with weather, quote, summary, and article links)
6. The email is **delivered via SMTP** and sent article records are persisted

### User Interaction Flow
1. User visits the **homepage** → sees live weather + news dashboard
2. User can **filter news** by category tags (All, Technology, Politics, etc.)
3. User **subscribes** by entering email and selecting category preferences
4. User can **unsubscribe** via the footer link or the direct unsubscribe link in emails

---

## Project Structure

```
news3/
├── app.py                  # Flask application – routes, Celery tasks, email logic
├── celery_app.py           # Celery configuration and beat schedule
├── config.py               # Centralized configuration (env vars, API keys, DB URI)
├── database.py             # SQLAlchemy models (User, Preference, SentArticle, SavedArticle)
├── news_fetcher.py         # Google News RSS fetcher with optional deep-scrape capability
├── summarizer.py           # Gemini AI integration for summaries and quotes
├── weather_fetcher.py      # OpenWeatherMap API client with weather suggestions
├── .env.example            # Template for required environment variables
├── requirements.txt        # Python dependencies
├── templates/
│   ├── index.html          # Main dashboard template (Tailwind CSS + vanilla JS)
│   └── email_digest.html   # HTML email template for digests
└── docs/
    └── images/             # Architecture diagrams and screenshots
```

---

## Getting Started

### Prerequisites

- **Python 3.10+**
- **Redis Server** (running on `localhost:6379`)
- **API Keys:**
  - [Google Gemini API Key](https://aistudio.google.com/apikey) (free tier available)
  - [OpenWeatherMap API Key](https://openweathermap.org/api) (free tier: 1,000 calls/day)
- **Gmail App Password** (for SMTP email delivery)

### 1. Clone the Repository

```bash
git clone https://github.com/Abhinav-Muralidhar/news-digest-emailer.git
cd news-digest-emailer
```

### 2. Create a Virtual Environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Copy `.env.example` to `.env` in the project root and fill in your credentials:

```bash
cp .env.example .env
```

Required and optional environment variables:

```env
# Flask
SECRET_KEY=your-secret-key-here

# Email (Gmail SMTP - use an App Password)
MAIL_USERNAME=your-email@gmail.com
MAIL_PASSWORD=your-gmail-app-password
ADMIN_EMAIL=your-admin-email@gmail.com

# APIs
GEMINI_API_KEY=your-gemini-api-key
OPENWEATHERMAP_API_KEY=your-openweathermap-api-key

# Redis (Celery)
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0

# Database (optional — defaults to SQLite)
DATABASE_URL=sqlite:///site.db

# Server
SERVER_NAME=localhost:5000
PREFERRED_URL_SCHEME=http
```

### 5. Start Redis

```bash
# Windows (via WSL or Redis for Windows)
redis-server

# macOS (via Homebrew)
brew services start redis

# Linux
sudo systemctl start redis
```

### 6. Run the Application

Open **three terminal windows**:

**Terminal 1 — Flask Web Server:**
```bash
python app.py
```

**Terminal 2 — Celery Worker:**
```bash
celery -A celery_app.celery_app worker --loglevel=info --pool=solo
```

**Terminal 3 — Celery Beat (Task Scheduler):**
```bash
celery -A celery_app.celery_app beat --loglevel=info
```

### 7. Open the Dashboard

Navigate to **[http://localhost:5000](http://localhost:5000)** in your browser.

---

## Email Digest Preview

Each subscriber receives a formatted HTML email containing:

- **Motivational Quote** — AI-generated daily inspiration
- **Weather Report** — Current conditions with weather-based suggestions
- **Categorized News Summary** — Bulleted, AI-summarized key developments
- **Article Links** — Direct links to full articles for further reading
- **Unsubscribe Link** — One-click unsubscription

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Serves the main dashboard with weather and news |
| `GET` | `/api/news?category=<cat>` | Returns JSON array of news articles (filterable by category) |
| `POST` | `/subscribe` | Subscribe or update preferences (`{ email, categories[] }`) |
| `GET` | `/unsubscribe/<email>` | Unsubscribe a user via direct link (used in emails) |

---

## Configuration Reference

| Variable | Default | Description |
|---|---|---|
| `SECRET_KEY` | `dev-secret-key-change-in-production` | Flask session secret key |
| `MAIL_SERVER` | `smtp.gmail.com` | SMTP server hostname (set in `config.py`) |
| `MAIL_PORT` | `587` | SMTP server port (TLS, set in `config.py`) |
| `MAIL_USERNAME` | — (required) | Sender email address |
| `MAIL_PASSWORD` | — (required) | Gmail app-specific password |
| `ADMIN_EMAIL` | `""` | Optional admin email address |
| `GEMINI_API_KEY` | — (required) | Google Gemini API key |
| `OPENWEATHERMAP_API_KEY` | — (required) | OpenWeatherMap API key |
| `CELERY_BROKER_URL` | `redis://localhost:6379/0` | Redis broker URL |
| `CELERY_RESULT_BACKEND` | `redis://localhost:6379/0` | Redis result backend URL |
| `DATABASE_URL` | `sqlite:///site.db` | SQLAlchemy database URI |
| `SERVER_NAME` | `localhost:5000` | Flask server name (for URL generation) |
| `PREFERRED_URL_SCHEME` | `http` | URL scheme used for external links |

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Backend** | Python 3.10+, Flask 3.1, SQLAlchemy 2.0 |
| **Task Queue** | Celery 5.5, Redis |
| **AI / NLP** | Google Gemini 3.1 Flash Lite (`google-generativeai`) |
| **Web Scraping** | BeautifulSoup4, Requests |
| **Frontend** | Tailwind CSS (CDN), Vanilla JavaScript, Jinja2 Templates |
| **Email** | Flask-Mail, SMTP (Gmail) |
| **Weather** | OpenWeatherMap API |
| **Database** | SQLite (dev), PostgreSQL-ready (prod) |
