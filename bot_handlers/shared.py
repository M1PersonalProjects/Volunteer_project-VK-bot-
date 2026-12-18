import database as db


user_states = {}
user_filters = {}


class UserState:
    WAITING_REGISTRATION = 'waiting_registration'
    WAITING_ROLE = 'waiting_role'
    WAITING_BIRTH_DATE = 'waiting_birth_date'
    WAITING_PHONE = 'waiting_phone'
    WAITING_CITY = 'waiting_city'
    CREATING_REQUEST_CATEGORY = 'creating_request_category'
    CREATING_REQUEST_DESCRIPTION = 'creating_request_description'
    CREATING_REQUEST_CITY = 'creating_request_city'
    CREATING_REQUEST_URGENT = 'creating_request_urgent'
    WAITING_RATING = 'waiting_rating'
    WAITING_REVIEW = 'waiting_review'
    WAITING_CLOSE_REQUEST_ID = 'waiting_close_request_id'
    EDIT_PROFILE_CITY = 'edit_profile_city'
    EDIT_PROFILE_BIRTH_DATE = 'edit_profile_birth_date'
    EDIT_PROFILE_ROLE = 'edit_profile_role'
    EDIT_PROFILE_PHONE = 'edit_profile_phone'
    WAITING_RESPONSE_REQUEST_ID = 'waiting_response_request_id'
    WAITING_RESPONSE_COMMENT = 'waiting_response_comment'
    WAITING_RESPONSE_CONFIRMATION = 'waiting_response_confirmation'
    WAITING_CONFIRM_RESPONSE_ID = 'waiting_confirm_response_id'


class FilterState:
    NONE = 'none'
    CITY_INPUT = 'city_input'
    CATEGORY_SELECT = 'category_select'
    URGENT_ONLY = 'urgent_only'


def get_default_filters():
    return {
        'state': FilterState.NONE,
        'city': None,
        'category': None,
        'urgent_only': False,
    }


def ensure_user_filters(vk_id):
    if vk_id not in user_filters:
        user_filters[vk_id] = get_default_filters()
    return user_filters[vk_id]


def make_response(message, keyboard, requests=None):
    return {
        'message': message,
        'keyboard': keyboard,
        'requests': requests,
    }
