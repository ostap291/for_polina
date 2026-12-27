# Інтерактивна романтична веб-сторінка для Telegram Mini App + бот

Мініпроєкт із двоекранною веб-сторінкою (`index.html`) та Telegram-ботом на Python (`bot.py`), готовим до запуску 24/7 через Docker.

## Файли проєкту

- `index.html` - автономна однофайлова веб-сторінка (термінальне інтро, типографічна мозаїка-серце, зоряне тло, іскорки й фрази на тап, лічильник днів від `20.06.2026`, живий мінімалістичний котик, `HapticFeedback`, фонова музика з fade-in).
- `bot.py` - Telegram-бот на Python 3.10+ (`aiogram` v3):
  - 4 inline-картки на вибір (`@username_бота `);
  - `/start` із меню (`відкрити`, `скільки ми разом`, `комплімент`, `відкрий, коли...`, `мій настрій`);
  - `/compliment` - теплі компліменти без повторів підряд;
  - `/together` - підрахунок днів і місяців від `20.06.2026`;
  - `/openwhen` - конверти підтримки «Відкрий, коли...»;
  - `/mood` - кнопка настрою з миттєвим сповіщенням тобі на `OWNER_CHAT_ID`;
  - `/myid` - показує числовий `chat_id`;
  - автоматичне привітання 20-го числа кожного місяця о `10:00` за Києвом (та в річницю);
  - вбудований HTTP healthcheck (`/health`) при заданому `PORT` для хмарного хостингу 24/7.
- `Dockerfile` та `.dockerignore` - готовий контейнер для деплою без термінала.
- `requirements.txt` - Python-залежності.
- `.env.example` - шаблон змінних оточення.
- `music.mp3` (опціонально) - фонова музика поруч із `index.html`.

## 1. Деплой веб-сторінки на GitHub Pages

1. Відкрий репозиторій на GitHub -> **Settings** -> **Pages**.
2. Обери **Source: Deploy from a branch**, гілку `main` та папку `/ (root)` -> **Save**.
3. Отриманий HTTPS-URL встав у змінну `WEB_APP_URL`.

## 2. Налаштування бота через `@BotFather`

1. `/newbot` -> отримай `BOT_TOKEN`.
2. `/setinline` -> увімкни Inline Mode.
3. `/newapp` -> вкажи `WEB_APP_URL`, отримай `MINI_APP_LINK` формату `https://t.me/username_бота/app`.

## 3. Запуск 24/7 без твого термінала (Koyeb / Railway / Render)

Найзручніше задеплоїти прямо з GitHub-репозиторію через `Dockerfile`:

### Варіант A: Koyeb (безкоштовний Nano-інстанс із Docker)
1. Зареєструйся на https://www.koyeb.com через GitHub.
2. Натисни **Create Service** -> **Web Service** -> **GitHub** -> обери свій репозиторій `for_polina` (гілка `main`).
3. У розділі **Builder** вибери **Dockerfile** (порт `8000`, health check шлях `/health`).
4. У **Environment variables** додай:
   - `BOT_TOKEN`
   - `MINI_APP_LINK`
   - `WEB_APP_URL`
   - `OWNER_CHAT_ID` (дізнайся командою `/myid` у боті)
   - `TARGET_CHAT_ID` (опціонально - її `chat_id` для привітань 20-го числа)
5. Натисни **Deploy** - за 1-2 хвилини бот працюватиме 24/7 навіть коли твій Mac вимкнений.

### Варіант B: Render / Railway / Fly.io
Підходить той самий `Dockerfile`: обери деплой із GitHub через Docker, пропиши змінні оточення з `.env.example` і відкрий порт `8000` (або той, що платформа передає в `PORT`).

> Примітка: на безкоштовних планах деяких платформ контейнер може «засинати» без вхідних запитів. Налаштуй безкоштовний пінг на `https://<твій-домен-хостингу>/health` раз на 5-10 хвилин через UptimeRobot або cron-job.org - тоді бот не засинатиме ніколи.

## 4. Локальний запуск (для перевірки)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python bot.py
```
