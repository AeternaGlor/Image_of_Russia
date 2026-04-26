import requests
import os
import time
import pandas as pd
from datetime import datetime


BASE_URL = "https://api.nytimes.com/svc/search/v2/articlesearch.json"
API_KEY = "nsmPYA8z7akxRDqriv41KhIsumvLQGtDU3cLpzTu6eelMAi8"

OUTPUT_FILE = "nyt_russia_articles_2024_2025.csv"

QUERY = "Russia"

MAX_PAGES = 100  # NYT позволяет получить максимум 100 страниц (1000 результатов) за запрос
RESULTS_PER_PAGE = 10
TARGET_PER_CALL = MAX_PAGES *  RESULTS_PER_PAGE + 10 # + 10 статей на 100-й странице


def collect_nyt_chunk(begin_date, end_date, 
                      query = QUERY,
                      output_file = OUTPUT_FILE,
                      target_count = TARGET_PER_CALL,
                      api_key = API_KEY,
                      sort = "best",
                     ):
    """
    Собирает до target_count статей за интервал begin_date–end_date
    (YYYYMMDD) и дописывает их в CSV.
    """
    articles = []
    collected = 0
    requests_count = 0

    print(f"\n=== Сбор статей c {begin_date} по {end_date} ===")

    # for page in range(0, MAX_PAGES + 1):
    page = 0
    while page <= MAX_PAGES:
        params = {
            "api-key": api_key,
            "fq": f"({query})",
            "begin_date": begin_date,
            "end_date": end_date,
            "page": page,
            "sort": sort,
            # "fq": 'section_name:("World") AND NOT section_name:("Sports")'
        }

        try:
            response = requests.get(BASE_URL, params=params)
            requests_count += 1
            response.raise_for_status()
            data = response.json()

            meta = data.get("response", {}).get("metadata", {})
            offset = meta.get("offset", page * RESULTS_PER_PAGE)
            print(f"Страница {page}, offset: {offset}")

            docs = data["response"]["docs"]

            if not docs:
                print(f"Больше статей нет. Собрано {collected} статей за интервал.")
                break

            for doc in docs:
                pub_date = doc.get("pub_date") 
                pub_year = None
                pub_month = None
                if pub_date:
                    dt = datetime.fromisoformat(pub_date.replace("Z", "+00:00"))
                    pub_year = dt.year
                    pub_month = dt.month

                # подготовка keywords: список -> одна строка
                kw_list = [item.get("value", "").strip() for item in doc.get("keywords", [])]
                keywords_str = "; ".join(kw_list) if kw_list else None

                article = {
                    "nyt_id": doc.get("_id"),
                    "headline": doc.get("headline", {}).get("main"),
                    "pub_date": pub_date,
                    "pub_year": pub_year,
                    "pub_month": pub_month,
                    "abstract": doc.get("abstract"),
                    "web_url": doc.get("web_url"),
                    "section_name": doc.get("section_name"),
                    "news_desk": doc.get("news_desk"),
                    "type_of_material": doc.get("type_of_material"),
                    "keywords": keywords_str, 
                }
                articles.append(article)
                collected += 1

                if collected >= target_count:
                    print(f"Достигнут лимит {target_count} статей за интервал.")
                    break

            # если достигнут лимит по количеству статей — выходим из цикла страниц
            if collected >= target_count:
                break


            # limits: 500 requests per day and 5 requests per minute.
            time.sleep(13)
            page += 1

        except requests.exceptions.RequestException as e:
            print(f"Ошибка при запросе страницы {page}: {e}")
            time.sleep(15)
            continue

    # Если что‑то собрали — дописываем в CSV
    if articles:
        df = pd.DataFrame(articles)

        # Проверяем, существует ли уже файл, чтобы не дублировать заголовок
        file_exists = os.path.isfile(output_file)

        df.to_csv(
            output_file,
            mode="a",                # дописываем
            header=not file_exists,  # заголовок только если файл новый
            index=False,
            encoding="utf-8"
        )
        print(f"В файл {output_file} добавлено {len(articles)} записей.")
    else:
        print("За данный интервал не удалось собрать ни одной статьи.")

    return requests_count


# Пример вызова для одного месяца:
if __name__ == "__main__":
    collect_nyt_chunk(begin_date=20251101, end_date=20251130)
