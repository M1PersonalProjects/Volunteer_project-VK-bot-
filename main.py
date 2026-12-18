import time

import vk_api
from vk_api.longpoll import VkEventType, VkLongPoll

import database as db
from config import VK_TOKEN
from handlers import process_message
from keyboards import get_main_keyboard, get_volunteer_response_keyboard


def send_message(vk_api_instance, user_id, message, keyboard=None):
    """Отправка сообщения пользователю."""
    try:
        vk_api_instance.messages.send(
            user_id=user_id,
            message=message,
            keyboard=keyboard,
            random_id=int(time.time() * 1000),
        )
    except Exception as error:
        print(f"❌ Ошибка отправки сообщения: {error}")


def send_requests_with_buttons(vk, vk_id, requests):
    """Отправляет каждую заявку отдельным сообщением с кнопкой отклика."""
    from handlers import format_single_request

    user = db.get_user(vk_id)
    role = user.get('role') if user else None

    if not requests:
        send_message(vk, vk_id, "📭 Заявок не найдено", get_main_keyboard(role))
        return

    for req in requests[:5]:
        message = format_single_request(req, vk_id)

        if db.is_volunteer(user) and req['creator_id'] != vk_id and req['status'] == 'active':
            keyboard = get_volunteer_response_keyboard(req['id'])
        else:
            keyboard = None

        send_message(vk, vk_id, message, keyboard)
        time.sleep(0.3)


def main():
    """Основная функция бота."""
    db.init_db()

    vk_session = vk_api.VkApi(token=VK_TOKEN)
    vk = vk_session.get_api()
    longpoll = VkLongPoll(vk_session)

    print("✅ Бот запущен и ожидает сообщения...")
    print("ℹ️ Нажмите Ctrl+C для остановки бота\n")

    try:
        for event in longpoll.listen():
            try:
                if event.type == VkEventType.MESSAGE_NEW and event.to_me:
                    vk_id = event.user_id
                    text = event.text

                    try:
                        user_info = vk.users.get(user_ids=[vk_id])[0]
                        user_name = user_info.get('first_name', 'Пользователь')
                    except Exception:
                        user_name = 'Пользователь'

                    response = process_message(vk, vk_id, text, user_name)

                    if response.get('requests'):
                        send_requests_with_buttons(vk, vk_id, response['requests'])

                    send_message(vk, vk_id, response['message'], response['keyboard'])
            except Exception as error:
                print(f"❌ Ошибка обработки сообщения: {error}")
                import traceback

                traceback.print_exc()
                continue
    except KeyboardInterrupt:
        print("\n🛑 Бот остановлен пользователем")
    except Exception as error:
        print(f"\n❌ Критическая ошибка: {error}")
        import traceback

        traceback.print_exc()
    finally:
        print("\n👋 До свидания!")


if __name__ == '__main__':
    main()
