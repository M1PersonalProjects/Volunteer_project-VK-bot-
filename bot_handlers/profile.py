from datetime import datetime

from keyboards import (
    get_back_keyboard,
    get_edit_role_keyboard,
    get_finish_editing_keyboard,
    get_main_keyboard,
    get_next_keyboard,
    get_profile_keyboard,
    get_registration_keyboard,
)

from .shared import UserState, db, user_filters, user_states


def _main_menu_for(user):
    return get_main_keyboard(user.get('role') if user else None)


def _format_rating_block(vk_id):
    rating = db.get_volunteer_rating(vk_id)
    if not rating['reviews_count']:
        return 'нет оценок'
    return f'{rating["average_rating"]:.1f}/5 ({rating["reviews_count"]} отзывов)'


def _format_datetime_short(value):
    if not value:
        return 'не указано'
    if hasattr(value, 'strftime'):
        return value.strftime('%d-%m-%Y %H:%M')
    text = str(value)
    return text[:16].replace('T', ' ')


def handle_profile(vk, vk_id):
    user = db.get_user(vk_id)
    if not user:
        return '❌ Сначала зарегистрируйтесь!', get_registration_keyboard()

    age = db.calculate_age(user['birth_date'])
    age_text = f'{age} лет' if age else 'не указан'
    role_name = 'Волонтёр' if db.is_volunteer(user) else 'Нуждающийся'

    message = (
        '👤 ЛИЧНЫЙ КАБИНЕТ\n\n'
        f'Имя: {user["name"]}\n'
        f'🪪 Роль: {role_name}\n'
        f'🎂 Дата рождения: {user["birth_date"] or "не указана"}\n'
        f'📊 Возраст: {age_text}\n'
        f'📱 Телефон: {user["phone"] or "не указан"}\n'
        f'🏙 Город: {user["city"]}\n'
        f'📅 Регистрация: {_format_datetime_short(user["registration_date"])}\n'
    )

    if db.is_volunteer(user):
        message += f'⭐ Рейтинг: {_format_rating_block(vk_id)}\n'

    message += '\nВыберите действие:'
    return message, get_profile_keyboard(user.get('role'))


def handle_volunteer_reviews(vk, vk_id):
    user = db.get_user(vk_id)
    if not user:
        return '❌ Сначала зарегистрируйтесь!', get_registration_keyboard()
    if not db.is_volunteer(user):
        return '❌ Раздел отзывов доступен только волонтёру.', _main_menu_for(user)

    reviews = db.get_volunteer_reviews(vk_id)
    message = f'⭐ ОТЗЫВЫ И РЕЙТИНГ\n\nОбщий рейтинг: {_format_rating_block(vk_id)}\n\n'
    if not reviews:
        message += 'Пока отзывов нет.'
        return message, get_profile_keyboard(user.get('role'))

    for review in reviews[:10]:
        message += (
            f'Заявка #{review["id"]} | {review["category"]}\n'
            f'👤 От: {review["creator_name"]}\n'
            f'⭐ {review["rating"]}/5\n'
            f'💬 {review["review"] or "Без текста"}\n\n'
        )
    return message, get_profile_keyboard(user.get('role'))


def handle_edit_profile(vk, vk_id):
    user = db.get_user(vk_id)
    if not user:
        return '❌ Сначала зарегистрируйтесь!', get_registration_keyboard()

    user_states[vk_id] = {'state': UserState.EDIT_PROFILE_CITY, 'action': 'edit_profile', 'step': 1}
    return (
        '✏️ РЕДАКТИРОВАНИЕ ПРОФИЛЯ\n\n'
        '📍 Шаг 1/4: Введите новый город проживания.\n\n'
        'Или нажмите «⏭ Далее», чтобы пропустить.',
        get_next_keyboard(),
    )


def handle_edit_profile_city(vk, vk_id, text, state):
    if text == '🔙 Назад':
        return handle_back(vk, vk_id)
    if text != '⏭ Далее':
        db.update_user(vk_id, city=text.strip())

    state['state'] = UserState.EDIT_PROFILE_BIRTH_DATE
    state['step'] = 2
    return '🎂 Шаг 2/4: Введите новую дату рождения в формате дд-мм-гггг.', get_next_keyboard()


def handle_donation(vk, vk_id):
    user = db.get_user(vk_id)
    return (
        '💰 ПОЖЕРТВОВАНИЯ\n\n'
        'Позже здесь можно будет подключить приём пожертвований.\n'
        'Сейчас раздел находится в разработке.',
        _main_menu_for(user),
    )


def handle_back(vk, vk_id):
    user_states.pop(vk_id, None)
    user_filters.pop(vk_id, None)
    user = db.get_user(vk_id)
    return '↩️ Возврат в главное меню', _main_menu_for(user)


def handle_rating_input(vk, vk_id, text, state):
    if text == '🔙 Назад':
        user_states.pop(vk_id, None)
        user = db.get_user(vk_id)
        return 'Оценивание отменено.', _main_menu_for(user)

    try:
        rating = int(text)
    except ValueError:
        return '❌ Введите число от 1 до 5.', get_back_keyboard()

    if rating < 1 or rating > 5:
        return '❌ Оценка должна быть от 1 до 5.', get_back_keyboard()

    state['rating'] = rating
    state['state'] = UserState.WAITING_REVIEW
    return '✍️ Напишите отзыв волонтёру.\nЕсли не хотите, отправьте "-"', get_back_keyboard()


def handle_review_input(vk, vk_id, text, state):
    if text == '🔙 Назад':
        review = ''
    else:
        review = '' if text.strip() == '-' else text.strip()

    if 'request_id' in state:
        db.add_rating_review(state['request_id'], state['rating'], review)

    volunteer = db.get_user(state.get('volunteer_id')) if state.get('volunteer_id') else None
    updated_rating = _format_rating_block(state.get('volunteer_id')) if volunteer else 'нет данных'
    user_states.pop(vk_id, None)
    user = db.get_user(vk_id)

    message = (
        '✅ Спасибо за оценку!\n\n'
        f'⭐ Ваша оценка: {state["rating"]}/5\n'
        f'💬 Отзыв: {review or "не оставлен"}\n'
    )
    if volunteer:
        message += f'👤 Волонтёр: {volunteer["name"]}\n⭐ Новый рейтинг волонтёра: {updated_rating}'
    return message, _main_menu_for(user)


def handle_edit_profile_birth_date(vk, vk_id, text, state):
    if text == '🔙 Назад':
        return handle_back(vk, vk_id)

    if text != '⏭ Далее':
        try:
            datetime.strptime(text, '%d-%m-%Y')
            db.update_user(vk_id, birth_date=text)
        except ValueError:
            return '❌ Неверный формат даты. Используйте дд-мм-гггг.', get_next_keyboard()

    state['state'] = UserState.EDIT_PROFILE_ROLE
    state['step'] = 3
    current_role = 'Волонтёр' if db.is_volunteer(db.get_user(vk_id)) else 'Нуждающийся'
    return (
        '🪪 Шаг 3/4: Выберите новую роль.\n\n'
        f'Текущая роль: {current_role}\n'
        'Или нажмите «⏭ Далее», чтобы оставить без изменений.',
        get_edit_role_keyboard(),
    )


def handle_edit_profile_role(vk, vk_id, text, state):
    if text == '🔙 Назад':
        return handle_back(vk, vk_id)

    role_map = {
        '🤝 Волонтёр': db.ROLE_VOLUNTEER,
        '🆘 Нуждающийся': db.ROLE_NEEDY,
    }
    selected_role = role_map.get(text)
    if selected_role:
        db.update_user(vk_id, role=selected_role)

    if text == '⏭ Далее' or selected_role:
        state['state'] = UserState.EDIT_PROFILE_PHONE
        state['step'] = 4
        return '📱 Шаг 4/4: Введите новый номер телефона.', get_finish_editing_keyboard()

    return '❌ Выберите роль кнопкой ниже или нажмите «⏭ Далее».', get_edit_role_keyboard()


def handle_edit_profile_phone(vk, vk_id, text, state):
    user = db.get_user(vk_id)
    if text == '🔙 Назад':
        return handle_back(vk, vk_id)
    if text == '✅ Завершить редактирование':
        user_states.pop(vk_id, None)
        return '✅ Редактирование завершено!', _main_menu_for(user)

    db.update_user(vk_id, phone=text.strip())
    user_states.pop(vk_id, None)
    return f'✅ Телефон обновлён: {text.strip()}', _main_menu_for(user)


def handle_next_in_editing(vk, vk_id):
    state = user_states.get(vk_id, {})
    if state.get('action') != 'edit_profile':
        return handle_back(vk, vk_id)

    current_step = state.get('step', 1)
    if current_step == 1:
        state['state'] = UserState.EDIT_PROFILE_BIRTH_DATE
        state['step'] = 2
        return '🎂 Шаг 2/4: Введите новую дату рождения в формате дд-мм-гггг.', get_next_keyboard()
    if current_step == 2:
        state['state'] = UserState.EDIT_PROFILE_ROLE
        state['step'] = 3
        current_role = 'Волонтёр' if db.is_volunteer(db.get_user(vk_id)) else 'Нуждающийся'
        return (
            '🪪 Шаг 3/4: Выберите новую роль.\n\n'
            f'Текущая роль: {current_role}\n'
            'Или нажмите «⏭ Далее», чтобы оставить без изменений.',
            get_edit_role_keyboard(),
        )
    if current_step == 3:
        state['state'] = UserState.EDIT_PROFILE_PHONE
        state['step'] = 4
        return '📱 Шаг 4/4: Введите новый номер телефона.', get_finish_editing_keyboard()
    return handle_back(vk, vk_id)


def handle_finish_editing(vk, vk_id):
    user_states.pop(vk_id, None)
    user = db.get_user(vk_id)
    return '✅ Редактирование завершено!', _main_menu_for(user)
