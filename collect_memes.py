"""Собирает до 1000 русскоязычных котомемов из доступных сайтов и сохраняет memes.json.
Запуск: python collect_memes.py
"""
import json, re, html
from dataclasses import dataclass
from typing import List, Dict, Iterable
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

HEADERS = {"User-Agent": "Mozilla/5.0"}
LIMIT = 1000
TIMEOUT = 25

@dataclass
class Meme:
    id: str
    image: str
    source: str
    captions: List[str]


RUS_CAPTIONS = [
    "Если всё задолбало — вот кот.",
    "Экстренный кот прибыл по вызову.",
    "Немного кота для стабилизации обстановки.",
    "Официальный поставщик моральной поддержки.",
    "Уровень грусти снижен на одну кошачью единицу.",
    "Это не просто мем. Это кототерапия.",
    "Если день сложный — пусть хотя бы кот будет хороший.",
    "Пожалуйста, примите этого кота в лечебных целях.",
    "Кот смотрит на тебя с полным пониманием ситуации.",
    "Ничего не решилось, но кот уже здесь.",
]


def get(url: str) -> str:
    r = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    return r.text


def normalize_img(src: str, base: str) -> str:
    src = urljoin(base, src)
    if src.startswith("//"):
        src = "https:" + src
    return src


def clean_text(s: str) -> str:
    s = re.sub(r"\s+", " ", html.unescape(s or "")).strip(" -\n\t")
    return s


def uniq_key(url: str) -> str:
    return re.sub(r"[#?].*$", "", url)


def parse_memarium(max_pages=35) -> Iterable[Meme]:
    for page in range(1, max_pages + 1):
        url = "https://memarium.fun/memy-pro/kotikov/" if page == 1 else f"https://memarium.fun/memy-pro/kotikov/page/{page}/"
        try:
            soup = BeautifulSoup(get(url), "html.parser")
        except Exception:
            continue
        for art in soup.select("article, .post, .type-post"):
            img = art.find("img")
            if not img or not img.get("src"):
                continue
            src = normalize_img(img.get("src"), url)
            if not re.search(r"\.(jpg|jpeg|png|webp)", src, re.I):
                continue
            title = art.get_text(" ", strip=True)
            alt = img.get("alt") or ""
            caps = [clean_text(alt), clean_text(title)] + RUS_CAPTIONS[:2]
            yield Meme(id=uniq_key(src), image=src, source="Мемариум", captions=[c for c in caps if c])


def parse_memozg(max_pages=70) -> Iterable[Meme]:
    for page in range(1, max_pages + 1):
        url = f"https://memozg.ru/tag/%D0%BA%D0%BE%D1%82?page={page}"
        try:
            soup = BeautifulSoup(get(url), "html.parser")
        except Exception:
            continue
        for img in soup.select("img[src]"):
            src = normalize_img(img.get("src"), url)
            if not re.search(r"\.(jpg|jpeg|png|webp)", src, re.I):
                continue
            alt = clean_text(img.get("alt") or "")
            if any(bad in src for bad in ["avatar", "logo", "icon", "smile", "emoji"]):
                continue
            caps = [alt] + RUS_CAPTIONS[2:5]
            yield Meme(id=uniq_key(src), image=src, source="Мемозг", captions=[c for c in caps if c])


def parse_pikabu(max_pages=10) -> Iterable[Meme]:
    for page in range(1, max_pages + 1):
        url = f"https://pikabu.ru/community/cat_memes?page={page}"
        try:
            soup = BeautifulSoup(get(url), "html.parser")
        except Exception:
            continue
        for img in soup.select("img[src]"):
            src = normalize_img(img.get("src"), url)
            if not re.search(r"\.(jpg|jpeg|png|webp)", src, re.I):
                continue
            if any(bad in src for bad in ["avatar", "logo", "story", "icon"]):
                continue
            alt = clean_text(img.get("alt") or "")
            caps = [alt] + RUS_CAPTIONS[5:7]
            yield Meme(id=uniq_key(src), image=src, source="Пикабу", captions=[c for c in caps if c])


def parse_static_article(url: str, source_name: str) -> Iterable[Meme]:
    try:
        soup = BeautifulSoup(get(url), "html.parser")
    except Exception:
        return
    for img in soup.select("img[src]"):
        src = normalize_img(img.get("src"), url)
        if not re.search(r"\.(jpg|jpeg|png|webp)", src, re.I):
            continue
        if any(bad in src for bad in ["logo", "avatar", "icon", "sprite"]):
            continue
        alt = clean_text(img.get("alt") or "")
        caps = [alt] + RUS_CAPTIONS[7:]
        yield Meme(id=uniq_key(src), image=src, source=source_name, captions=[c for c in caps if c])


def build_dataset() -> List[Dict]:
    collectors = [
        parse_memarium(),
        parse_memozg(),
        parse_pikabu(),
        parse_static_article("https://hi-tech.mail.ru/review/119826-populyarnye-memy-s-kotami/", "Hi-Tech Mail"),
        parse_static_article("https://daily.afisha.ru/infoporn/29646-vy-prodoete-memov-samye-smeshnye-kartinki-s-kotami-ot-luchshih-do-samyh-luchshih/", "Афиша Daily"),
        parse_static_article("https://memebase.ru/collection/memy-s-kotami", "Memebase"),
        parse_static_article("https://www.liveinternet.ru/users/pirina10/rubric/2159906/", "LiveInternet"),
    ]
    seen = set()
    result = []
    for gen in collectors:
        for meme in gen:
            if meme.id in seen:
                continue
            seen.add(meme.id)
            if not meme.captions:
                meme.captions = RUS_CAPTIONS[:]
            result.append({
                "id": meme.id,
                "image": meme.image,
                "source": meme.source,
                "captions": meme.captions[:10],
            })
            if len(result) >= LIMIT:
                return result
    return result


def main():
    data = build_dataset()
    with open("memes.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"Saved {len(data)} memes to memes.json")

if __name__ == "__main__":
    main()
