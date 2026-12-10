# ML Prediction Service

Учебный проект по дисциплине «DevOps-инженерия». После ЛР 8 приложение состоит из двух Flask-сервисов в общей сети Docker Compose `monitoring`.

| Сервис | Адрес | Назначение |
|---|---|---|
| `prediction-service` | `172.23.44.102:5000` | Принимает `POST /predict` с 27 признаками Titanic и возвращает класс и вероятность |
| `logger-service` | `172.23.44.102:5001` | Принимает `POST /log` и записывает предсказание в PostgreSQL |
| PostgreSQL | `172.23.44.101:5432` | Хранит записи в `ml_predictions.predictions` |

`prediction-service` вызывает `http://logger-service:5001/log` по внутренней сети Compose. При сбое логирования он продолжает возвращать предсказания и увеличивает `ml_logger_errors_total`. Подробности инфраструктуры приведены в [описании проекта](docs/structure.md).

## Запуск на ВМ 2 (Приложение)

Для запуска опубликованных образов нужен доступ к GHCR. Укажи пароль PostgreSQL в локальном `docker/.env` как `DB_PASSWORD` или передай через одноимённую переменную окружения.

```bash
cd ~/ml-prediction-service
docker-compose --env-file docker/.env -f docker/docker-compose.yml pull
docker-compose --env-file docker/.env -f docker/docker-compose.yml up -d --no-build --remove-orphans
docker-compose --env-file docker/.env -f docker/docker-compose.yml ps
```

Развёртывание через Ansible с ВМ 2, если локальная копия уже содержит нужную версию проекта:

```bash
PYTHONNOUSERSITE=1 ansible-playbook -K \
  -i ansible/inventory.ini ansible/app_playbook.yml \
  --limit 172.23.44.102 -e app_update_repository=false
```

На запрос `BECOME password:` введи пароль `sudo`.

## Проверка

```bash
curl -fsS http://localhost:5000/health
curl -fsS http://localhost:5001/health
curl -fsS http://localhost:5000/predict \
  -H 'Content-Type: application/json' \
  --data '{"features":[1,22,7.25,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,3,0,0,2,0,0]}'
docker logs --tail 20 logger-service
```

Запрос возвращает JSON с полями `class` и `probability`. Успешная запись видна в журнале `logger-service` как `POST /log` со статусом `201`.

## Мониторинг и CI/CD

- [Prometheus Targets](http://172.23.44.102:9090/targets) показывает доступность обеих целей сбора метрик.
- [Grafana](http://172.23.44.102:3000/d/ml-prediction-overview/ml-prediction-service-overview) отображает метрики предсказаний, запросы к logger-service и ошибки записи. Экспорт дашборда хранится в `monitoring/grafana-dashboard.json`.
- [GitHub Actions](https://github.com/levui7/ml-prediction-service/actions) выполняет линтинг и тесты обоих сервисов. При push в `main` workflow собирает их образы, публикует в [GHCR](https://github.com/levui7?tab=packages) и развёртывает стек на ВМ 2.
