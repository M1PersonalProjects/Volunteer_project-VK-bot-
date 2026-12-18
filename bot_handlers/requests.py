import time

from config import CATEGORIES, CATEGORY_EXAMPLES

from keyboards import (
    get_back_keyboard,
    get_categories_filter_keyboard,
    get_categories_keyboard,
    get_cities_input_keyboard,
    get_main_keyboard,
    get_my_requests_filter_keyboard,
    get_registration_keyboard,
    get_requests_filter_keyboard,
    get_urgent_keyboard,
    get_volunteer_response_keyboard,
)

from .shared import FilterState, UserState, db, ensure_user_filters, get_default_filters, user_filters, user_states


def _main_menu_for(user):
    return get_main_keyboard(user.get('role') if user else None)


def _require_volunteer(vk_id):
    user = db.get_user(vk_id)
    if not user:
        return None, ('❌ Сначала зарегистрируйтесь!', get_registration_keyboard())
    if not db.is_volunteer(user):
        return user, ('❌ Лента заявок доступна только роли «Волонтёр».', _main_menu_for(user))
    return user, None


def _require_needy(vk_id):
    user = db.get_user(vk_id)
    if not user:
        return None, ('❌ Сначала зарегистрируйтесь!', get_registration_keyboard())
    if not db.is_needy(user):
        return user, ('❌ Управлять закрытием заявок может только «Нуждающийся».', _main_menu_for(user))
    return user, None


def _format_rating_short(vk_id):
    if not vk_id:
        return ''
    rating = db.get_volunteer_rating(vk_id)
    if not rating['reviews_count']:
        return ' | рейтинг: нет оценок'
    return f' | рейтинг: {rating["average_rating"]:.1f}/5 ({rating["reviews_count"]})'


def _format_datetime_short(value):
    if not value:
        return 'не указано'
    if hasattr(value, 'strftime'):
        return value.strftime('%d-%m-%Y %H:%M')
    text = str(value)
    return text[:16].replace('T', ' ')


def _split_user_cities(city_value):
    if not city_value:
        return []
    return [item.strip().lower() for item in str(city_value).split(',') if item.strip()]


def _city_matches(user_city_value, request_city):
    volunteer_cities = _split_user_cities(user_city_value)
    request_city_lower = str(request_city).strip().lower()
    return any(city in request_city_lower or request_city_lower in city for city in volunteer_cities)


def notify_volunteers_about_new_request(vk, request_id):
    request = db.get_request_by_id(request_id)
    if not request or not vk:
        return

    category_name = CATEGORIES.get(request['category'], request['category'])
    message = (
        '🔔 Новая заявка в вашем городе!\n\n'
        f'📋 ID: {request["id"]}\n'
        f'📂 Категория: {category_name}\n'
        f'📝 {request["description"]}\n'
        f'🏙 {request["city"]}\n'
        f'👤 {request["creator_name"]}\n'
        f'🕐 {_format_datetime_short(request["created_at"])}'
    )

    for volunteer in db.get_volunteers():
        if volunteer['vk_id'] == request['creator_id']:
            continue
        if not _city_matches(volunteer.get('city'), request['city']):
            continue
        try:
            vk.messages.send(
                user_id=volunteer['vk_id'],
                message=message,
                keyboard=get_main_keyboard('volunteer'),
                random_id=int(time.time() * 1000),
            )
        except Exception:
            pass


def handle_need_help(vk, vk_id):
    user = db.get_user(vk_id)
    if not user:
        return '❌ Сначала зарегистрируйтесь!', get_registration_keyboard()
    if not db.is_needy(user):
        return '❌ Только роль «Нуждающийся» может создавать заявки.', _main_menu_for(user)

    user_states[vk_id] = {'state': UserState.CREATING_REQUEST_CATEGORY, 'name': user['name']}
    return '📝 СОЗДАНИЕ ЗАЯВКИ\n\nВыберите категорию помощи:', get_categories_keyboard()


def handle_category_selection(vk, vk_id, text, state):
    for key, value in CATEGORIES.items():
        if text == f'{key}. {value}':
            state['category'] = key
            state['category_name'] = value
            state['state'] = UserState.CREATING_REQUEST_DESCRIPTION
            example = CATEGORY_EXAMPLES.get(key, 'Опишите вашу ситуацию')
            return (
                '📝 Опишите кратко ситуацию\n'
                '(не более 150 символов)\n\n'
                f'Пример: {example}',
                get_back_keyboard(),
            )
    return '❌ Выберите категорию из списка.', get_categories_keyboard()


def handle_request_description(vk, vk_id, text, state):
    if len(text) > 150:
        return '❌ Описание слишком длинное. Максимум 150 символов.', get_back_keyboard()

    state['description'] = text
    state['state'] = UserState.CREATING_REQUEST_CITY
    return '🏙 Введите город\n(например: Москва, Нижний Новгород)', get_back_keyboard()


def handle_request_city(vk, vk_id, text, state):
    state['city'] = text.strip()
    state['state'] = UserState.CREATING_REQUEST_URGENT
    return '❓ Ваша заявка является срочной?', get_urgent_keyboard()


def handle_urgent_request_choice(vk, vk_id, text, state):
    user = db.get_user(vk_id)
    if not user:
        user_states.pop(vk_id, None)
        return '❌ Сначала зарегистрируйтесь!', get_registration_keyboard()
    if not db.is_needy(user):
        user_states.pop(vk_id, None)
        return '❌ Только роль «Нуждающийся» может создавать заявки.', _main_menu_for(user)

    is_urgent = 1 if text == '✅ Да, срочно!' else 0
    request_id = db.create_request(vk_id, state['category'], state['description'], state['city'], is_urgent)
    notify_volunteers_about_new_request(vk, request_id)
    user_states.pop(vk_id, None)

    urgent_text = '🔥 Срочная' if is_urgent else '⏳ Обычная'
    message = (
        '✅ Заявка создана!\n\n'
        f'📋 ID: {request_id}\n'
        f'📂 Категория: {state["category_name"]}\n'
        f'📝 Описание: {state["description"]}\n'
        f'🏙 Город: {state["city"]}\n'
        f'🚨 Статус: {urgent_text}\n\n'
        'Теперь волонтёры могут откликнуться.'
    )
    return message, _main_menu_for(user)


def handle_requests_menu(vk, vk_id):
    user, error = _require_volunteer(vk_id)
    if error:
        return error

    current_filters = ensure_user_filters(vk_id)
    active_filters = []
    if current_filters.get('city'):
        active_filters.append(f'📍 Город: {", ".join(current_filters["city"])}')
    if current_filters.get('category'):
        active_filters.append(f'📂 Категория: {CATEGORIES.get(current_filters["category"], "Неизвестно")}')
    if current_filters.get('urgent_only'):
        active_filters.append('🔥 Только срочные')

    message = '📝 ЗАЯВКИ\n\n'
    if active_filters:
        message += '🔎 Активные фильтры:\n' + '\n'.join(active_filters) + '\n\n'
    else:
        message += '⚙️ Фильтры не применены.\n\n'
    message += 'Выберите действие для фильтрации:'
    return message, get_requests_filter_keyboard(show_response_button=False)


def handle_city_filter(vk, vk_id):
    user, error = _require_volunteer(vk_id)
    if error:
        return error

    ensure_user_filters(vk_id)['state'] = FilterState.CITY_INPUT
    return (
        '📍 ФИЛЬТР ПО ГОРОДАМ\n\n'
        'Введите город или несколько городов через запятую:\n'
        'Например: Москва, Нижний Новгород',
        get_cities_input_keyboard(),
    )


def handle_city_input_filter(vk, vk_id, text, state):
    user, error = _require_volunteer(vk_id)
    if error:
        return error

    if text == '❌ Отмена':
        ensure_user_filters(vk_id)['state'] = FilterState.NONE
        return handle_requests_menu(vk, vk_id)

    cities = [city.strip() for city in text.split(',') if city.strip()]
    current_filters = ensure_user_filters(vk_id)
    current_filters['city'] = cities
    current_filters['state'] = FilterState.NONE

    requests = get_filtered_requests(vk_id)
    if not requests:
        return '📭 По выбранным городам заявок пока нет.', get_requests_filter_keyboard(show_response_button=False)
    return format_requests_list(requests), get_requests_filter_keyboard(show_response_button=True)


def handle_category_filter(vk, vk_id):
    user, error = _require_volunteer(vk_id)
    if error:
        return error

    ensure_user_filters(vk_id)['state'] = FilterState.CATEGORY_SELECT
    return '📂 ВЫБЕРИТЕ КАТЕГОРИЮ\n\nИли нажмите «Сбросить фильтр».', get_categories_filter_keyboard()


def handle_category_selection_filter(vk, vk_id, text):
    user, error = _require_volunteer(vk_id)
    if error:
        return error

    if text == '❌ Сбросить фильтр':
        current_filters = ensure_user_filters(vk_id)
        current_filters['category'] = None
        current_filters['state'] = FilterState.NONE
        return handle_requests_menu(vk, vk_id)

    for key, value in CATEGORIES.items():
        if text == f'{key}. {value}':
            current_filters = ensure_user_filters(vk_id)
            current_filters['category'] = key
            current_filters['state'] = FilterState.NONE
            requests = get_filtered_requests(vk_id)
            if not requests:
                return f'📭 В категории «{value}» заявок пока нет.', get_requests_filter_keyboard(show_response_button=False)
            return format_requests_list(requests), get_requests_filter_keyboard(show_response_button=True)

    return '❌ Выберите категорию из списка.', get_categories_filter_keyboard()


def handle_urgent_filter(vk, vk_id):
    user, error = _require_volunteer(vk_id)
    if error:
        return error

    current_filters = ensure_user_filters(vk_id)
    current_filters['urgent_only'] = not current_filters.get('urgent_only', False)
    current_filters['state'] = FilterState.NONE
    requests = get_filtered_requests(vk_id)

    if not requests:
        return '📭 Срочных заявок пока нет.', get_requests_filter_keyboard(show_response_button=False)
    return format_requests_list(requests), get_requests_filter_keyboard(show_response_button=True)


def handle_show_all_requests(vk, vk_id):
    user, error = _require_volunteer(vk_id)
    if error:
        return error

    user_filters[vk_id] = get_default_filters()
    requests = get_filtered_requests(vk_id)
    if not requests:
        return '📭 Заявок пока нет.', get_requests_filter_keyboard(show_response_button=False)
    return format_requests_list(requests), get_requests_filter_keyboard(show_response_button=True)


def get_filtered_requests(vk_id):
    filters = user_filters.get(vk_id, {})
    db_filters = {}
    if filters.get('city'):
        db_filters['city'] = filters['city']
    if filters.get('category'):
        db_filters['category'] = filters['category']
    if filters.get('urgent_only'):
        db_filters['is_urgent'] = 1
    return db.get_requests(db_filters if db_filters else None)


def format_requests_list(requests):
    if not requests:
        return '📭 Заявок не найдено.'

    message = f'📋 НАЙДЕНО ЗАЯВОК: {len(requests)}\n\n'
    for req in requests[:10]:
        urgent_mark = '🔥 ' if req['is_urgent'] else ''
        status_emoji = {'active': '🟢', 'in_work': '🔄', 'completed': '✅'}.get(req['status'], '⚪')
        message += (
            f'{urgent_mark}{status_emoji} ID: {req["id"]}\n'
            f'📂 {CATEGORIES.get(req["category"], "Неизвестно")}\n'
            f'📝 {req["description"]}\n'
            f'🏙 {req["city"]}\n'
            f'👤 {req["creator_name"]}\n'
            f'🕐 {_format_datetime_short(req["created_at"])}\n\n'
        )

    if len(requests) > 10:
        message += f'... и ещё {len(requests) - 10} заявок\n'
    return message


def _format_history_request(req):
    urgent_mark = '🔥 ' if req['is_urgent'] else ''
    status_emoji = {'active': '🟢', 'in_work': '🔄', 'completed': '✅'}.get(req['status'], '⚪')
    category_name = CATEGORIES.get(req['category'], req['category'])
    message = (
        f'{urgent_mark}{status_emoji} ID: {req["id"]}\n'
        f'📂 {category_name}\n'
        f'📝 {req["description"]}\n'
        f'🏙 {req["city"]}\n'
        f'🕐 {_format_datetime_short(req["created_at"])}\n'
    )
    if req.get('volunteer_id') and req.get('volunteer_name'):
        message += f'🤝 Волонтёр: {req["volunteer_name"]}{_format_rating_short(req["volunteer_id"])}\n'
    if req.get('rating'):
        message += f'⭐ Оценка: {req["rating"]}/5\n'
    if req.get('review'):
        message += f'💬 Отзыв: {req["review"]}\n'
    return message


def handle_my_requests(vk, vk_id):
    user = db.get_user(vk_id)
    if not user:
        return '❌ Сначала зарегистрируйтесь!', get_registration_keyboard()
    return '📚 ИСТОРИЯ\n\nВыберите фильтр:', get_my_requests_filter_keyboard(user.get('role'))


def handle_my_requests_filter(vk, vk_id, text):
    user = db.get_user(vk_id)
    if not user:
        return '❌ Сначала зарегистрируйтесь!', get_registration_keyboard()

    valid_filters = {'✅ Выполненные', '🕓 Невыполненные', '🔄 В работе'}
    if text not in valid_filters:
        return '❌ Выберите фильтр из списка.', get_my_requests_filter_keyboard(user.get('role'))

    all_requests = db.get_user_requests(vk_id, None, user.get('role'))
    if text == '✅ Выполненные':
        requests = [req for req in all_requests if req['status'] == 'completed']
    elif text == '🔄 В работе':
        requests = [req for req in all_requests if req['status'] == 'in_work']
    else:
        requests = [req for req in all_requests if req['status'] != 'completed']

    show_close = db.is_needy(user) and bool(requests) and text != '✅ Выполненные'
    keyboard = get_my_requests_filter_keyboard(user.get('role'), show_close_button=show_close)
    if not requests:
        return '📭 По выбранному фильтру заявок пока нет.', keyboard

    message = f'📚 ИСТОРИЯ: {text}\n\n' + '\n'.join(_format_history_request(req) for req in requests)
    return message, keyboard


def handle_close_request_menu(vk, vk_id):
    user, error = _require_needy(vk_id)
    if error:
        return error

    user_states[vk_id] = {'state': UserState.WAITING_CLOSE_REQUEST_ID}
    return 'Какую заявку хотите закрыть? Введите ID заявки, например: 1', get_back_keyboard()


def handle_close_request_id_input(vk, vk_id, text, state):
    user, error = _require_needy(vk_id)
    if error:
        return error

    if text == '🔙 Назад':
        user_states.pop(vk_id, None)
        return 'Закрытие заявки отменено.', get_my_requests_filter_keyboard(user.get('role'))

    try:
        request_id = int(text)
    except ValueError:
        return '❌ Введите числовой ID заявки.', get_back_keyboard()

    request = db.get_request_by_id(request_id)
    if not request or request['creator_id'] != vk_id:
        return '❌ Заявка не найдена или не принадлежит вам.', get_back_keyboard()

    if request['status'] == 'active' and not request.get('volunteer_id'):
        db.delete_request(request_id)
        user_states.pop(vk_id, None)
        return '✅ Заявка удалена. Так как её никто не взял в работу, она не сохранена в истории.', _main_menu_for(user)

    if request['status'] == 'completed' and request.get('rating') is not None:
        user_states.pop(vk_id, None)
        return 'ℹ️ Эта заявка уже закрыта и оценена.', _main_menu_for(user)

    if not request.get('volunteer_id'):
        db.update_request_status(request_id, 'completed')
        user_states.pop(vk_id, None)
        return '✅ Заявка закрыта.', _main_menu_for(user)

    state['request_id'] = request_id
    state['volunteer_id'] = request['volunteer_id']
    state['state'] = UserState.WAITING_RATING
    volunteer_name = request.get('volunteer_name') or 'Волонтёр'
    return (
        f'Оцените работу волонтёра {volunteer_name}.\n'
        'Введите число от 1 до 5.',
        get_back_keyboard(),
    )


def format_single_request(req, vk_id):
    urgent_mark = '🔥 ' if req['is_urgent'] else ''
    status_emoji = {'active': '🟢', 'in_work': '🔄', 'completed': '✅'}.get(req['status'], '⚪')
    return (
        f'{urgent_mark}{status_emoji} ID: {req["id"]}\n'
        f'📂 {CATEGORIES.get(req["category"], "Неизвестно")}\n'
        f'📝 {req["description"]}\n'
        f'🏙 {req["city"]}\n'
        f'👤 {req["creator_name"]}\n'
        f'🕐 {_format_datetime_short(req["created_at"])}'
    )
