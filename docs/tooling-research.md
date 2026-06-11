# Инструменты для сбора данных PH

Дата исследования: 2026-06-10.

## Выбранный стек

### Базовый runtime

- Python 3.9+ — основной язык, потому что у него зрелая экосистема для HTTP, парсинга, валидации и анализа данных.
- SQLite — локальное хранилище запусков, raw payload metadata и нормализованных записей.
- JSON Lines — простой формат экспорта для последующего анализа, ML или загрузки в другую БД.

### HTTP и API

- `httpx` — основной HTTP-клиент. Причины: sync/async API, HTTP/2, строгие timeouts, connection pooling, cookies, proxies, типизация.
- В проекте уже используется в `src/ph_data_collection/http_client.py`.

### Валидация и схема

- `pydantic` — валидация конфигов, источников и нормализованных записей.
- В проекте уже используется в `src/ph_data_collection/models.py`.

### HTML extraction

- BeautifulSoup — надежный базовый parser для CSS selectors и грязного HTML.
- `selectolax` — optional fast parser для больших объемов HTML. Его стоит подключать, когда будет много страниц и станет важна скорость.

### Crawling

- Scrapy — optional crawler layer для большого числа страниц, очередей, pipelines, AutoThrottle и feed exports.
- Не стоит начинать с полного Scrapy-проекта, пока неизвестны реальные источники. Но если источников будет много, Scrapy станет правильным следующим уровнем.

### Browser automation

- Playwright — optional слой для JavaScript-heavy сайтов: network capture, XHR/fetch discovery, screenshots, traces, auth state.
- В проект добавлен `discover-browser`, который фиксирует JSON network responses. Для запуска нужны `playwright` и браузер Chromium.

### Аналитика и контроль качества

- `pandas` — быстрый ручной анализ экспортов и аномалий.
- DuckDB — локальная аналитическая БД для JSONL/Parquet, когда данных станет больше.
- `pytest` — тесты парсеров на сохраненных raw fixtures.
- `ruff` — быстрый lint/format.

## Browser extensions для ручной разведки

Эти расширения не являются частью автоматического collector runtime. Их стоит использовать в отдельном чистом браузерном профиле без личных аккаунтов.

- JSONVue
  - Chrome Web Store ID: `chklaanhfefbnpoihckbnefhakgolnmc`
  - Назначение: просмотр и валидация JSON-ответов прямо в браузере.

- Wappalyzer - Technology profiler
  - Chrome Web Store ID: `gppongmhjkpfnbhagpmjfkannfbllamg`
  - Назначение: понять стек сайта: CMS, frontend framework, CDN, analytics, ecommerce и т.д.

## Почему осторожно с расширениями

Расширения браузера имеют доступ к содержимому страниц и иногда к чувствительным данным. Для сбора данных лучше полагаться на код, который лежит в репозитории, версионируется и ревьюится. Расширения полезны только для короткой ручной разведки.

## Практический workflow

1. `probe-site URL` — проверить статические признаки страницы.
2. DevTools Network — посмотреть XHR/fetch и JSON endpoints.
3. JSONVue — удобно изучить большой JSON-ответ.
4. Wappalyzer — понять, на каком стеке сайт и где могут быть API.
5. Если данные приходят только после JS: `discover-browser URL`.
6. Если источник статический: добавить `http_json`, `http_html_css` или `http_sitemap`.
7. Если нужен полноценный обход сайта: выделить Scrapy spider.
8. На каждый источник сохранить raw fixture и добавить тест парсера.

## Инструменты, фактически использованные в этой итерации

- `web.run` — исследование официальной документации и Chrome Web Store.
- `tool_search` — проверка доступных дополнительных инструментов в среде; нашел multi-agent tools, но я их не запускал, потому что пользователь не просил делегировать работу субагентам.
- `exec_command` — осмотр локальной среды, списка пакетов и проверка CLI.
- `apply_patch` — внесение изменений в проект.
- `httpx`, `pydantic`, `beautifulsoup4` — использованы в коде collector.

## Источники исследования

- Scrapy documentation: `https://docs.scrapy.org/en/latest/intro/overview.html`
- Playwright for Python documentation: `https://playwright.dev/python/docs/intro`
- HTTPX documentation: `https://www.python-httpx.org/`
- Pydantic documentation: `https://pydantic.dev/docs/validation/latest/get-started/`
- selectolax documentation: `https://selectolax.readthedocs.io/en/latest/`
- pytest documentation: `https://docs.pytest.org/en/stable/`
- JSONVue Chrome Web Store: `https://chromewebstore.google.com/detail/jsonvue/chklaanhfefbnpoihckbnefhakgolnmc`
- Wappalyzer Chrome Web Store: `https://chromewebstore.google.com/detail/wappalyzer-technology-pro/gppongmhjkpfnbhagpmjfkannfbllamg`
