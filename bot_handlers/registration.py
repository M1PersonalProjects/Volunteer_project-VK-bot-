from datetime import datetime

from vk_api.keyboard import VkKeyboard, VkKeyboardColor

from keyboards import (
    get_back_keyboard,
    get_main_keyboard,
    get_registration_keyboard,
    get_role_selection_keyboard,
)

from .shared import UserState, db, user_states


ROLE_LABELS = {
    db.ROLE_VOLUNTEER: 'Волонтёр',
    db.ROLE_NEEDY: 'Нуждающийся',
}


def handle_start(vk, vk_id, user_name):
    user = db.get_user(vk_id)
    if not user:
        message = (
            f"👋 Привет, {user_name}!\n\n"
            "🤝 Добро пожаловать в бот взаимопомощи!\n\n"
            "После регистрации вы выбираете одну роль:\n"
            "• Волонтёр: просматривает заявки и откликается на них\n"
            "• Нуждающийся: создаёт заявки на помощь\n\n"
            "⚠️ Для полного доступа необходимо зарегистрироваться"
        )
        return message, get_registration_keyboard()

    message = (
        f"👋 С возвращением, {user['name']}!\n\n"
        f"Ваша роль: {ROLE_LABELS.get(user.get('role'), 'Не указана')}\n"
        "Выберите действие:"
    )
    return message, get_main_keyboard(user.get('role'))


def start_registration(vk, vk_id, user_name):
    user_states[vk_id] = {
        'state': UserState.WAITING_ROLE,
        'name': user_name,
    }
    message = (
        "📝 **РЕГИСТРАЦИЯ**\n\n"
        "1️⃣ Выберите роль:\n"
        "🤝 Волонтёр — может откликаться на заявки и смотреть свои заявки в работе/историю\n"
        "🆘 Нуждающийся — может только создавать заявки на помощь"
    )
    return message, get_role_selection_keyboard()


def handle_role_input(vk, vk_id, text, state):
    role_map = {
        '🤝 Волонтёр': db.ROLE_VOLUNTEER,
        '🆘 Нуждающийся': db.ROLE_NEEDY,
    }
    role = role_map.get(text)
    if not role:
        return "❌ Выберите роль кнопкой ниже.", get_role_selection_keyboard()

    state['role'] = role
    state['state'] = UserState.WAITING_BIRTH_DATE
    role_name = ROLE_LABELS[role]
    message = (
        "2️⃣ Введите вашу дату рождения в формате дд-мм-гггг\n"
        "Пример: 15-05-1995\n\n"
        f"Выбранная роль: {role_name}"
    )
    return message, get_back_keyboard()


def handle_birth_date_input(vk, vk_id, text, state):
    try:
        if len(text) != 10 or text[2] != '-' or text[5] != '-':
            return "❌ Введите дату в формате дд-мм-гггг, например 15-05-1995.", get_back_keyboard()

        day, month, year = text.split('-')
        if not (day.isdigit() and month.isdigit() and year.isdigit()):
            return "❌ Дата должна содержать только цифры и дефисы.", get_back_keyboard()

        if len(year) != 4:
            return "❌ Год должен быть в формате гггг, например 1995.", get_back_keyboard()

        datetime.strptime(text, "%d-%m-%Y")
        state['birth_date'] = text
        state['state'] = UserState.WAITING_PHONE

        message = (
            "3️⃣ Введите номер телефона (необязательно)\n"
            "Например: 89362347613\n\n"
            "Если не хотите делиться, нажмите кнопку ниже"
        )
        keyboard = VkKeyboard(one_time=False)
        keyboard.add_button('🔒 Не делиться контактами', color=VkKeyboardColor.SECONDARY)
        keyboard.add_line()
        keyboard.add_button('🔙 Назад', color=VkKeyboardColor.NEGATIVE)
        return message, keyboard.get_keyboard()
    except ValueError:
        return "❌ Неверная дата. Используйте формат дд-мм-гггг.", get_back_keyboard()


def handle_phone_input(vk, vk_id, text, state):
    phone = None if text == '🔒 Не делиться контактами' else text
    state['phone'] = phone
    state['state'] = UserState.WAITING_CITY

    message = (
        "4️⃣ Введите город проживания\n"
        "Можно указать несколько через запятую.\n"
        "Например: Москва, Нижний Новгород"
    )
    return message, get_back_keyboard()


def handle_city_input(vk, vk_id, text, state):
    city = text.strip()
    user_name = state.get('name', 'Пользователь')
    role = state.get('role', db.ROLE_NEEDY)
    created = db.add_user(vk_id, user_name, state['birth_date'], state['phone'], city, role)
    user_states.pop(vk_id, None)

    if not created:
        existing_user = db.get_user(vk_id)
        if existing_user:
            return (
                "⚠️ Профиль уже существует.\n\n"
                "Открываю главное меню с текущими данными."
            ), get_main_keyboard(existing_user.get('role'))
        return "❌ Не удалось завершить регистрацию. Попробуйте ещё раз.", get_registration_keyboard()

    age = db.calculate_age(state['birth_date'])
    age_text = f"{age} лет" if age else "не указан"
    role_name = ROLE_LABELS[role]
    final_hint = (
        "Теперь вы можете просматривать заявки и откликаться на них."
        if role == db.ROLE_VOLUNTEER
        else "Теперь вы можете создавать заявки на помощь."
    )
    message = (
        "✅ **Регистрация завершена!**\n\n"
        f"👤 Имя: {user_name}\n"
        f"🪪 Роль: {role_name}\n"
        f"🎂 Дата рождения: {state['birth_date']}\n"
        f"📊 Возраст: {age_text}\n"
        f"📱 Телефон: {state['phone'] or 'не указан'}\n"
        f"🏙 Город: {city}\n\n"
        f"{final_hint}"
    )
    return message, get_main_keyboard(role)
