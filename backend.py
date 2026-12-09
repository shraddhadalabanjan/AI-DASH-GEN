from flask import Flask, request, jsonify
from flask_cors import CORS
from datetime import datetime
import sqlite3
import requests
import xml.etree.ElementTree as ET
import threading
import time
import re

app = Flask(__name__)
CORS(app)

DB_NAME = 'aidashgen.db'

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS user_stats
                 (email TEXT PRIMARY KEY, views INTEGER, likes INTEGER, comments INTEGER, published INTEGER)''')
    c.execute('''CREATE TABLE IF NOT EXISTS articles
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  owner_email TEXT,
                  author TEXT,
                  title TEXT UNIQUE,
                  summary TEXT,
                  source_url TEXT,
                  source_platform TEXT,
                  views INTEGER DEFAULT 0,
                  comments INTEGER DEFAULT 0,
                  status TEXT DEFAULT 'Published',
                  created_at TEXT)''')
    conn.commit()
    conn.close()

def clean_html(raw_html):
    return re.sub(r'<.*?>', '', raw_html or '').strip()

def generate_ai_summary(title, raw_text):
    clean = clean_html(raw_text)
    if len(clean) > 140:
        return f"🤖 AI Summary: {clean[:137]}..."
    return f"🤖 AI Insight: Key takeaways and practical implementation guide on '{title}'."

def ingest_from_web(owner_email='ai-bot@aidashgen.com', topic='ai', rss_url=''):
    imported = 0
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        if rss_url:
            resp = requests.get(rss_url, timeout=8)
            root = ET.fromstring(resp.content)
            for item in root.findall('.//item')[:5]:
                title = (item.findtext('title') or 'Untitled Article').strip()
                link = item.findtext('link') or ''
                author = (item.findtext('{http://purl.org/dc/elements/1.1/}creator')
                          or item.findtext('author')
                          or 'External Creator')
                desc = item.findtext('description') or ''
                summary = generate_ai_summary(title, desc)
                created_at = datetime.now().strftime("%b %d, %Y • %I:%M %p")

                c.execute('''INSERT OR IGNORE INTO articles
                             (owner_email, author, title, summary, source_url, source_platform, views, comments, status, created_at)
                             VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                          (owner_email, author, title, summary, link, 'External RSS', 120, 8, 'Auto-Published', created_at))
                if c.rowcount > 0:
                    imported += 1
        else:
            resp = requests.get(f"https://dev.to/api/articles?tag={topic}&per_page=5", timeout=8)
            if resp.status_code == 200:
                for art in resp.json():
                    title = art.get('title', '').strip()
                    author = art.get('user', {}).get('name') or art.get('user', {}).get('username') or 'Online Author'
                    desc = art.get('description', '')
                    link = art.get('url', '')
                    views = art.get('public_reactions_count', 10) * 15
                    comments = art.get('comments_count', 0)
                    summary = generate_ai_summary(title, desc)
                    created_at = datetime.now().strftime("%b %d, %Y • %I:%M %p")

                    c.execute('''INSERT OR IGNORE INTO articles
                                 (owner_email, author, title, summary, source_url, source_platform, views, comments, status, created_at)
                                 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                              (owner_email, author, title, summary, link, 'Live Web Auto-Sync', views, comments, 'Auto-Published', created_at))
                    if c.rowcount > 0:
                        imported += 1
        conn.commit()
    except Exception as e:
        print("Auto-sync warning:", e)
    finally:
        conn.close()
    return imported

def background_ai_worker():
    """Automatically scans online publications every 60 seconds and publishes new articles live."""
    while True:
        ingest_from_web(owner_email='ai-bot@aidashgen.com', topic='ai')
        time.sleep(60)

@app.route('/api/stats', methods=['GET'])
def handle_stats():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('SELECT COUNT(*), COALESCE(SUM(views), 0), COALESCE(SUM(comments), 0) FROM articles')
    art_count, art_views, art_comments = c.fetchone()
    conn.close()

    return jsonify({
        "views": art_views,
        "likes": art_count * 14,
        "comments": art_comments,
        "published": art_count
    })

@app.route('/api/articles', methods=['GET', 'POST', 'DELETE'])
def handle_articles():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    if request.method == 'POST':
        data = request.json
        owner_email = data.get('email', '').strip()
        title = data.get('title', '').strip()
        author = data.get('author') or (owner_email.split('@')[0].title() if owner_email else 'Creator')
        summary = data.get('summary') or generate_ai_summary(title, "")
        created_at = datetime.now().strftime("%b %d, %Y • %I:%M %p")

        c.execute('''INSERT OR IGNORE INTO articles
                     (owner_email, author, title, summary, source_url, source_platform, views, comments, status, created_at)
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                  (owner_email, author, title, summary, '', 'AIDashGen Direct', 1, 0, 'Published', created_at))
        conn.commit()
        conn.close()
        return jsonify({"message": "Article Published"}), 200

    elif request.method == 'DELETE':
        data = request.json
        article_id = data.get('id')
        email = data.get('email')

        c.execute('SELECT owner_email FROM articles WHERE id=?', (article_id,))
        row = c.fetchone()
        if not row:
            conn.close()
            return jsonify({"error": "Article not found"}), 404
        if row[0] != email:
            conn.close()
            return jsonify({"error": "Only the publisher of this article can delete it"}), 403

        c.execute('DELETE FROM articles WHERE id=?', (article_id,))
        conn.commit()
        conn.close()
        return jsonify({"message": "Article Deleted"}), 200

    else:
        c.execute('''SELECT id, owner_email, author, title, summary, source_url, source_platform, views, comments, status, created_at
                     FROM articles ORDER BY id DESC''')
        rows = c.fetchall()
        conn.close()
        return jsonify([{
            "id": r[0],
            "owner_email": r[1],
            "author": r[2],
            "title": r[3],
            "summary": r[4],
            "source_url": r[5],
            "source_platform": r[6],
            "views": r[7],
            "comments": r[8],
            "status": r[9],
            "created_at": r[10]
        } for r in rows])

@app.route('/api/ai-auto-ingest', methods=['POST'])
def ai_auto_ingest():
    data = request.json or {}
    owner_email = data.get('email', 'ai-bot@aidashgen.com')
    topic = data.get('topic', 'ai').strip().lower()
    rss_url = data.get('rss_url', '').strip()
    imported = ingest_from_web(owner_email=owner_email, topic=topic, rss_url=rss_url)
    return jsonify({"message": f"AI synced {imported} new articles automatically!", "imported": imported}), 200

if __name__ == '__main__':
    init_db()
    threading.Thread(target=background_ai_worker, daemon=True).start()
    app.run(host='0.0.0.0', port=5000, debug=False)
