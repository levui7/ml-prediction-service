# Структура ML Prediction Service после ЛР 8

## Инфраструктура

Proxmox VE работает в виртуальной машине `VM_Proxmox` на Windows-хосте с Hyper-V. Веб-интерфейс Proxmox доступен по адресу `https://10.44.0.231:8006`. На Windows адаптер `DevOpsLabInternal` использует `10.44.0.1/24` и `172.23.44.1/20`, адаптер `DevOpsLabSwitch` — `192.168.0.207/24`.

| Рабочая ВМ | ID Proxmox | Имя в ОС | Адрес | Роль |
|---|---:|---|---|---|
| ВМ 1 (База данных) | 100 | `db-server` | `172.23.44.101/20` | PostgreSQL 14, кластер `main`, порт `5432` |
| ВМ 2 (Приложение) | 101 | `app-server` | `172.23.44.102/20` | Docker Compose, два микросервиса и мониторинг |

Обе ВМ используют Ubuntu 22.04.5 LTS и шлюз `172.23.44.1`. SSH по ключу доступен пользователю `medvedeva`. ВМ 102 (`tf-vm1-db`) и 103 (`tf-vm2-app`) — учебные копии Terraform. Перед ЛР 8 для ВМ 2 сделан снапшот `before_microservices_lab8`.

## Запрос предсказания

1. Клиент отправляет `POST /predict` на порт `5000` ВМ 2. `prediction-service` загружает `/model/model.pkl`, проверяет 27 признаков модели Titanic и вычисляет класс и вероятность.
2. По внутренней сети Docker Compose `monitoring` он отправляет JSON с полями `input_data`, `prediction` и `model_version` на `http://logger-service:5001/log`. Тайм-аут запроса — 5 секунд.
3. `logger-service` устанавливает SSL-соединение с PostgreSQL на ВМ 1, сохраняет запись в таблице `predictions` базы `ml_predictions` и возвращает HTTP `201` с ID записи. Настройки `DB_*` передаются только `logger-service`, пароль берётся из переменной `DB_PASSWORD`.
4. При сбое логирования `prediction-service` возвращает вычисленное предсказание и увеличивает `ml_logger_errors_total`. Политика `restart: unless-stopped` восстанавливает контейнер после сбоя процесса.

## Сервисы на ВМ 2 (Приложение)

| Сервис | Порт на ВМ 2 | Назначение |
|---|---:|---|
| `prediction-service` | 5000 | `POST /predict`, `GET /health`, `GET /metrics` |
| `logger-service` | 5001 | `POST /log`, `GET /health`, `GET /metrics` |
| `grafana` | 3000 | Дашборд ML Prediction Service — Overview |
| `prometheus` | 9090 | Сбор метрик обоих сервисов и оценка правил |
| `alertmanager` | 9093 | Маршрутизация оповещений |
| `node-exporter` | 9100 | Метрики ВМ 2 |

Prometheus собирает метрики с `prediction-service:5000` и `logger-service:5001`. `LoggerServiceDown` срабатывает после минуты недоступности цели. `LoggerErrors` срабатывает, если число ошибок записи за пять минут выше 3 и условие держится минуту. В Grafana добавлены панели Logger Requests Rate, Logger DB Errors и Prediction Logger Errors. Прежняя панель DB Errors (5m) использует метрику монолита `ml_db_errors_total`; актуальные ошибки записи отображаются в Logger DB Errors.

## Репозиторий и развёртывание

Рабочий клон на ВМ 2 находится в `~/ml-prediction-service`. Папка `C:\Users\user\Desktop\DevOps` на Windows содержит методички, журналы и отчёты.

| Путь | Назначение |
|---|---|
| `app/`, `logger_service/` | Код, зависимости и тесты двух сервисов |
| `data/train_and_test_titanic.csv`, `model/train.py`, `model/model.pkl` | Датасет Titanic, обучение и сохранённая модель |
| `db/init.sql` | Инициализация схемы PostgreSQL |
| `docker/Dockerfile`, `docker/Dockerfile.logger`, `docker/docker-compose.yml` | Сборка образов и конфигурация стека |
| `monitoring/` | Настройки Prometheus, Alertmanager, правила и экспорт Grafana |
| `.github/workflows/ci.yml` | Линтинг, тесты, публикация образов и развёртывание |
| `ansible/app_playbook.yml`, `ansible/inventory.ini` | Развёртывание на ВМ 2 и проверка обоих `/health` |
| `terraform/` | Конфигурация учебных копий ВМ |

GitHub Actions публикует образы `ghcr.io/levui7/ml-prediction-service/prediction-service` и `ghcr.io/levui7/ml-prediction-service/logger-service` с тегами `latest` и `sha-…`. Ansible скачивает эти образы для ВМ 2 и проверяет оба эндпоинта `/health`. Команды запуска и проверки приведены в README.
