from datetime import datetime
from urllib.parse import parse_qs, urlparse
import re

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from bs4 import BeautifulSoup
import requests

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}


def clean_title(text):
    """제목 안의 줄바꿈·NBSP·연속 공백을 한 칸으로 정리한다."""
    return re.sub(r'\s+', ' ', (text or '').replace('\xa0', ' ')).strip()


def is_truncated(title):
    """목록 표시용으로 말줄임된 제목(예: '...', '…')인지 확인한다."""
    return title.endswith(('...', '…', '..'))


def get_article_id(link, param):
    """기사 링크의 고유 번호(idxno, aid)를 꺼낸다. 중복 제거의 기준이 된다."""
    try:
        values = parse_qs(urlparse(link).query).get(param)
    except ValueError:
        return None
    return values[0] if values else None


def fetch_jeju(today_date):
    """제주일보(jejunews.com) 메인에서 기사 목록을 뽑는다."""
    url = "https://www.jejunews.com/"
    res = requests.get(url, headers=HEADERS, timeout=10)
    res.encoding = 'utf-8'
    soup = BeautifulSoup(res.text, 'html.parser')

    articles = []
    for a in soup.find_all('a', href=True):
        link = a['href']
        if 'articleView.html' not in link:
            continue
        idxno = get_article_id(link, 'idxno')
        if not idxno:
            continue
        # 같은 기사의 본문 요약문 링크(auto-fontB, 말줄임)는 제목이 아니므로 건너뛴다
        if 'auto-fontB' in (a.get('class') or []):
            continue
        title = clean_title(a.get_text(' ', strip=True))
        if len(title) <= 8 or is_truncated(title):
            continue
        # 사진 캡션('... 기자')은 기사 제목이 아니므로 건너뛴다
        if title.endswith('기자'):
            continue
        canonical = f"https://www.jejunews.com/news/articleView.html?idxno={idxno}"
        articles.append({"title": title, "time": today_date, "link": canonical, "key": idxno})
    return articles


def fetch_halla(today_date):
    """한라일보 모바일(m.ihalla.com) 메인에서 기사 목록을 뽑는다."""
    url = "https://m.ihalla.com/"
    res = requests.get(url, headers=HEADERS, timeout=10)
    res.encoding = 'utf-8'
    soup = BeautifulSoup(res.text, 'html.parser')

    articles = []
    for a in soup.find_all('a', href=True):
        link = a['href']
        if 'article.php' not in link:
            continue
        aid = get_article_id(link, 'aid')
        if not aid:
            continue
        # 목록에 따라 <dt>제목</dt><dd>요약</dd> 구조 → 제목(<dt>)만 사용한다
        title_el = a.find('dt')
        if title_el is None:
            title_el = a.find(class_='pimg')
        if title_el is not None:
            title = clean_title(title_el.get_text(' ', strip=True))
        else:
            # 실시간뉴스 목록의 순위 표시(<em>1</em>)를 빼고 제목만 사용한다
            for em in a.find_all('em'):
                em.decompose()
            title = clean_title(a.get_text(' ', strip=True))
        if len(title) <= 10 or is_truncated(title):
            continue
        canonical = f"https://m.ihalla.com/article.php?aid={aid}"
        articles.append({"title": title, "time": today_date, "link": canonical, "key": aid})
    return articles


def fetch_jemin(today_date):
    """제민일보(jemin.com) 메인에서 기사 목록을 뽑는다."""
    url = "https://www.jemin.com/"
    res = requests.get(url, headers=HEADERS, timeout=10)
    res.encoding = 'utf-8'
    soup = BeautifulSoup(res.text, 'html.parser')

    articles = []
    for a in soup.find_all('a', href=True):
        link = a['href']
        if 'articleView.html' not in link:
            continue
        idxno = get_article_id(link, 'idxno')
        if not idxno:
            continue
        # 숨김(롤링) 목록 안의 기사는 제외한다
        if a.find_parent(class_='dis-none') is not None:
            continue
        title_el = a.find(class_='auto-titles')
        if title_el is not None:
            title = clean_title(title_el.get_text(' ', strip=True))
        else:
            title = clean_title(a.get_text(' ', strip=True))
        if len(title) <= 10 or is_truncated(title):
            continue
        canonical = f"https://www.jemin.com/news/articleView.html?idxno={idxno}"
        articles.append({"title": title, "time": today_date, "link": canonical, "key": idxno})
    return articles


def dedupe_articles(articles, limit=10):
    """같은 기사(링크의 idxno/aid)와 같은 제목을 한 번씩만 남기고 상위 limit개를 돌려준다."""
    unique_articles = []
    seen_keys = set()
    seen_titles = set()
    for art in articles:
        key = art.get("key") or art.get("link")
        if key in seen_keys or art["title"] in seen_titles:
            continue
        seen_keys.add(key)
        seen_titles.add(art["title"])
        unique_articles.append({"title": art["title"], "time": art["time"], "link": art["link"]})
        if len(unique_articles) >= limit:
            break
    return unique_articles


@app.get("/api/news/{company}")
def get_news(company: str):
    fetchers = {
        "jeju": fetch_jeju,
        "halla": fetch_halla,
        "jemin": fetch_jemin,
    }
    today_date = datetime.now().strftime("%Y.%m.%d")

    articles = []
    fetcher = fetchers.get(company)
    if fetcher is not None:
        try:
            articles = fetcher(today_date)
        except Exception as e:
            print(f"크롤링 에러: {e}")

    unique_articles = dedupe_articles(articles, limit=10)

    if not unique_articles:
        unique_articles = [
            {"title": f"[{company.upper()}] 실시간 기사를 불러오는 중입니다.", "time": today_date, "link": "#"}
        ]

    return {"articles": unique_articles}
