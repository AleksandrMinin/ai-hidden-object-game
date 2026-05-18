<p align="center">
  <img src="frontend/public/logo.png" width="128" alt="Hidden Object AI logo" />
</p>

<h1 align="center">Hidden Object AI</h1>

<p align="center">
  AI-powered hidden object game: upload any image, turn it into a playable level, find objects by clicking on the picture.
</p>

<p align="center">
  <img alt="Next.js" src="https://img.shields.io/badge/Next.js-15-black?style=for-the-badge&logo=nextdotjs" />
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-API-009688?style=for-the-badge&logo=fastapi" />
  <img alt="Docker" src="https://img.shields.io/badge/Docker-ready-2496ED?style=for-the-badge&logo=docker&logoColor=white" />
  <img alt="SAM2" src="https://img.shields.io/badge/SAM2-segmentation-5B6CFF?style=for-the-badge" />
  <img alt="Qwen" src="https://img.shields.io/badge/Qwen2.5--VL-labeling-FF6B6B?style=for-the-badge" />
</p>

## Что это

**Hidden Object AI** - веб-игра, которая превращает обычное изображение в уровень “найди предмет”.

Игрок загружает картинку, backend автоматически выделяет объекты, подписывает их цветом и названием, а затем предлагает находить эти предметы кликами по изображению.

Пример заданий:

```text
Find: red apple
Find: white cup
Find: green plant
```

Проект сделан как pet-project с продовым направлением: без обучения моделей, только готовый inference через SAM2 и Qwen2.5-VL.

## Возможности

- Загрузка изображений и создание уровней.
- Автоматическая сегментация объектов через SAM2.
- Классификация сегментов через Qwen2.5-VL: название, цвет, display name.
- Редактор уровня: переименование, скрытие плохих объектов, предпросмотр сегментов.
- Игровой режим: target object, score, mistakes, skip, give up, timer.
- Проверка клика по polygon/mask объекта.
- Простая username-авторизация без пароля: регистрация и вход под существующим игроком.
- Общие уровни для всех пользователей.
- Leaderboard и базовая статистика.
- Seed-уровни, которые автоматически появляются при чистом запуске.
- Docker-запуск в CPU и CUDA режимах.

## Быстрый старт

Нужны Docker и Docker Compose.

```bash
make models-cpu
make up-cpu
```

После запуска:

- Frontend: http://localhost:3000
- Backend docs: http://localhost:8000/docs

Остановить сервисы:

```bash
make down
```

Посмотреть логи:

```bash
make logs
```

## Запуск через Docker

### CPU

CPU режим самый простой и portable, но SAM2 и Qwen могут работать медленно на больших изображениях.

```bash
make models-cpu
make up-cpu
```

### CUDA

CUDA режим лучше для сервера с NVIDIA GPU. Перед запуском нужны NVIDIA driver и NVIDIA Container Toolkit.

```bash
make models-cuda
make up-cuda
```

### Полная Очистка

Команда удалит Docker volumes с БД, uploads и моделями:

```bash
make reset
```

## Выбор Qwen модели

По умолчанию используется:

```text
Qwen/Qwen2.5-VL-3B-Instruct
```

Можно выбрать более тяжелую модель через переменную `QWEN_MODEL`:

```bash
make models-cuda up-cuda QWEN_MODEL=Qwen/Qwen2.5-VL-7B-Instruct
```

Поддерживаемые варианты:

| Модель | Когда использовать |
| --- | --- |
| `Qwen/Qwen2.5-VL-3B-Instruct` | Локальная разработка, CPU, быстрые проверки |
| `Qwen/Qwen2.5-VL-7B-Instruct` | Хороший баланс качества и требований |
| `Qwen/Qwen2.5-VL-32B-Instruct` | Сервер с большим запасом VRAM |
| `Qwen/Qwen2.5-VL-72B-Instruct` | Максимальное качество, очень высокие требования |

Чем больше модель, тем лучше могут быть подписи объектов, но тем выше требования к RAM/VRAM и времени обработки.

## Команды Makefile

| Команда | Назначение |
| --- | --- |
| `make help` | Показать доступные команды |
| `make check` | Backend compile check и frontend typecheck |
| `make models-cpu` | Скачать веса моделей в Docker volume для CPU |
| `make models-cuda` | Скачать веса моделей в Docker volume для CUDA |
| `make up-cpu` | Запустить frontend и backend в CPU режиме |
| `make up-cuda` | Запустить frontend и backend в CUDA режиме |
| `make down` | Остановить сервисы |
| `make reset` | Удалить Docker volumes и начать с чистого состояния |
| `make logs` | Смотреть логи backend/frontend |
| `make seed-export` | Экспортировать готовые уровни из Docker в seed assets |
| `make seed-export-local` | Экспортировать уровни из локальной backend venv |

## Архитектура

```text
frontend/
  app/                 Next.js App Router pages
  components/          UI primitives
  lib/                 API client and shared types

backend/
  app/main.py          FastAPI app factory, routers, static mount
  app/api/routes/      HTTP endpoints
  app/services/        Game, auth and processing services
  app/models.py        SQLAlchemy entities
  app/game/            Hit testing and game logic
  app/ml/              SAM2 + Qwen pipeline
  app/seed.py          Seed import/export

docker-compose.yml     CPU Docker runtime
docker-compose.cuda.yml CUDA override
Makefile               Common local and server commands
```

## ML pipeline

```mermaid
flowchart LR
  A["Uploaded image"] --> B["SAM2 automatic masks"]
  B --> C["Filtering, deduplication, components"]
  C --> D["Selected mask candidates"]
  D --> E["Masked crop per candidate"]
  E --> F["Qwen2.5-VL JSON classification"]
  F --> G["level_objects"]
  G --> H["Click hit-test by polygon"]
```

Коротко: SAM2 ищет сегменты без промпта, backend чистит шум и дубли, Qwen2.5-VL подписывает каждый выбранный crop понятным названием и цветом. Тяжелые ML-этапы выполняются в отдельных worker-процессах внутри backend-контейнера, чтобы память SAM2 и Qwen освобождалась предсказуемо.


## Seed-уровни

Runtime БД и uploads не коммитятся. Для демо-уровней используется отдельный seed-набор:

```text
backend/app/seed_assets/levels.json
backend/app/seed_assets/uploads/level_1.jpg
backend/app/seed_assets/uploads/level_2.jpg
backend/app/seed_assets/uploads/level_3.jpg
```

При чистом запуске backend проверяет БД. Если уровней еще нет, он автоматически импортирует seed-набор.

Чтобы сохранить красивые уровни после обработки на сервере:

```bash
make seed-export
git add backend/app/seed_assets
git commit -m "Add demo levels"
git push
```

Рекомендуемый цикл:

1. Запустить сервис на сервере.
2. Загрузить изображения через UI.
3. Дождаться обработки.
4. Почистить и переименовать объекты в редакторе.
5. Выполнить `make seed-export`.
6. Закоммитить `backend/app/seed_assets`.

Экспорт именует изображения стабильно: `level_1.jpg`, `level_2.jpg`, и так далее.

## Локальная разработка без Docker

Backend:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-ml.txt
SAM2_BUILD_CUDA=0 pip install --no-build-isolation \
  "sam-2 @ git+https://github.com/facebookresearch/sam2.git@2b90b9f5ceec907a1c18123530e92e794ad901a4"
uvicorn app.main:app --reload --port 8000
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

## Где лежат данные

В Docker данные живут в volumes.

Локально эти пути не нужно коммитить:

```text
backend/data/hidden_objects.sqlite3
backend/storage/uploads/
backend/storage/masks/
backend/models/huggingface/
```
