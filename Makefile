QWEN_MODEL ?= Qwen/Qwen2.5-VL-3B-Instruct
COMPOSE = QWEN_MODEL="$(QWEN_MODEL)" docker compose
COMPOSE_CUDA = QWEN_MODEL="$(QWEN_MODEL)" docker compose -f docker-compose.yml -f docker-compose.cuda.yml

.PHONY: help backend frontend check seed-export seed-export-local models-cpu models-cuda up-cpu up-cuda down reset logs

help:
	@echo "AI Hidden Object Game"
	@echo ""
	@echo "Local development:"
	@echo "  make backend       Run FastAPI locally"
	@echo "  make frontend      Run Next.js locally"
	@echo "  make check         Run backend/frontend static checks"
	@echo ""
	@echo "Seed/demo levels:"
	@echo "  make seed-export   Export ready Docker levels into backend/app/seed_assets"
	@echo "  make seed-export-local Export ready local venv levels into backend/app/seed_assets"
	@echo ""
	@echo "Docker production-like run:"
	@echo "  make models-cpu    Build image and download SAM2/Qwen weights for CPU"
	@echo "  make models-cuda   Build image and download SAM2/Qwen weights for CUDA"
	@echo "  make up-cpu        Start services in CPU mode"
	@echo "  make up-cuda       Start services in CUDA mode"
	@echo "  make down          Stop services"
	@echo "  make reset         Stop services and remove Docker volumes"
	@echo ""
	@echo "Override Qwen model:"
	@echo "  make models-cuda up-cuda QWEN_MODEL=Qwen/Qwen2.5-VL-7B-Instruct"

backend:
	cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000

frontend:
	cd frontend && npm run dev

check:
	cd backend && PYTHONPYCACHEPREFIX=.pycache_compile .venv/bin/python -m compileall app
	cd frontend && npm exec tsc -- --noEmit
	rm -rf backend/.pycache_compile backend/app/__pycache__ backend/app/api/__pycache__ backend/app/api/routes/__pycache__ backend/app/game/__pycache__ backend/app/ml/__pycache__ backend/app/services/__pycache__

seed-export:
	$(COMPOSE) run --rm -v "$(CURDIR)/backend/app/seed_assets:/app/app/seed_assets" backend python -m app.seed

seed-export-local:
	cd backend && .venv/bin/python -m app.seed

models-cpu:
	$(COMPOSE) build backend
	$(COMPOSE) run --rm -e QWEN_VL_DEVICE=cpu backend python -m app.ml.download_models

models-cuda:
	$(COMPOSE_CUDA) build backend
	$(COMPOSE_CUDA) run --rm backend python -m app.ml.download_models

up-cpu:
	QWEN_DEVICE=cpu $(COMPOSE) up --build -d

up-cuda:
	$(COMPOSE_CUDA) up --build -d

down:
	$(COMPOSE) down

reset:
	$(COMPOSE) down -v

logs:
	$(COMPOSE) logs -f
