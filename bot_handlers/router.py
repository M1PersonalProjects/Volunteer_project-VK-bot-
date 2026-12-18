from keyboards import get_registration_keyboard, get_requests_filter_keyboard

from .profile import (
    handle_back,
    handle_donation,
    handle_edit_profile,
    handle_edit_profile_birth_date,
    handle_edit_profile_city,
    handle_edit_profile_phone,
    handle_edit_profile_role,
    handle_finish_editing,
    handle_next_in_editing,
    handle_profile,
    handle_rating_input,
    handle_review_input,
    handle_volunteer_reviews,
)
from .registration import (
    handle_birth_date_input,
    handle_city_input,
    handle_phone_input,
    handle_role_input,
    handle_start,
    start_registration,
)
from .requests import (
    get_filtered_requests,
    handle_category_filter,
    handle_category_selection,
    handle_category_selection_filter,
    handle_city_filter,
    handle_city_input_filter,
    handle_close_request_id_input,
    handle_close_request_menu,
    handle_my_requests,
    handle_my_requests_filter,
    handle_need_help,
    handle_request_city,
    handle_request_description,
    handle_requests_menu,
    handle_show_all_requests,
    handle_urgent_filter,
    handle_urgent_request_choice,
)
from .responses import (
    handle_confirm_response,
    handle_confirm_response_id_input,
    handle_confirm_response_menu,
    handle_pending_responses,
    handle_response_button,
    handle_response_comment_input,
    handle_response_confirmation,
    handle_response_menu,
    handle_response_request_id_input,
    handle_response_to_request,
)
from .shared import FilterState, UserState, db, get_default_filters, make_response, user_filters, user_states


def build_requests_feed_response(vk_id, urgent_only=False):
    user = db.get_user(vk_id)
    if not user:
        return make_response('❌ Сначала зарегистрируйтесь!', get_registration_keyboard())
    if not db.is_volunteer(user):
        message, keyboard = handle_requests_menu(None, vk_id)
        return make_response(message, keyboard)

    filters = get_default_filters()
    filters['urgent_only'] = urgent_only
    user_filters[vk_id] = filters

    requests = get_filtered_requests(vk_id)
    filter_message = '🔥 Применён фильтр: только срочные заявки' if urgent_only else '📋 Применён фильтр: все заявки'
    if not requests:
        return make_response(f'📭 Заявок не найдено\n\n{filter_message}', get_requests_filter_keyboard(show_response_button=False))
    return make_response(filter_message, get_requests_filter_keyboard(show_response_button=True), requests=requests)


def process_message(vk, vk_id, text, user_name):
    if text == '📋 Показать все':
        return make_response(*handle_show_all_requests(vk, vk_id))
    if text == '🔥 Срочные':
        return make_response(*handle_urgent_filter(vk, vk_id))

    message, keyboard = handle_message(vk, vk_id, text, user_name)
    return make_response(message, keyboard)


def handle_message(vk, vk_id, text, user_name):
    if text in ['🔙 Назад', '🔙 В главное меню', '🔙 Назад к заявкам', '🔙 В меню']:
        return handle_back(vk, vk_id)

    state = user_states.get(vk_id, {})
    filter_state = user_filters.get(vk_id, {})

    if filter_state.get('state') == FilterState.CITY_INPUT:
        return handle_city_input_filter(vk, vk_id, text, state)

    if state.get('state') == UserState.WAITING_ROLE:
        return handle_role_input(vk, vk_id, text, state)
    if state.get('state') == UserState.CREATING_REQUEST_URGENT:
        return handle_urgent_request_choice(vk, vk_id, text, state)
    if state.get('state') == UserState.WAITING_BIRTH_DATE:
        return handle_birth_date_input(vk, vk_id, text, state)
    if state.get('state') == UserState.WAITING_PHONE:
        return handle_phone_input(vk, vk_id, text, state)
    if state.get('state') == UserState.WAITING_CITY:
        return handle_city_input(vk, vk_id, text, state)
    if state.get('state') == UserState.CREATING_REQUEST_DESCRIPTION:
        return handle_request_description(vk, vk_id, text, state)
    if state.get('state') == UserState.CREATING_REQUEST_CITY:
        return handle_request_city(vk, vk_id, text, state)
    if state.get('state') == UserState.WAITING_RATING:
        return handle_rating_input(vk, vk_id, text, state)
    if state.get('state') == UserState.WAITING_REVIEW:
        return handle_review_input(vk, vk_id, text, state)
    if state.get('state') == UserState.WAITING_CLOSE_REQUEST_ID:
        return handle_close_request_id_input(vk, vk_id, text, state)
    if state.get('state') == UserState.EDIT_PROFILE_CITY:
        return handle_edit_profile_city(vk, vk_id, text, state)
    if state.get('state') == UserState.EDIT_PROFILE_BIRTH_DATE:
        return handle_edit_profile_birth_date(vk, vk_id, text, state)
    if state.get('state') == UserState.EDIT_PROFILE_ROLE:
        return handle_edit_profile_role(vk, vk_id, text, state)
    if state.get('state') == UserState.EDIT_PROFILE_PHONE:
        return handle_edit_profile_phone(vk, vk_id, text, state)
    if state.get('state') == UserState.WAITING_RESPONSE_REQUEST_ID:
        return handle_response_request_id_input(vk, vk_id, text, state)
    if state.get('state') == UserState.WAITING_RESPONSE_COMMENT:
        return handle_response_comment_input(vk, vk_id, text, state)
    if state.get('state') == UserState.WAITING_RESPONSE_CONFIRMATION:
        return handle_response_confirmation(vk, vk_id, text, state)
    if state.get('state') == UserState.WAITING_CONFIRM_RESPONSE_ID:
        return handle_confirm_response_id_input(vk, vk_id, text, state)

    if text == '🔹 Начать регистрацию' or text.lower() == 'начать':
        return start_registration(vk, vk_id, user_name)
    if text.lower() in ['старт', 'start', '/start']:
        return handle_start(vk, vk_id, user_name)
    if text == '📝 Заявки':
        return handle_requests_menu(vk, vk_id)
    if text == '🆘 Нужна помощь':
        return handle_need_help(vk, vk_id)
    if text == '👤 Личный кабинет':
        return handle_profile(vk, vk_id)
    if text == '⭐ Отзывы и рейтинг':
        return handle_volunteer_reviews(vk, vk_id)
    if text == '⏭ Далее':
        return handle_next_in_editing(vk, vk_id)
    if text == '✅ Завершить редактирование':
        return handle_finish_editing(vk, vk_id)
    if text == '✏️ Редактировать профиль':
        return handle_edit_profile(vk, vk_id)
    if text == '💰 Сделать пожертвование':
        return handle_donation(vk, vk_id)
    if text == '📍 По городам':
        return handle_city_filter(vk, vk_id)
    if text == '📂 По категориям':
        return handle_category_filter(vk, vk_id)
    if text in ['📋 Мои заявки', '📋 Заявки', '📚 История']:
        return handle_my_requests(vk, vk_id)
    if text in ['✅ Выполненные', '🕓 Невыполненные', '🔄 В работе']:
        return handle_my_requests_filter(vk, vk_id, text)
    if text == '📌 Закрыть заявку':
        return handle_close_request_menu(vk, vk_id)
    if text.startswith('✋ Откликнуться (ID:'):
        return handle_response_to_request(vk, vk_id, text)
    if text.startswith('🔘 [✋ Откликнуться на заявку ID:'):
        return handle_response_button(vk, vk_id, text)
    if text.startswith('🔘 [✅ Подтвердить отклик'):
        return handle_confirm_response(vk, vk_id, text)
    if text == '📋 Отклики':
        return handle_pending_responses(vk, vk_id)
    if text == '✅ Подтвердить отклик':
        return handle_confirm_response_menu(vk, vk_id)
    if text == '✋ Откликнуться':
        return handle_response_menu(vk, vk_id)
    if text == '❌ Отмена':
        user_states.pop(vk_id, None)
        user = db.get_user(vk_id)
        if user:
            return handle_start(vk, vk_id, user_name)
        return 'Регистрация отменена', get_registration_keyboard()

    if state.get('state') == UserState.CREATING_REQUEST_CATEGORY:
        return handle_category_selection(vk, vk_id, text, state)
    if filter_state.get('state') == FilterState.CATEGORY_SELECT:
        return handle_category_selection_filter(vk, vk_id, text)

    return handle_start(vk, vk_id, user_name)
