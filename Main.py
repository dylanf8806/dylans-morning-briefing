import os
import json
import uuid
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import feedparser

SOURCES = {
    "Washington Post": "washingtonpost.com",
    "Wall Street Journal": "wsj.com",
    "New York Times": "nytimes.com",
    "Los Angeles Times": "latimes.com",
    "Pittsburgh Post-Gazette": "post-gazette.com",
    "CNN": "cnn.com",
    "Associated Press": "apnews.com",
    "Fox News": "foxnews.com",
    "Politico": "politico.com",
    "The Hill": "thehill.com",
    "New York Post": "nypost.com",
    "Times of London": "thetimes.com",
    "Telegraph": "telegraph.co.uk",
    "Guardian": "theguardian.com",
    "Evening Standard": "standard.co.uk",
    "BBC": "bbc.com",
    "Drop Site News": "dropsitenews.com",
    "Al Jazeera": "aljazeera.com",
    "Al-Monitor": "al-monitor.com",
    "Electronic Intifada": "electronicintifada.net",
    "Jerusalem Post": "jpost.com",
    "Consortium News": "consortiumnews.com",
    "Axios": "axios.com",
    "CovertAction Magazine": "covertactionmagazine.com"
}

def collect_news():
    articles = []

    for name, domain in SOURCES.items():
        topic = "sports" if name == "Pittsburgh Post-Gazette" else "politics"

        query = urllib.parse.quote(
            f"site:{domain} {topic} when:1d"
        )

        url = (
            "https://news.google.com/rss/search?q="
            + query
            + "&hl=en-US&gl=US&ceid=US:en"
        )

        try:
            feed = feedparser.parse(url)

            for entry in feed.entries[:3]:
                articles.append({
                    "source": name,
                    "title": entry.title,
                    "url": entry.link
                })

        except Exception as error:
            print(f"Could not retrieve {name}: {error}")

    return articles


def generate_briefing(articles):
    key = os.environ.get("GEMINI_API_KEY")

    if not key:
        raise RuntimeError("Missing GEMINI_API_KEY")

    if not articles:
        raise RuntimeError("No news articles found")

    model = os.environ.get(
        "GEMINI_MODEL", "gemini-3.8-flash"
    )

    today = datetime.now(
        ZoneInfo("America/Denver")
    ).strftime("%A, %B %d, %Y")

    prompt = f"""
    Write Dylan's morning political news briefing
    for {today}.

    Target approximately 10 minutes when spoken.

    Use ONLY the supplied headlines and source names.
    Do not invent facts, quotes, or article details.
    Clearly say when details cannot be verified.

    Cover:
    1. Major American political news
    2. Congress and government policy
    3. British and international politics
    4. Middle East developments
    5. Investigative reporting
    6. Pittsburgh sports, if available

    Group duplicate stories.
    Attribute claims to named publications.
    Distinguish reporting from opinion and allegations.
    Include competing perspectives when available.

    Use natural spoken English.
    Do not include markdown or bullet symbols.

    HEADLINES:
    {json.dumps(articles, ensure_ascii=False)}
    """

    endpoint = (
        "https://generativelanguage.googleapis.com/"
        f"v1beta/models/{model}:generateContent"
    )

    payload = {
        "contents": [{
            "parts": [{"text": prompt}]
        }],
        "generationConfig": {
            "maxOutputTokens": 3500,
            "temperature": 0.2
        }
    }

    request = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": key
        },
        method="POST"
    )

    with urllib.request.urlopen(
        request, timeout=120
    ) as response:
        result = json.load(response)

    text = "".join(
        part.get("text", "")
        for candidate in result.get("candidates", [])
        for part in candidate.get("content", {}).get("parts", [])
    )

    if not text.strip():
        raise RuntimeError("AI returned no briefing")

    return text.strip()


def create_alexa_feed(text):
    # Split into Alexa-compatible text items.
    chunks = []
    remaining = text

    while remaining and len(chunks) < 5:
        if len(remaining) <= 4200:
            chunks.append(remaining)
            break

        cut = remaining.rfind(". ", 0, 4200)

        if cut < 2000:
            cut = 4200
        else:
            cut += 1

        chunks.append(remaining[:cut].strip())
        remaining = remaining[cut:].strip()

    if remaining and len(chunks) == 5:
        print("Warning: briefing exceeded Alexa feed limits")

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y-%m-%dT%H:%M:%S.0Z")

    feed = []

    for number, chunk in enumerate(chunks, 1):
        feed.append({
            "uid": str(uuid.uuid4()),
            "updateDate": timestamp,
            "titleText": f"Dylan's Briefing Part {number}",
            "mainText": chunk,
            "redirectionUrl": None
        })

    os.makedirs("docs", exist_ok=True)

    with open("docs/briefing.json", "w") as file:
        json.dump(feed, file, indent=2)


if __name__ == "__main__":
    print("Collecting news...")
    news = collect_news()
    print(f"Collected {len(news)} headlines")

    print("Generating AI briefing...")
    briefing = generate_briefing(news)

    create_alexa_feed(briefing)
    print("Briefing created successfully!")
