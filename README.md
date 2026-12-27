# Інтерактивна романтична веб-сторінка для Telegram Mini App + «Зіфірка» + бот

Мініпроєкт із двома Telegram Mini App (`index.html` - серце, `cat.html` - киця-тамагочі «Зіфірка») та Telegram-ботом на Python (`bot.py`), готовим до роботи 24/7 через Docker + Upstash Redis.

## Файли проєкту

- `index.html` - романтична веб-сторінка (термінальне інтро, типографічна мозаїка-серце, зоряне тло, іскорки й фрази на тап, лічильник днів від `20.06.2026`, живий мінімалістичний котик, `HapticFeedback`, музика з fade-in).
- `cat.html` - окрема Mini App «Зіфірка» (живий анімований котик, погладжування пальцем і «кусь» животика, меню їжі з зефірками, 20-секундна міні-гра «Злови вогник», 6 аксесуарів у шафі, стрік турботи, рівні дружби, досягнення, нічничок).
- `bot.py` - Telegram-бот на Python 3.10+ (`aiogram` v3):
  - 2 inline-картки з іконками (`щось важливе 🤍` та `ще сюрпризи 🐾`);
  - `/start` із повним меню (серце, Зіфірка, статистика, 36 компліментів, 5 конвертів «відкрий, коли...», 14 настроїв, 8 швидких дій + «написати своє», спільні нотатки);
  - постійне збереження спільних нотаток і підписників у **Upstash Redis** (`REDIS_URL`, із резервним локальним `bot_state.json`);
  - автоматичне привітання 20-го числа кожного місяця о `10:00` за Києвом (+ річниця);
  - вбудований HTTP healthcheck (`/` та `/health`) для 24/7 хостингу.
- `icons/` - 4 мінімалістичні PNG-аватарки `256x256`.
- `Dockerfile` та `.dockerignore` - готовий контейнер для деплою 24/7.
- `requirements.txt` - Python-залежності (`aiogram`, `python-dotenv`, `tzdata`, `redis`).
- `.env.example` - шаблон змінних оточення.

## Деплой 24/7 (Render + Upstash Redis + cron-job.org)

1. **GitHub Pages:** у репозиторії **Settings** -> **Pages** -> `main` / `/ (root)` -> публікує `index.html`, `cat.html`, `music.mp3` та `icons/`.
2. **Upstash Redis (безкоштовно, щоб нотатки не стирались на Render):**
   - Зайди на https://upstash.com через GitHub -> **Create Database** (Free, регіон Europe).
   - У розділі **Details / Connect** скопіюй **Redis URL** (починається з `rediss://default:...`).
   - У Render -> твій сервіс -> **Environment** -> додай `REDIS_URL` = це посилання -> **Save, rebuild, and deploy**.
3. **Render (Web Service, Docker, Free):**
   - Пропиши `BOT_TOKEN`, `MINI_APP_LINK`, `WEB_APP_URL`, `OWNER_CHAT_ID` (дізнайся через `/myid`), `REDIS_URL`, опціонально `TARGET_CHAT_ID`.
4. **cron-job.org:** пінг `GET` раз на 5-10 хвилин на `https://<твій-сервіс>.onrender.com/health`, щоб Render не засинав.
