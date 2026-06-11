# Полезные репозитории для PH Data Collection

Дата: 2026-06-11.

Этот документ фиксирует найденные GitHub-проекты, которые могут помочь в сборе данных с PH и похожих adult-video источников. Цель — понять, какие данные нам нужны, где уже есть похожая логика, что можно перенять идеологически, а что лучше не использовать напрямую.

## Короткий вывод

Один готовый проект не закрывает нашу задачу целиком. Лучший вариант — собрать собственный collector на базе нашего текущего каркаса и перенять идеи из нескольких проектов:

- `tinyPornManager` — лучший источник идей для детальных метаданных видео.
- `pornhubSpider` — полезен для списков видео, related videos и `mediaDefinitions`, но устарел.
- `pornhub-selenium-scraper` — простой пример браузерного сбора списков видео.
- `plugin.video.hubgay` — полезен API-подходом и нормализацией video item fields, но GPL-3.0.
- `harvestr` — полезен архитектурой scraper pipeline, дедупликацией, history, cookies и Web UI.

## Таблица покрытия данных

| Что нам нужно | Конкретные поля | Где есть похожая логика | Чем это полезно нам |
|---|---|---|---|
| Профиль модели | `profile_url`, `username`, `display_name`, `avatar`, `cover`, `verified`, `bio`, `links`, `stats` | Частично `harvestr`, частично нужно делать самим | Готового хорошего profile extractor не найдено. Нужно написать свой parser под модель/профиль. |
| Список видео модели | `viewkey`, `video_id`, `title`, `url`, `thumbnail`, `preview`, `duration`, `published_at` | [`cksgf/pornhubSpider`](https://github.com/cksgf/pornhubSpider), [`kmpoltorak/pornhub-selenium-scraper`](https://github.com/kmpoltorak/pornhub-selenium-scraper), [`KevinStreetCoder/harvestr`](https://github.com/KevinStreetCoder/harvestr) | Можно взять идею обхода listing/search pages и нормализации карточек видео. |
| Детальные метаданные видео | `title`, `original_title`, `description`, `upload_date`, `duration`, `thumbnail`, `tags`, `categories`, `actors`, `author` | [`scoooooott/tinyPornManager`](https://github.com/scoooooott/tinyPornManager) | Самый полезный источник. Показывает, что можно читать `application/ld+json`, `VIDEO_SHOW`, `flashvars_<videoId>` и DOM-блоки страницы. |
| Уникальные ID видео | `viewkey`, `data-video-id` | [`scoooooott/tinyPornManager`](https://github.com/scoooooott/tinyPornManager), [`cksgf/pornhubSpider`](https://github.com/cksgf/pornhubSpider) | `viewKey` стоит сделать главным `external_id`, а `data-video-id` хранить как дополнительный ID. |
| Рейтинг и голоса | `votes_up`, `votes_down`, `rating`, `total_votes` | [`scoooooott/tinyPornManager`](https://github.com/scoooooott/tinyPornManager) | Можно перенять идею чтения rating/votes из video page DOM. |
| Автор/канал/модель видео | `author_name`, `author_url`, `author_avatar` | [`scoooooott/tinyPornManager`](https://github.com/scoooooott/tinyPornManager) | Полезно для связи video -> profile/model/channel. |
| Актеры/порнозвезды | `actors`, `actor_url`, `actor_avatar` | [`scoooooott/tinyPornManager`](https://github.com/scoooooott/tinyPornManager) | Можно использовать как структуру для `people`/`actors` в payload. |
| Категории и теги | `categories`, `tags` | [`scoooooott/tinyPornManager`](https://github.com/scoooooott/tinyPornManager), [`moedje/plugin.video.hubgay`](https://github.com/moedje/plugin.video.hubgay), [`cksgf/pornhubSpider`](https://github.com/cksgf/pornhubSpider) | Хорошо покрывается найденной логикой. |
| Превью/mediabook | `preview_video`, `mediabook`, `trailer_url` | [`scoooooott/tinyPornManager`](https://github.com/scoooooott/tinyPornManager), [`cksgf/pornhubSpider`](https://github.com/cksgf/pornhubSpider) | Нужно для аналитики и визуального контроля записей. |
| Thumbnails / fanart | `thumbnail_url`, `thumb_variants`, `backgrounds` | [`scoooooott/tinyPornManager`](https://github.com/scoooooott/tinyPornManager) | Есть полезная идея генерации дополнительных thumbnail URLs из шаблона. |
| Ссылки на видео по качествам | `quality`, `format`, `videoUrl`, `defaultQuality` | [`cksgf/pornhubSpider`](https://github.com/cksgf/pornhubSpider), [`BEPb/Pornhub_dl_gui`](https://github.com/BEPb/Pornhub_dl_gui), [`Kiritow/PHDownloader`](https://github.com/Kiritow/PHDownloader), [`lav13enrose/Pornhub-Video-Downloader`](https://github.com/lav13enrose/Pornhub-Video-Downloader), [`KevinStreetCoder/harvestr`](https://github.com/KevinStreetCoder/harvestr) | Нужно только если будем скачивать видео или анализировать доступные качества. Для метаданных достаточно хранить media definitions без скачивания. |
| Related videos | `related_video_ids`, `related_titles`, `related_urls` | [`cksgf/pornhubSpider`](https://github.com/cksgf/pornhubSpider) | У него есть идея endpoint вида `/video/relateds?ajax=1&id=...`. Нужно перепроверить актуальность. |
| Search/category scraping | `query`, `category`, `page`, `video list` | [`kmpoltorak/pornhub-selenium-scraper`](https://github.com/kmpoltorak/pornhub-selenium-scraper), [`cksgf/pornhubSpider`](https://github.com/cksgf/pornhubSpider), [`moedje/plugin.video.hubgay`](https://github.com/moedje/plugin.video.hubgay) | Для массового поиска и первичного наполнения базы. Реализовывать лучше через Playwright, а не Selenium. |
| Shorties | `short_video_url`, `short_video_id`, `title`, `author` | [`MetaLoan/pornhub-shorties-download`](https://github.com/MetaLoan/pornhub-shorties-download) | Нужно только если shorties войдут в scope. |
| История запусков и дедуп | `first_seen_at`, `last_seen_at`, `payload_hash`, `source_id`, history | [`KevinStreetCoder/harvestr`](https://github.com/KevinStreetCoder/harvestr), наш collector | У нас уже есть SQLite/history. У Harvestr полезны идеи content-based dedup и rolling history. |
| Cookies/auth/browser mode | cookies, browser session, dynamic rendering | [`KevinStreetCoder/harvestr`](https://github.com/KevinStreetCoder/harvestr), [`scoooooott/tinyPornManager`](https://github.com/scoooooott/tinyPornManager) | Для сложных страниц и динамических данных лучше использовать Playwright. |
| Download pipeline | `yt-dlp`, `ffmpeg`, `aria2c`, HLS/DASH | [`KevinStreetCoder/harvestr`](https://github.com/KevinStreetCoder/harvestr), [`BEPb/Pornhub_dl_gui`](https://github.com/BEPb/Pornhub_dl_gui), [`Kiritow/PHDownloader`](https://github.com/Kiritow/PHDownloader), [`lav13enrose/Pornhub-Video-Downloader`](https://github.com/lav13enrose/Pornhub-Video-Downloader) | Нужно только если задача расширится до скачивания видео. Сейчас приоритет — сбор структурированных данных. |

## Карточки проектов

### 1. `scoooooott/tinyPornManager`

Ссылка: <https://github.com/scoooooott/tinyPornManager>

Что делает сам по себе:

Проект является scraper addon для tinyMediaManager v4. Он предназначен для обогащения локальных видеофайлов метаданными с Pornhub. Пользователь хранит видео локально, tinyMediaManager находит ID видео, а addon подтягивает title, thumbnails, actors, genres, tags, year, rating, duration и другие поля.

Чем полезен нам:

Это самый полезный проект для блока **детального парсинга video page**. В коде есть современный Playwright-подход и конкретные источники данных:

- `script[type="application/ld+json"]`;
- глобальный объект `VIDEO_SHOW`;
- `flashvars_<videoId>`;
- `#player[data-video-id]`;
- `#hd-leftColVideoPage`;
- элементы с `data-label='Pornstar'`, `data-label='Category'`, `data-label='Tag'`;
- votes/rating из DOM;
- mediabook/trailer;
- thumbnail variants.

Что можно перенять:

- Сделать `viewKey` главным `external_id`.
- Хранить `data-video-id` как дополнительный ID.
- Парсить `ld+json` как основной надежный слой метаданных.
- Парсить `VIDEO_SHOW` для translated/original title.
- Парсить `flashvars` для thumbnail patterns.
- Парсить actors/categories/tags/rating из DOM через Playwright.

Ограничения:

- Это Java addon, не Python.
- Код заточен под tinyMediaManager, поэтому копировать его напрямую не нужно.
- Нам лучше переписать логику на Python/Playwright в нашем стиле.

Оценка полезности: высокая.

### 2. `KevinStreetCoder/harvestr`

Ссылка: <https://github.com/KevinStreetCoder/harvestr>

Что делает сам по себе:

Harvestr — большой Python-инструмент для архивации видео по username на 50+ сайтах. Он умеет пробовать разные сайты, искать профили/видео, скачивать найденное, вести history, failed state, дедупликацию, работать через Web UI и CLI. Pornhub там один из поддерживаемых adult tube sites, в основном через `yt-dlp` и общую архитектуру.

Чем полезен нам:

Полезен прежде всего архитектурой, а не конкретно Pornhub parser'ом. У проекта хороший pipeline:

- `probe(username)` — проверить, существует ли профиль/страница;
- `enumerate(hit, username, limit)` — собрать список видео;
- `extract_stream(video)` — получить stream/download URL;
- history/dedup/failed state;
- parallel probing;
- cookie handling;
- Web UI;
- download stack.

Что можно перенять:

- Контракт scraper'ов: `probe -> enumerate -> extract_detail/extract_stream`.
- Идею разделения `VideoRef`, `ProbeHit`, site-specific scraper.
- Content-based dedup подход.
- Историю успешных и неуспешных запусков.
- Конфиг performer/site filters.

Ограничения:

- Проект шире нашей задачи и тяжелее по зависимостям.
- Фокус на скачивании/архивации видео, а не на чистой аналитической базе метаданных.
- Не стоит тащить целиком, лучше взять архитектурные идеи.

Оценка полезности: высокая для архитектуры, средняя для PH-specific parsing.

### 3. `cksgf/pornhubSpider`

Ссылка: <https://github.com/cksgf/pornhubSpider>

Что делает сам по себе:

Python-скрипт для Pornhub scraping. В README описаны три функции:

- `getVideoList` — получить список видео с произвольной страницы;
- `getVideoUrl` — получить video URLs по качествам и video ID;
- `getVideoSimilar` — получить related videos.

Чем полезен нам:

Проект ближе всего к нашей задаче по простому сбору video list и related videos. Он показывает, какие поля можно извлекать из карточек:

- `title`;
- `preview`;
- `pic`;
- `url`;
- `time`.

Также он показывает старый подход к `mediaDefinitions` и related endpoint.

Что можно перенять:

- Схему полей video list.
- Идею related endpoint: `/video/relateds?ajax=1&id=...`.
- Идею извлечения `mediaDefinitions` со страницы видео.

Ограничения:

- README прямо говорит, что после изменений Pornhub в 2019 проект плохо работает.
- Селекторы и regex могут быть устаревшими.
- Код очень небольшой и без тестов.

Оценка полезности: средняя. Полезен как историческая карта полей и endpoints.

### 4. `kmpoltorak/pornhub-selenium-scraper`

Ссылка: <https://github.com/kmpoltorak/pornhub-selenium-scraper>

Что делает сам по себе:

Python Selenium scraper. Открывает Pornhub в Chrome, ищет заданные категории, проходит по страницам результатов и сохраняет title/link видео в CSV-like файл.

Чем полезен нам:

Это простой пример browser-based scraping. Он показывает минимальный сценарий:

- открыть сайт в браузере;
- использовать search input;
- пройти pagination;
- собрать ссылки `view_video.php`;
- сохранить `title,url`.

Что можно перенять:

- Идею браузерного обхода search/category pages.
- Простую структуру CSV output для быстрых экспериментов.

Ограничения:

- Selenium + chromedriver менее удобны для нас, чем Playwright.
- Собирает только title/link.
- Нет детальных метаданных видео.
- Нет профилей моделей.

Оценка полезности: средняя/низкая. Полезен как минимальный browser scraping пример.

### 5. `moedje/plugin.video.hubgay`

Ссылка: <https://github.com/moedje/plugin.video.hubgay>

Что делает сам по себе:

Kodi/XBMC addon для adult video sites. README говорит, что он работает с Pornhub affiliate API для нескольких сайтов. Код нормализует API/video items в Kodi list items.

Чем полезен нам:

Полезен тем, что показывает API-style подход и список типовых video item fields:

- `url`, `link`, `embed`;
- `default_thumb`, `main_thumb`, `thumbnail`, `thumb`;
- `views`;
- `duration`, `length`;
- `id`, `video_id`;
- `title`;
- `publish_date`;
- `categories`;
- `tags`.

Что можно перенять:

- Идею нормализации разных API-ответов к единой video schema.
- Возможные webmaster/affiliate endpoints.
- Поля для payload.

Ограничения:

- Лицензия GPL-3.0, поэтому код нельзя просто копировать в наш проект без учета лицензии.
- Код старый, под Kodi/XBMC и Python 2-style API.
- Проект не сфокусирован только на Pornhub.

Оценка полезности: средняя. Полезен идеями и полями, осторожно с лицензией.

### 6. `BEPb/Pornhub_dl_gui`

Ссылка: <https://github.com/BEPb/Pornhub_dl_gui>

Что делает сам по себе:

Python GUI downloader для Pornhub. Пользователь вводит URL видео, приложение валидирует ссылку и скачивает видео через `youtube_dl`.

Чем полезен нам:

Проект больше про скачивание одного URL, а не про сбор базы данных. Может быть полезен только если мы решим добавить download mode.

Что можно перенять:

- Простую проверку URL.
- Идею GUI для ручного скачивания.
- Использование `youtube_dl`/аналогичного extractor'а для получения download info.

Ограничения:

- Не собирает profile data.
- Не делает массовый crawling.
- Не является хорошей основой для метаданных.
- Использует `youtube_dl`, а в современных проектах чаще берут `yt-dlp`.

Оценка полезности: низкая/средняя.

### 7. `Kiritow/PHDownloader`

Ссылка: <https://github.com/Kiritow/PHDownloader>

Что делает сам по себе:

Небольшой Python downloader для Pornhub, учебный проект.

Чем полезен нам:

Может быть полезен, если понадобится понять механику получения downloadable URLs, конфигов и простого download flow.

Что можно перенять:

- Легкую структуру downloader'а.
- Возможные функции для разбора URL.

Ограничения:

- Низкая полнота.
- Фокус на скачивании, а не на data collection.
- Не покрывает profile metadata.

Оценка полезности: низкая.

### 8. `lav13enrose/Pornhub-Video-Downloader`

Ссылка: <https://github.com/lav13enrose/Pornhub-Video-Downloader>

Что делает сам по себе:

Python downloader для Pornhub video URL.

Чем полезен нам:

Как и другие downloader'ы, полезен только в сценарии, если нам понадобятся direct video URLs или download mode.

Что можно перенять:

- Разбор video URL.
- Возможные приемы получения download URL.

Ограничения:

- Не profile extractor.
- Не collector.
- Мало звезд и небольшая кодовая база.

Оценка полезности: низкая.

### 9. `MetaLoan/pornhub-shorties-download`

Ссылка: <https://github.com/MetaLoan/pornhub-shorties-download>

Что делает сам по себе:

JavaScript/browser-extension проект для Pornhub shorties download.

Чем полезен нам:

Полезен только если мы включаем в scope короткие видео/shorties. Тогда можно посмотреть:

- browser extension flow;
- content script;
- native host approach;
- как извлекаются shorties URLs.

Что можно перенять:

- Идею browser-extension сбора shorties.
- Логику content script для данных, которые удобнее достать прямо из DOM/browser context.

Ограничения:

- Не покрывает обычные video pages/profile pages.
- Не Python.
- Не основной приоритет.

Оценка полезности: низкая, если shorties не нужны; средняя, если shorties входят в продукт.

### 10. `Mieni7787/pornhub-model-extractor-videos-profile`

Ссылка: <https://github.com/Mieni7787/pornhub-model-extractor-videos-profile>

Что делает сам по себе:

README заявляет приложение для извлечения данных из профилей Pornhub: model info и video data. Пользователь должен скачать ZIP, запустить приложение, ввести profile URL и получить/экспортировать данные.

Что реально найдено:

В репозитории нет нормального исходного кода. Есть README и ZIP-архивы с Windows binary/script bundle:

- `init.exe`;
- `LaunchApp.bat`;
- `icon.txt`;
- `luajit.exe`;
- `lua51.dll`;
- `Launcher.cmd`;
- `arch.txt`.

`icon.txt` и `arch.txt` выглядят как большие обфусцированные Lua-скрипты. Запускать такие файлы не стоит.

Чем полезен нам:

Почти не полезен технически. Полезен только как подтверждение продуктовой идеи: людям нужен extractor для model profile + video data.

Что можно перенять:

- Идею scope: profile URL -> model info + video list.

Ограничения:

- Нет прозрачного исходного кода.
- Есть `.exe/.dll/.bat/.cmd`.
- Обфусцированные скрипты.
- Не стоит использовать как зависимость или основу.

Оценка полезности: очень низкая.

## Приоритет интеграции в наш проект

1. Реализовать `ph_video_detail_parser` по мотивам `tinyPornManager`.
2. Реализовать `ph_video_list_parser` по мотивам `pornhubSpider` и `pornhub-selenium-scraper`, но через Playwright.
3. Реализовать `ph_profile_parser` самостоятельно, потому что хорошего готового решения не найдено.
4. Вынести scraper contract ближе к Harvestr: `probe`, `enumerate`, `extract_detail`, `store`.
5. Сохранять raw HTML/JSON и Playwright network dumps в наш existing raw layer.
6. Добавить tests на сохраненных fixtures для каждого parser'а.

## Предлагаемая целевая схема PH records

### Profile

```json
{
  "source_id": "ph_profile",
  "external_id": "profile:username",
  "url": "https://...",
  "payload": {
    "record_type": "profile",
    "username": "...",
    "display_name": "...",
    "avatar_url": "...",
    "cover_url": "...",
    "bio": "...",
    "verified": true,
    "stats": {
      "videos": 0,
      "views": 0,
      "subscribers": 0
    },
    "links": []
  }
}
```

### Video

```json
{
  "source_id": "ph_profile",
  "external_id": "video:viewkey",
  "title": "...",
  "url": "https://www.pornhub.com/view_video.php?viewkey=...",
  "published_at": "2026-06-11",
  "payload": {
    "record_type": "video",
    "profile_external_id": "profile:username",
    "viewkey": "...",
    "video_id": "...",
    "original_title": "...",
    "description": "...",
    "duration": "...",
    "thumbnail_url": "...",
    "preview_url": "...",
    "author": {
      "name": "...",
      "url": "...",
      "avatar_url": "..."
    },
    "actors": [],
    "categories": [],
    "tags": [],
    "rating": {
      "score": 0,
      "votes_up": 0,
      "votes_down": 0,
      "total_votes": 0
    },
    "media_definitions": [],
    "related_videos": [],
    "download": {
      "status": "success",
      "file_path": "data/downloads/ph_profile/viewkey/video.mp4",
      "quality": "best[height<=720]/best"
    }
  }
}
```

## Лицензионные заметки

- MIT-проекты проще использовать как источник идей и, при необходимости, кода с attribution.
- GPL-3.0 проекты, например `plugin.video.hubgay`, нельзя просто копировать в наш проект без влияния на лицензию. Лучше использовать только идеи и переписать реализацию.
- Проекты с бинарниками/обфусцированным кодом, например `Mieni7787/pornhub-model-extractor-videos-profile`, не использовать как кодовую базу.

## Реализация v1 в нашем проекте

Добавлен source type `ph_profile`. Реализация переписана самостоятельно на Python и использует найденные проекты только как карту подходов:

- `tinyPornManager`: идея читать `application/ld+json`, `VIDEO_SHOW`, `flashvars_<videoId>`, `#player[data-video-id]`, actors/categories/tags/rating.
- `pornhubSpider`: идея нормализовать video cards, `mediaDefinitions` и related endpoint `/video/relateds?ajax=1&id=...`.
- `pornhub-selenium-scraper`: идея browser-based обхода listing/search-like pages, но Selenium заменен на Playwright.
- `harvestr`: идея pipeline `profile -> enumerate -> detail -> download/history`.

Код находится в `src/ph_data_collection/ph/` и подключается через обычный `collect --source ph_profile_example`. Скачивание реализовано через `yt-dlp`, результаты скачивания пишутся в таблицу `download_assets`, а полный raw bundle сохраняется в существующий `raw_payloads`.
