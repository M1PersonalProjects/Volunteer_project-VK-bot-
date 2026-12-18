from vk_api.keyboard import VkKeyboard, VkKeyboardColor

from config import CATEGORIES


ROLE_VOLUNTEER = 'volunteer'
ROLE_NEEDY = 'needy'


def get_main_keyboard(role=None):
    keyboard = VkKeyboard(one_time=False)
    if role == ROLE_VOLUNTEER:
        keyboard.add_button('📝 Заявки', color=VkKeyboardColor.PRIMARY)
        keyboard.add_button('📚 История', color=VkKeyboardColor.SECONDARY)
    else:
        keyboard.add_button('🆘 Нужна помощь', color=VkKeyboardColor.POSITIVE)
        keyboard.add_button('📚 История', color=VkKeyboardColor.SECONDARY)
    keyboard.add_line()
    keyboard.add_button('👤 Личный кабинет', color=VkKeyboardColor.SECONDARY)
    keyboard.add_button('💰 Сделать пожертвование', color=VkKeyboardColor.NEGATIVE)
    return keyboard.get_keyboard()


def get_registration_keyboard():
    keyboard = VkKeyboard(one_time=False)
    keyboard.add_button('🔹 Начать регистрацию', color=VkKeyboardColor.POSITIVE)
    keyboard.add_line()
    keyboard.add_button('❌ Отмена', color=VkKeyboardColor.NEGATIVE)
    return keyboard.get_keyboard()


def get_role_selection_keyboard():
    keyboard = VkKeyboard(one_time=False)
    keyboard.add_button('🤝 Волонтёр', color=VkKeyboardColor.POSITIVE)
    keyboard.add_button('🆘 Нуждающийся', color=VkKeyboardColor.PRIMARY)
    keyboard.add_line()
    keyboard.add_button('🔙 Назад', color=VkKeyboardColor.NEGATIVE)
    return keyboard.get_keyboard()


def get_edit_role_keyboard():
    keyboard = VkKeyboard(one_time=False)
    keyboard.add_button('🤝 Волонтёр', color=VkKeyboardColor.POSITIVE)
    keyboard.add_button('🆘 Нуждающийся', color=VkKeyboardColor.PRIMARY)
    keyboard.add_line()
    keyboard.add_button('⏭ Далее', color=VkKeyboardColor.SECONDARY)
    keyboard.add_line()
    keyboard.add_button('🔙 Назад', color=VkKeyboardColor.NEGATIVE)
    return keyboard.get_keyboard()


def get_categories_keyboard():
    keyboard = VkKeyboard(one_time=False)
    for key, value in CATEGORIES.items():
        keyboard.add_button(f'{key}. {value}', color=VkKeyboardColor.PRIMARY)
        keyboard.add_line()
    keyboard.add_button('🔙 Назад', color=VkKeyboardColor.NEGATIVE)
    return keyboard.get_keyboard()


def get_urgent_keyboard():
    keyboard = VkKeyboard(one_time=False)
    keyboard.add_button('✅ Да, срочно!', color=VkKeyboardColor.NEGATIVE)
    keyboard.add_button('⏳ Нет, не срочно', color=VkKeyboardColor.POSITIVE)
    return keyboard.get_keyboard()


def get_requests_filter_keyboard(show_response_button=True):
    keyboard = VkKeyboard(one_time=False)
    keyboard.add_button('📍 По городам', color=VkKeyboardColor.PRIMARY)
    keyboard.add_button('📂 По категориям', color=VkKeyboardColor.PRIMARY)
    keyboard.add_line()
    keyboard.add_button('🔥 Срочные', color=VkKeyboardColor.PRIMARY)
    keyboard.add_button('📋 Показать все', color=VkKeyboardColor.PRIMARY)
    if show_response_button:
        keyboard.add_line()
        keyboard.add_button('✋ Откликнуться', color=VkKeyboardColor.PRIMARY)
    keyboard.add_line()
    keyboard.add_button('🔙 Назад', color=VkKeyboardColor.NEGATIVE)
    return keyboard.get_keyboard()


def get_profile_keyboard(role=None):
    keyboard = VkKeyboard(one_time=False)
    if role == ROLE_VOLUNTEER:
        keyboard.add_button('⭐ Отзывы и рейтинг', color=VkKeyboardColor.PRIMARY)
        keyboard.add_line()
    keyboard.add_button('✏️ Редактировать профиль', color=VkKeyboardColor.PRIMARY)
    keyboard.add_line()
    keyboard.add_button('🔙 В главное меню', color=VkKeyboardColor.NEGATIVE)
    return keyboard.get_keyboard()


def get_back_keyboard():
    keyboard = VkKeyboard(one_time=False)
    keyboard.add_button('🔙 Назад', color=VkKeyboardColor.NEGATIVE)
    return keyboard.get_keyboard()


def get_categories_filter_keyboard():
    keyboard = VkKeyboard(one_time=False)
    for key, value in CATEGORIES.items():
        keyboard.add_button(f'{key}. {value}', color=VkKeyboardColor.PRIMARY)
        keyboard.add_line()
    keyboard.add_button('❌ Сбросить фильтр', color=VkKeyboardColor.NEGATIVE)
    keyboard.add_line()
    keyboard.add_button('🔙 Назад', color=VkKeyboardColor.SECONDARY)
    return keyboard.get_keyboard()


def get_my_requests_filter_keyboard(role=None, show_close_button=False):
    keyboard = VkKeyboard(one_time=False)
    keyboard.add_button('✅ Выполненные', color=VkKeyboardColor.PRIMARY)
    keyboard.add_button('🕓 Невыполненные', color=VkKeyboardColor.PRIMARY)
    keyboard.add_button('🔄 В работе', color=VkKeyboardColor.PRIMARY)
    if role == ROLE_NEEDY and show_close_button:
        keyboard.add_line()
        keyboard.add_button('📌 Закрыть заявку', color=VkKeyboardColor.POSITIVE)
    keyboard.add_line()
    keyboard.add_button('🔙 Назад', color=VkKeyboardColor.NEGATIVE)
    return keyboard.get_keyboard()


def get_cities_input_keyboard():
    keyboard = VkKeyboard(one_time=False)
    keyboard.add_button('❌ Отмена', color=VkKeyboardColor.NEGATIVE)
    return keyboard.get_keyboard()


def get_next_keyboard():
    keyboard = VkKeyboard(one_time=False)
    keyboard.add_button('⏭ Далее', color=VkKeyboardColor.POSITIVE)
    keyboard.add_line()
    keyboard.add_button('🔙 Назад', color=VkKeyboardColor.NEGATIVE)
    return keyboard.get_keyboard()


def get_finish_editing_keyboard():
    keyboard = VkKeyboard(one_time=False)
    keyboard.add_button('✅ Завершить редактирование', color=VkKeyboardColor.POSITIVE)
    keyboard.add_line()
    keyboard.add_button('🔙 Назад', color=VkKeyboardColor.NEGATIVE)
    return keyboard.get_keyboard()


def get_volunteer_response_keyboard(request_id):
    keyboard = VkKeyboard(one_time=True)
    keyboard.add_button(f'🔘 [✋ Откликнуться на заявку ID: {request_id}]', color=VkKeyboardColor.PRIMARY)
    keyboard.add_line()
    keyboard.add_button('🔙 В меню', color=VkKeyboardColor.SECONDARY)
    return keyboard.get_keyboard()
