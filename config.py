# Конфигурация бота
import os
from dotenv import load_dotenv

# Загружаем переменные окружения из .env
load_dotenv()

VK_TOKEN = os.getenv('VK_TOKEN')
DB_NAME = os.getenv('DB_NAME', 'help_VK_bot_db')
DB_USER = os.getenv('DB_USER', 'postgres')
DB_PASSWORD = os.getenv('DB_PASSWORD', '1235789Cg')
DB_HOST = os.getenv('DB_HOST', 'localhost')
DB_PORT = int(os.getenv('DB_PORT', '5432'))

# Категории помощи
CATEGORIES = {
    "1": "Продуктовая помощь",
    "2": "Медицинская помощь",
    "3": "Бытовая помощь",
    "4": "Социальное сопровождение",
    "5": "Транспортная помощь",
    "6": "Юридическая помощь",
    "7": "Информационная помощь"
}

# Примеры описаний для каждой категории
CATEGORY_EXAMPLES = {
    "1": "Нужно купить продукты и лекарства",
    "2": "Нужно сходить в поликлинику за рецептом",
    "3": "Нужна помощь с уборкой квартиры",
    "4": "Нужно сопроводить в социальные службы",
    "5": "Нужно отвезти в больницу",
    "6": "Нужна консультация по правовым вопросам",
    "7": "Нужно помочь настроить телефон/компьютер"
}

# Статусы заявок
STATUS_ACTIVE = "active"  # Активная
STATUS_IN_WORK = "in_work"  # В работе
STATUS_COMPLETED = "completed"  # Завершена
STATUS_URGENT = "urgent"  # Срочная
