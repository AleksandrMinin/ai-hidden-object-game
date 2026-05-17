<p align="center">
  <img src="frontend/public/logo.svg" width="120" alt="Hidden Object AI logo" />
</p>

# Hidden Object AI

**Hidden Object AI** — веб-игра, которая превращает любую картинку в уровень “найди предмет”.
Пользователь загружает изображение, backend находит сегменты объектов, Qwen подписывает их цветом и названием, а игрок кликает по картинке и ищет нужные предметы.

## Что умеет

- загрузка изображений и создание уровней;
- обработка изображения через SAM2 + Qwen2.5-VL;
- редактирование объектов уровня: переименование, скрытие лишних сегментов;
- игровой режим с кликами по маскам, score, skip, give up и таймером;
- простая username-авторизация без пароля;
- общий список уровней для всех пользователей;
- leaderboard;
- seed-уровни для чистого запуска из GitHub.

## Архитектура

```text
frontend/        Next.js + TypeScript + Tailwind CSS
backend/         FastAPI + SQLAlchemy + SQLite
backend/app/ml/  SAM2/Qwen pipeline
docker-compose   production-like CPU/CUDA запуск
```

### ML pipeline

1. **SAM2** генерирует candidate masks.
2. Backend фильтрует шум по `predicted_iou`, `stability_score`, размеру маски и дублям.
3. Post-processing держит важный инвариант: один candidate = одна связная область, поэтому `bbox`, `polygon`, preview и Qwen crop описывают один объект.
4. **Qwen2.5-VL** получает masked crop и возвращает JSON:
   `label`, `color_name`, `display_name`.
5. Принятые объекты сохраняются как `level_objects`.
6. Во время игры клик проверяется по `mask_polygon`.

## Быстрый старт через Docker

Нужны Docker и Docker Compose.

### CPU режим

```bash
make models-cpu
make up-cpu
```

Открыть:

- Frontend: http://localhost:3000
- Backend docs: http://localhost:8000/docs

### CUDA режим

На сервере должны быть NVIDIA driver и NVIDIA Container Toolkit.

```bash
make models-cuda
make up-cuda
```

Проверить логи:

```bash
make logs
```

Остановить:

```bash
make down
```

Полностью очистить Docker volumes:

```bash
make reset
```

## Выбор Qwen модели

По умолчанию используется:

```text
Qwen/Qwen2.5-VL-3B-Instruct
```

Можно выбрать более тяжёлую модель без изменения кода:

```bash
make models-cuda up-cuda QWEN_MODEL=Qwen/Qwen2.5-VL-7B-Instruct
```

Другие варианты:

```text
Qwen/Qwen2.5-VL-3B-Instruct
Qwen/Qwen2.5-VL-7B-Instruct
Qwen/Qwen2.5-VL-32B-Instruct
Qwen/Qwen2.5-VL-72B-Instruct
```

Чем больше модель, тем лучше могут быть подписи объектов, но тем больше требования к VRAM/RAM и времени инференса.

## Makefile команды

```bash
make help          # список команд
make check         # backend py_compile + frontend typecheck
make seed-export   # экспорт готовых уровней из Docker volumes в seed_assets
make seed-export-local # экспорт готовых уровней из локальной venv/SQLite
make models-cpu    # скачать веса SAM2/Qwen в Docker volume для CPU
make models-cuda   # скачать веса SAM2/Qwen в Docker volume для CUDA
make up-cpu        # запустить сервисы в CPU режиме
make up-cuda       # запустить сервисы в CUDA режиме
make down          # остановить сервисы
make reset         # удалить volumes и начать с чистого состояния
make logs          # смотреть логи
```

## Seed уровни и сохранение уровней в GitHub

SQLite-БД и runtime uploads не нужно коммитить. Вместо этого уровни экспортируются в seed:

```text
backend/app/seed_assets/levels.json
backend/app/seed_assets/uploads/*
```

Как сохранить уровни после обработки на сервере:

```bash
make seed-export
git add backend/app/seed_assets
git commit -m "Add demo levels"
git push
```

При чистом запуске backend проверяет БД. Если уровней ещё нет, он автоматически импортирует seed-набор.

Это даёт удобный цикл:

1. поднять сервис на сервере;
2. загрузить и обработать красивые уровни через UI;
3. руками почистить объекты;
4. выполнить `make seed-export`;
5. закоммитить `backend/app/seed_assets`.

Если уровни были сделаны не в Docker, а локально через `.venv`, используй:

```bash
make seed-export-local
```

## Локальная разработка без Docker

Backend:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-ml.txt
uvicorn app.main:app --reload --port 8000
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

## Данные и веса

- SQLite: `backend/data/hidden_objects.sqlite3`
- Загруженные картинки: `backend/storage/uploads/`
- Модели Hugging Face: `backend/models/huggingface/`

Эти директории не коммитятся. В Docker они живут в volumes.
