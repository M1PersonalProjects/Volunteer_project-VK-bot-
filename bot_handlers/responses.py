import time

from vk_api.keyboard import VkKeyboard, VkKeyboardColor

from keyboards import (
    get_back_keyboard,
    get_main_keyboard,
    get_profile_keyboard,
    get_registration_keyboard,
    get_requests_filter_keyboard,
)

from .shared import UserState, db, user_states


def _main_menu_for(user):
    return get_main_keyboard(user.get('role') if user else None)


def _profile_menu_for(user):
    return get_profile_keyboard(user.get('role') if user else None)


def _requests_menu_for(show_response_button=True):
    return get_requests_filter_keyboard(show_response_button=show_response_button)


def _responses_menu_keyboard():
    keyboard = VkKeyboard(one_time=False)
    keyboard.add_button('✅ Подтвердить отклик', color=VkKeyboardColor.POSITIVE)
    keyboard.add_line()
    keyboard.add_button('🔙 Назад', color=VkKeyboardColor.NEGATIVE)
    return keyboard.get_keyboard()


def _comment_keyboard():
    keyboard = VkKeyboard(one_time=False)
    keyboard.add_button('⏭ Далее', color=VkKeyboardColor.POSITIVE)
    keyboard.add_line()
    keyboard.add_button('🔙 Назад', color=VkKeyboardColor.NEGATIVE)
    return keyboard.get_keyboard()


def _response_confirmation_keyboard():
    keyboard = VkKeyboard(one_time=False)
    keyboard.add_button('✅ Да', color=VkKeyboardColor.POSITIVE)
    keyboard.add_button('❌ Нет', color=VkKeyboardColor.NEGATIVE)
    return keyboard.get_keyboard()


def _require_registered_user(vk_id):
    return db.get_user(vk_id)


def _require_volunteer(vk_id, fallback_keyboard=None):
    user = _require_registered_user(vk_id)
    if not user:
        return None, ('❌ Сначала зарегистрируйтесь!', get_registration_keyboard())
    if not db.is_volunteer(user):
        return user, (
            '❌ Откликаться на заявки может только роль «Волонтёр».',
            fallback_keyboard or _main_menu_for(user),
        )
    return user, None


def _require_needy(vk_id, fallback_keyboard=None):
    user = _require_registered_user(vk_id)
    if not user:
        return None, ('❌ Сначала зарегистрируйтесь!', get_registration_keyboard())
    if not db.is_needy(user):
        return user, (
            '❌ Подтверждать отклики может только роль «Нуждающийся».',
            fallback_keyboard or _main_menu_for(user),
        )
    return user, None


def _send_message(vk, user_id, message):
    try:
        vk.messages.send(
            user_id=user_id,
            message=message,
            random_id=int(time.time() * 1000),
        )
    except Exception:
        pass


def _get_active_requests_for_volunteer(vk_id):
    volunteer = db.get_user(vk_id)
    if not volunteer:
        return []

    cities = [item.strip() for item in str(volunteer.get('city') or '').split(',') if item.strip()]
    filters = {'city': cities} if cities else None
    requests = db.get_requests(filters)
    return [req for req in requests if req['status'] == 'active' and req['creator_id'] != vk_id]


def _send_active_requests_snapshot(vk, vk_id):
    from keyboards import get_volunteer_response_keyboard
    from .requests import format_single_request

    active_requests = _get_active_requests_for_volunteer(vk_id)
    if not active_requests:
        _send_message(vk, vk_id, '📭 Сейчас нет активных заявок по вашим городам.')
        return

    _send_message(vk, vk_id, '📋 Актуальные активные заявки на данный момент:')
    for req in active_requests[:5]:
        try:
            vk.messages.send(
                user_id=vk_id,
                message=format_single_request(req, vk_id),
                keyboard=get_volunteer_response_keyboard(req['id']),
                random_id=int(time.time() * 1000),
            )
            time.sleep(0.2)
        except Exception:
            pass


def _get_vk_mention(vk, user_id, fallback_name):
    try:
        user_info = vk.users.get(user_ids=[user_id], fields='screen_name')[0]
        screen_name = user_info.get('screen_name')
        if screen_name:
            return f'[{screen_name}|@{screen_name}]'
    except Exception:
        pass
    return f'[id{user_id}|{fallback_name}]'


def _fetch_pending_response_for_creator(response_id):
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute(
        '''
        SELECT r.*, req.creator_id, req.id AS request_id, req.status AS request_status,
               u.name AS volunteer_name, u.phone AS volunteer_phone
        FROM responses r
        JOIN requests req ON r.request_id = req.id
        JOIN users u ON r.volunteer_id = u.vk_id
        WHERE r.id = %s AND r.status = 'pending'
        ''',
        (response_id,),
    )
    response = cursor.fetchone()
    conn.close()
    return response


def _accept_response(response_id, request_id, volunteer_id):
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE responses SET status = %s WHERE id = %s', ('accepted', response_id))
    conn.commit()
    conn.close()

    db.reject_other_responses(request_id, volunteer_id)
    db.update_request_status(request_id, 'in_work', volunteer_id)


def _store_pending_confirmation(state, request_id, comment):
    state['response_request_id'] = request_id
    state['response_comment'] = comment
    state['state'] = UserState.WAITING_RESPONSE_CONFIRMATION


def _notify_needy_about_response(vk, request, volunteer):
    mention = _get_vk_mention(vk, volunteer['vk_id'], volunteer['name'])
    message = (
        f'Волонтёр {volunteer["name"]} откликнулся на заявку '
        f'№{request["id"]}.\n'
        f'Напишите ему {mention}.'
    )
    _send_message(vk, request['creator_id'], message)


def handle_response_to_request(vk, vk_id, text):
    requests_keyboard = _requests_menu_for()
    user, error = _require_volunteer(vk_id, requests_keyboard)
    if error:
        return error

    try:
        request_id = int(text.split('ID: ')[1].split(']')[0])
    except Exception:
        return '❌ Ошибка определения заявки.', requests_keyboard

    return _create_response(vk, vk_id, request_id, requests_keyboard)


def handle_response_button(vk, vk_id, text):
    requests_keyboard = _requests_menu_for()
    user, error = _require_volunteer(vk_id, requests_keyboard)
    if error:
        return error

    try:
        request_id = int(text.split('ID: ')[1].split(']')[0])
    except Exception:
        return '❌ Ошибка определения заявки.', requests_keyboard

    return _create_response(vk, vk_id, request_id, requests_keyboard)


def handle_pending_responses(vk, vk_id):
    user = _require_registered_user(vk_id)
    profile_keyboard = _profile_menu_for(user) if user else get_registration_keyboard()
    user, error = _require_needy(vk_id, profile_keyboard)
    if error:
        return error

    responses = db.get_pending_responses(vk_id)
    if not responses:
        return '📭 У вас пока нет откликов.', profile_keyboard

    requests_dict = {}
    for response in responses:
        request_id = response['request_id']
        if request_id not in requests_dict:
            requests_dict[request_id] = {
                'description': response['request_description'],
                'volunteers': [],
            }
        requests_dict[request_id]['volunteers'].append(
            {
                'name': response['volunteer_name'],
                'phone': response['volunteer_phone'] or 'не указан',
                'response_id': response['id'],
            }
        )

    message = '📋 ОТКЛИКИ\n\n'
    for request_id, data in requests_dict.items():
        message += f'📌 Заявка #{request_id}: {data["description"]}\n'
        for volunteer in data['volunteers']:
            message += (
                f'✋ {volunteer["name"]}\n'
                f'📱 Телефон: {volunteer["phone"]}\n'
                f'🆔 ID отклика: {volunteer["response_id"]}\n\n'
            )

    message += 'Чтобы подтвердить отклик, нажмите кнопку ниже.'
    return message, _responses_menu_keyboard()


def handle_confirm_response_menu(vk, vk_id):
    responses_keyboard = _responses_menu_keyboard()
    user, error = _require_needy(vk_id, responses_keyboard)
    if error:
        return error

    responses = db.get_pending_responses(vk_id)
    if not responses:
        return '📭 У вас нет откликов для подтверждения.', responses_keyboard

    user_states[vk_id] = {'state': UserState.WAITING_CONFIRM_RESPONSE_ID}
    message = (
        '✅ ПОДТВЕРЖДЕНИЕ ОТКЛИКА\n\n'
        'Введите ID отклика, который хотите подтвердить.\n\n'
        'Посмотреть ID можно в разделе «📋 Отклики».'
    )
    return message, get_back_keyboard()


def handle_confirm_response_id_input(vk, vk_id, text, state):
    responses_keyboard = _responses_menu_keyboard()
    user, error = _require_needy(vk_id, responses_keyboard)
    if error:
        return error

    if text == '🔙 Назад':
        user_states.pop(vk_id, None)
        return '❌ Подтверждение отменено.', responses_keyboard

    try:
        response_id = int(text)
    except ValueError:
        return '❌ Введите корректный ID отклика.', get_back_keyboard()

    response = _fetch_pending_response_for_creator(response_id)
    if not response:
        return (
            f'❌ Отклик с ID {response_id} не найден или уже обработан.\n\nВведите другой ID:',
            get_back_keyboard(),
        )
    if response['creator_id'] != vk_id:
        return '❌ Вы можете подтверждать только отклики на свои заявки.', get_back_keyboard()
    if db.is_request_taken(response['request_id']):
        return '❌ Заявка уже взята в работу другим волонтёром.', responses_keyboard

    _accept_response(response_id, response['request_id'], response['volunteer_id'])
    user_states.pop(vk_id, None)

    requester = db.get_user(vk_id)
    message = (
        '✅ Отклик подтверждён!\n\n'
        f'📋 ID отклика: {response_id}\n'
        f'👤 Волонтёр: {response["volunteer_name"]}\n'
        f'📱 Телефон волонтёра: {response["volunteer_phone"] or "не указан"}\n'
        f'🤝 Заявка #{response["request_id"]} переведена в статус «В работе»'
    )

    volunteer_message = (
        '✅ Ваш отклик подтверждён!\n\n'
        f'📋 ID отклика: {response_id}\n'
        f'👤 Нуждающийся: {requester["name"]}\n'
        f'📱 Телефон нуждающегося: {requester["phone"] or "не указан"}\n'
        f'🤝 Заявка #{response["request_id"]} переведена в статус «В работе»'
    )
    _send_message(vk, response['volunteer_id'], volunteer_message)

    return message, _main_menu_for(user)


def handle_confirm_response(vk, vk_id, text):
    responses_keyboard = _responses_menu_keyboard()
    user, error = _require_needy(vk_id, responses_keyboard)
    if error:
        return error

    try:
        volunteer_id = int(text.split('ID: ')[1].split(')')[0])
    except Exception:
        return '❌ Ошибка подтверждения.', responses_keyboard

    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute(
        '''
        SELECT r.*, req.id AS request_id, req.creator_id, req.status AS request_status
        FROM responses r
        JOIN requests req ON r.request_id = req.id
        WHERE r.volunteer_id = %s AND r.status = 'pending' AND req.creator_id = %s
        ORDER BY r.response_date DESC
        LIMIT 1
        ''',
        (volunteer_id, vk_id),
    )
    response = cursor.fetchone()
    conn.close()

    if not response:
        return '❌ Отклик не найден или уже обработан.', responses_keyboard
    if db.is_request_taken(response['request_id']):
        return '❌ Заявка уже взята в работу другим волонтёром.', responses_keyboard

    _accept_response(response['id'], response['request_id'], volunteer_id)
    volunteer = db.get_user(volunteer_id)
    requester = db.get_user(vk_id)

    message = (
        '✅ Отклик подтверждён!\n\n'
        f'👤 Волонтёр: {volunteer["name"]}\n'
        f'📱 Телефон волонтёра: {volunteer["phone"] or "не указан"}\n\n'
        '🤝 Заявка переведена в статус «В работе»'
    )

    volunteer_message = (
        f'✅ Ваш отклик на заявку #{response["request_id"]} подтверждён!\n'
        f'📞 Телефон нуждающегося: {requester["phone"] or "не указан"}'
    )
    _send_message(vk, volunteer_id, volunteer_message)

    return message, _main_menu_for(user)


def handle_response_menu(vk, vk_id):
    requests_keyboard = _requests_menu_for()
    user, error = _require_volunteer(vk_id, requests_keyboard)
    if error:
        return error

    user_states[vk_id] = {'state': UserState.WAITING_RESPONSE_REQUEST_ID}
    message = '✋ ОТКЛИК НА ЗАЯВКУ\n\nВведите ID заявки, на которую хотите откликнуться.'
    return message, get_back_keyboard()


def handle_response_request_id_input(vk, vk_id, text, state):
    requests_keyboard = _requests_menu_for()
    user, error = _require_volunteer(vk_id, requests_keyboard)
    if error:
        return error

    if text == '🔙 Назад':
        user_states.pop(vk_id, None)
        return '❌ Отклик отменён.', requests_keyboard

    try:
        request_id = int(text)
    except ValueError:
        return '❌ Введите корректный ID заявки.', get_back_keyboard()

    request = db.get_request_by_id(request_id)
    if not request:
        return f'❌ Заявка с ID {request_id} не найдена.\n\nВведите другой ID:', get_back_keyboard()
    if request['creator_id'] == vk_id:
        return '❌ Нельзя откликнуться на свою заявку.\n\nВведите ID другой заявки:', get_back_keyboard()
    if request['status'] != 'active':
        return f'❌ Заявка уже неактивна (статус: {request["status"]}).', get_back_keyboard()

    state['response_request_id'] = request_id
    state['state'] = UserState.WAITING_RESPONSE_COMMENT
    return (
        '📝 Оставьте комментарий к отклику (необязательно).\n\n'
        'Или нажмите «⏭ Далее», чтобы пропустить.',
        _comment_keyboard(),
    )


def handle_response_comment_input(vk, vk_id, text, state):
    requests_keyboard = _requests_menu_for()
    user, error = _require_volunteer(vk_id, requests_keyboard)
    if error:
        return error

    if text == '🔙 Назад':
        user_states.pop(vk_id, None)
        return '❌ Отклик отменён.', requests_keyboard

    comment = None if text == '⏭ Далее' else text.strip()
    request_id = state.get('response_request_id')
    request = db.get_request_by_id(request_id)

    if not request or request['status'] != 'active':
        user_states.pop(vk_id, None)
        return '❌ Заявка уже неактивна.', requests_keyboard

    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM responses WHERE request_id = %s AND volunteer_id = %s', (request_id, vk_id))
    existing_response = cursor.fetchone()
    conn.close()

    if existing_response:
        user_states.pop(vk_id, None)
        return '❌ Вы уже откликались на эту заявку.', requests_keyboard

    _store_pending_confirmation(state, request_id, comment)
    message = (
        'Вы подтверждаете отклик?\n\n'
        f'📋 Заявка #{request_id}\n'
        f'👤 Нуждающийся: {request["creator_name"]}'
    )
    return message, _response_confirmation_keyboard()


def handle_response_confirmation(vk, vk_id, text, state):
    requests_keyboard = _requests_menu_for()
    user, error = _require_volunteer(vk_id, requests_keyboard)
    if error:
        return error

    if text == '❌ Нет':
        user_states.pop(vk_id, None)
        return '❌ Отклик отменён. Заявка осталась активной.', _main_menu_for(user)
    if text != '✅ Да':
        return 'Выберите один из вариантов: «✅ Да» или «❌ Нет».', _response_confirmation_keyboard()

    request_id = state.get('response_request_id')
    comment = state.get('response_comment')
    request = db.get_request_by_id(request_id)

    if not request:
        user_states.pop(vk_id, None)
        return '❌ Заявка не найдена.', _main_menu_for(user)
    if request['creator_id'] == vk_id:
        user_states.pop(vk_id, None)
        return '❌ Нельзя откликнуться на свою заявку.', _main_menu_for(user)
    if request['status'] != 'active':
        user_states.pop(vk_id, None)
        return f'❌ Заявка уже неактивна (статус: {request["status"]}).', _main_menu_for(user)
    if db.is_request_taken(request_id):
        user_states.pop(vk_id, None)
        return '❌ Эта заявка уже взята в работу.', _main_menu_for(user)
    if db.has_active_response(request_id):
        user_states.pop(vk_id, None)
        return '❌ На эту заявку уже есть подтверждённый отклик.', _main_menu_for(user)

    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM responses WHERE request_id = %s AND volunteer_id = %s', (request_id, vk_id))
    existing_response = cursor.fetchone()
    conn.close()

    if existing_response:
        user_states.pop(vk_id, None)
        return '❌ Вы уже откликались на эту заявку.', _main_menu_for(user)

    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO responses (request_id, volunteer_id, status, comment) VALUES (%s, %s, %s, %s) RETURNING id',
        (request_id, vk_id, 'accepted', comment),
    )
    response_id = cursor.fetchone()['id']
    conn.commit()
    conn.close()

    db.update_request_status(request_id, 'in_work', vk_id)
    user_states.pop(vk_id, None)

    volunteer = db.get_user(vk_id)
    _notify_needy_about_response(vk, request, volunteer)

    message = (
        '✅ Отклик подтверждён.\n\n'
        f'📋 ID отклика: {response_id}\n'
        f'👤 Нуждающийся: {request["creator_name"]}\n'
        f'📱 Телефон нуждающегося: {request["creator_phone"] or "не указан"}\n'
        '🤝 Заявка переведена в статус «В работе».\n'
        'Нуждающемуся отправлено уведомление с упоминанием вашего профиля VK.'
    )
    return message, _main_menu_for(user)


def _create_response(vk, vk_id, request_id, keyboard):
    request = db.get_request_by_id(request_id)
    if not request:
        return '❌ Заявка не найдена.', keyboard
    if request['creator_id'] == vk_id:
        return '❌ Нельзя откликнуться на свою заявку.', keyboard
    if request['status'] != 'active':
        return f'❌ Заявка уже неактивна (статус: {request["status"]}).', keyboard
    if db.is_request_taken(request_id):
        return '❌ Эта заявка уже взята в работу.', keyboard
    if db.has_active_response(request_id):
        return '❌ На эту заявку уже есть подтверждённый отклик.', keyboard

    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM responses WHERE request_id = %s AND volunteer_id = %s', (request_id, vk_id))
    existing_response = cursor.fetchone()
    conn.close()

    if existing_response:
        return '❌ Вы уже откликались на эту заявку.', keyboard

    user_states[vk_id] = {
        'state': UserState.WAITING_RESPONSE_COMMENT,
        'response_request_id': request_id,
    }
    return (
        '📝 Оставьте комментарий к отклику (необязательно).\n\n'
        'Или нажмите «⏭ Далее», чтобы пропустить.',
        _comment_keyboard(),
    )
