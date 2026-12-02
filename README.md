# Shop for Pets — Backend

Django REST API для інтернет-магазину товарів для домашніх тварин.

## Технології

| Технологія | Призначення |
|---|---|
| Python 3.12 | Мова програмування |
| Django 5.0 | Web-фреймворк |
| Django REST Framework | REST API |
| SimpleJWT | JWT-автентифікація |
| drf-spectacular | Swagger / OpenAPI документація |
| django-filter | Фільтрація запитів |
| django-cors-headers | CORS для фронтенду |
| Pillow | Обробка зображень (генерація мініатюр) |
| SQLite | База даних (розробка) |

## Структура

```
api/
├── models.py              # Моделі: CustomUser, Product, Cart, FavouriteProduct, Pet, тощо
├── serializers/            # DRF серіалізатори
│   ├── cart.py
│   ├── favourite_product.py
│   ├── filter.py
│   ├── pet.py
│   ├── product.py
│   └── user.py
├── views/                  # ViewSets
│   ├── cart.py
│   ├── favourite_product.py
│   ├── filter.py
│   ├── pet.py
│   ├── product.py
│   └── user.py
├── urls.py                 # API маршрути
├── admin.py                # Django Admin
└── permissions.py          # Кастомні дозволи

config/                     # Налаштування Django (settings, urls, wsgi)
documentation/              # drf-spectacular схеми для Swagger
parser/                     # Парсер/сідер для наповнення БД товарами
```

## API ендпоінти

### Автентифікація

| Метод | URL | Опис |
|---|---|---|
| `POST` | `/api/accounts/login/` | Отримати JWT токен |
| `POST` | `/api/accounts/refresh/` | Оновити токен |

### Користувачі

| Метод | URL | Опис |
|---|---|---|
| `GET / POST` | `/api/users/` | Список / реєстрація |
| `GET` | `/api/users/me/` | Поточний користувач |
| `GET / PATCH / DELETE` | `/api/users/<id>/` | Деталі / оновлення / видалення |

### Продукти

| Метод | URL | Опис |
|---|---|---|
| `GET / POST` | `/api/products/` | Каталог (з фільтрами та пошуком) |
| `GET / PATCH / DELETE` | `/api/products/<id>` | Деталі товару |
| `POST` | `/api/products/<id>/images/` | Додати зображення |
| `PATCH / DELETE` | `/api/products/<id>/images/<image_id>/` | Оновити / видалити зображення |

### Кошик

| Метод | URL | Опис |
|---|---|---|
| `GET / POST` | `/api/cart/` | Список / додати товар |
| `GET / PATCH / DELETE` | `/api/cart/<product_id>` | Деталі / кількість / видалити |

### Обрані товари

| Метод | URL | Опис |
|---|---|---|
| `GET / POST` | `/api/favourites/` | Список / додати |
| `GET / DELETE` | `/api/favourites/<product_id>` | Деталі / видалити |

### Домашні тварини

| Метод | URL | Опис |
|---|---|---|
| `GET / POST` | `/api/pets/` | Список / створити |
| `GET / PUT / PATCH / DELETE` | `/api/pets/<id>/` | Деталі / оновити / видалити |

### Довідники

| Метод | URL | Опис |
|---|---|---|
| `GET` | `/api/species/` | Список видів тварин |
| `GET` | `/api/categories/` | Список категорій |
| `GET` | `/api/brands/` | Список брендів |

## Встановлення

```bash
# Створити віртуальне середовище
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

# Встановити залежності
pip install -r requirements.txt

# Налаштувати змінні оточення
cp .env.example .env
```

## Змінні оточення (.env)

| Змінна | Опис | Приклад |
|---|---|---|
| `SECRET_KEY` | Django secret key | `your-secret-key` |
| `DEBUG` | Режим налагодження | `True` |
| `ALLOWED_HOSTS` | Дозволені хости | `localhost,127.0.0.1` |
| `CORS_ALLOWED_ORIGINS` | CORS дозволені адреси | `http://localhost:3000` |
| `CHANNEL3_API_KEY` | Channel3 API ключ для парсера | `sk_...` |
| `PARSER_KEY` | Legacy Channel3 API ключ (залишається для зворотної сумісності) | `sk_...` |
| `CHANNEL3_API_URL` | Base URL Channel3 API | `https://api.trychannel3.com` |

## Pipeline продуктів (Channel3 → Django)

Пайплайн збірки каталогу:

```
parser/
├── config.py       # конфігурація та визначення пошукових запитів
├── client.py       # ініціалізація Channel3 клієнта та обробка помилок
├── collector.py    # запити до API, пагінація, rate-limit, retries
├── normalizer.py   # нормалізація даних SDK у стабільну схему
├── validator.py    # валідація та фільтрація товарів
├── deduplicator.py # детерміновація дублікатів
├── exporter.py     # експорт JSON-буфера
└── main.py         # оркестрація (collect → normalize → validate → dedupe → export)
```

### Збір даних

```bash
# Збір даних (залежить від доступності API ключа)
python -m parser.main --limit 10
```

### Експорт

- `parser/raw_buffer.json` — сири дані, що отрималися з API (застосовно пагінацію).
- `parser/products_buffer.json` — нормалізований, валідований і дедуплікований JSON-буфер із товарами, готовий до імпорту в Django.

### Імпорт в Django

```bash
python manage.py seed_channel3_products --limit 10
python manage.py seed_channel3_products --skip-images
```

Команда idempotent: продукт з `channel3_id` оновлюється, а нові створюються. Зображення імпортуються лише для нових товарів.

### Тестування

```bash
python manage.py test parser
```


## Запуск

```bash
# Застосувати міграції
python manage.py migrate

# Запустити dev-сервер
python manage.py runserver
```

- Сервер: `http://localhost:8000/`
- Swagger: `http://localhost:8000/v1/docs/`
- Admin: `http://localhost:8000/admin/`
