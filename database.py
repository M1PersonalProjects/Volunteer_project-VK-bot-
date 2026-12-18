from datetime import date, datetime

import psycopg2
from psycopg2 import IntegrityError, sql
from psycopg2.extras import RealDictCursor

from config import DB_HOST, DB_NAME, DB_PASSWORD, DB_PORT, DB_USER, STATUS_ACTIVE


ROLE_VOLUNTEER = 'volunteer'
ROLE_NEEDY = 'needy'


def _connection_kwargs(database_name=None):
    return {
        'dbname': database_name or DB_NAME,
        'user': DB_USER,
        'password': DB_PASSWORD,
        'host': DB_HOST,
        'port': DB_PORT,
    }


def ensure_database_exists():
    conn = psycopg2.connect(**_connection_kwargs('postgres'))
    conn.autocommit = True
    try:
        cursor = conn.cursor()
        cursor.execute('SELECT 1 FROM pg_database WHERE datname = %s', (DB_NAME,))
        exists = cursor.fetchone() is not None
        if not exists:
            cursor.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(DB_NAME)))
    finally:
        conn.close()


def get_connection():
    return psycopg2.connect(cursor_factory=RealDictCursor, **_connection_kwargs())


def init_db():
    ensure_database_exists()
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS users (
            id BIGSERIAL PRIMARY KEY,
            vk_id BIGINT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            birth_date TEXT,
            phone TEXT,
            city TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'needy',
            registration_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        '''
    )

    cursor.execute('ALTER TABLE users ADD COLUMN IF NOT EXISTS role TEXT')
    cursor.execute(
        'UPDATE users SET role = %s WHERE role IS NULL OR role NOT IN (%s, %s)',
        (ROLE_NEEDY, ROLE_VOLUNTEER, ROLE_NEEDY),
    )
    cursor.execute('ALTER TABLE users ALTER COLUMN role SET DEFAULT %s', (ROLE_NEEDY,))
    cursor.execute('ALTER TABLE users ALTER COLUMN role SET NOT NULL')

    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS requests (
            id BIGSERIAL PRIMARY KEY,
            creator_id BIGINT NOT NULL,
            category TEXT NOT NULL,
            description TEXT NOT NULL,
            city TEXT NOT NULL,
            status TEXT DEFAULT 'active',
            is_urgent INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            volunteer_id BIGINT,
            completed_at TIMESTAMP,
            rating INTEGER,
            review TEXT,
            FOREIGN KEY (creator_id) REFERENCES users(vk_id),
            FOREIGN KEY (volunteer_id) REFERENCES users(vk_id)
        )
        '''
    )

    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS responses (
            id BIGSERIAL PRIMARY KEY,
            request_id BIGINT NOT NULL,
            volunteer_id BIGINT NOT NULL,
            status TEXT DEFAULT 'pending',
            comment TEXT,
            response_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (request_id) REFERENCES requests(id),
            FOREIGN KEY (volunteer_id) REFERENCES users(vk_id)
        )
        '''
    )

    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS chats (
            id BIGSERIAL PRIMARY KEY,
            request_id BIGINT NOT NULL,
            creator_id BIGINT NOT NULL,
            volunteer_id BIGINT NOT NULL,
            vk_chat_id BIGINT,
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            confirmed_at TIMESTAMP,
            completed_at TIMESTAMP,
            FOREIGN KEY (request_id) REFERENCES requests(id),
            FOREIGN KEY (creator_id) REFERENCES users(vk_id),
            FOREIGN KEY (volunteer_id) REFERENCES users(vk_id)
        )
        '''
    )

    cursor.execute('ALTER TABLE chats ADD COLUMN IF NOT EXISTS vk_chat_id BIGINT')

    conn.commit()
    conn.close()
    print('База данных PostgreSQL инициализирована')


def add_user(vk_id, name, birth_date, phone, city, role):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            '''
            INSERT INTO users (vk_id, name, birth_date, phone, city, role)
            VALUES (%s, %s, %s, %s, %s, %s)
            ''',
            (vk_id, name, birth_date, phone, city, role),
        )
        conn.commit()
        return True
    except IntegrityError:
        conn.rollback()
        return False
    finally:
        conn.close()


def get_user(vk_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users WHERE vk_id = %s', (vk_id,))
    user = cursor.fetchone()
    conn.close()
    return user


def get_volunteers():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users WHERE role = %s ORDER BY registration_date DESC', (ROLE_VOLUNTEER,))
    users = cursor.fetchall()
    conn.close()
    return users


def is_volunteer(user):
    return bool(user) and user.get('role') == ROLE_VOLUNTEER


def is_needy(user):
    return bool(user) and user.get('role') == ROLE_NEEDY


def update_user(vk_id, **kwargs):
    conn = get_connection()
    cursor = conn.cursor()
    for key, value in kwargs.items():
        cursor.execute(
            sql.SQL('UPDATE users SET {} = %s WHERE vk_id = %s').format(sql.Identifier(key)),
            (value, vk_id),
        )
    conn.commit()
    conn.close()


def calculate_age(birth_date_str):
    if not birth_date_str:
        return None
    try:
        birth_date = datetime.strptime(birth_date_str, '%d-%m-%Y')
        today = date.today()
        return today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))
    except Exception:
        return None


def create_request(creator_id, category, description, city, is_urgent=0):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        '''
        INSERT INTO requests (creator_id, category, description, city, is_urgent, status)
        VALUES (%s, %s, %s, %s, %s, %s)
        RETURNING id
        ''',
        (creator_id, category, description, city, is_urgent, STATUS_ACTIVE),
    )
    request_id = cursor.fetchone()['id']
    conn.commit()
    conn.close()
    return request_id


def get_requests(filters=None):
    conn = get_connection()
    cursor = conn.cursor()

    query = '''
        SELECT r.*,
               u.name AS creator_name
        FROM requests r
        JOIN users u ON r.creator_id = u.vk_id
        WHERE r.status = %s
    '''
    params = [STATUS_ACTIVE]

    if filters:
        if filters.get('category'):
            query += ' AND r.category = %s'
            params.append(filters['category'])
        if filters.get('city'):
            city_filters = filters['city']
            if not isinstance(city_filters, (list, tuple)):
                city_filters = [city_filters]
            query += ' AND (' + ' OR '.join(['r.city ILIKE %s'] * len(city_filters)) + ')'
            params.extend([f'%{city}%' for city in city_filters])
        if filters.get('is_urgent') is not None:
            query += ' AND r.is_urgent = %s'
            params.append(filters['is_urgent'])

    query += ' ORDER BY r.created_at DESC'
    cursor.execute(query, params)
    requests = cursor.fetchall()
    conn.close()
    return requests


def get_request_by_id(request_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        '''
        SELECT r.*,
               creator.name AS creator_name,
               creator.phone AS creator_phone,
               volunteer.name AS volunteer_name
        FROM requests r
        JOIN users creator ON r.creator_id = creator.vk_id
        LEFT JOIN users volunteer ON r.volunteer_id = volunteer.vk_id
        WHERE r.id = %s
        ''',
        (request_id,),
    )
    request = cursor.fetchone()
    conn.close()
    return request


def update_request_status(request_id, status, volunteer_id=None):
    conn = get_connection()
    cursor = conn.cursor()

    if status == 'in_work':
        cursor.execute(
            '''
            UPDATE requests
            SET status = %s, volunteer_id = %s
            WHERE id = %s
            ''',
            (status, volunteer_id, request_id),
        )
    elif status == 'completed':
        cursor.execute(
            '''
            UPDATE requests
            SET status = %s, completed_at = CURRENT_TIMESTAMP
            WHERE id = %s
            ''',
            (status, request_id),
        )
    else:
        cursor.execute('UPDATE requests SET status = %s WHERE id = %s', (status, request_id))

    conn.commit()
    conn.close()


def add_rating_review(request_id, rating, review):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        '''
        UPDATE requests
        SET rating = %s,
            review = %s,
            status = 'completed',
            completed_at = CURRENT_TIMESTAMP
        WHERE id = %s
        ''',
        (rating, review, request_id),
    )
    conn.commit()
    conn.close()


def delete_request(request_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM chats WHERE request_id = %s', (request_id,))
    cursor.execute('DELETE FROM responses WHERE request_id = %s', (request_id,))
    cursor.execute('DELETE FROM requests WHERE id = %s', (request_id,))
    conn.commit()
    conn.close()


def get_user_requests(vk_id, status=None, role=None):
    conn = get_connection()
    cursor = conn.cursor()

    if role == ROLE_VOLUNTEER:
        query = '''
            SELECT r.*,
                   creator.name AS creator_name,
                   volunteer.name AS volunteer_name
            FROM requests r
            JOIN users creator ON r.creator_id = creator.vk_id
            LEFT JOIN users volunteer ON r.volunteer_id = volunteer.vk_id
            WHERE r.volunteer_id = %s
        '''
        params = [vk_id]
    else:
        query = '''
            SELECT r.*,
                   creator.name AS creator_name,
                   volunteer.name AS volunteer_name
            FROM requests r
            JOIN users creator ON r.creator_id = creator.vk_id
            LEFT JOIN users volunteer ON r.volunteer_id = volunteer.vk_id
            WHERE r.creator_id = %s
        '''
        params = [vk_id]

    if status:
        query += ' AND r.status = %s'
        params.append(status)

    query += ' ORDER BY r.created_at DESC'
    cursor.execute(query, params)
    requests = cursor.fetchall()
    conn.close()
    return requests


def get_user_requests_by_status(vk_id, status):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        '''
        SELECT *
        FROM requests
        WHERE (creator_id = %s OR volunteer_id = %s) AND status = %s
        ORDER BY created_at DESC
        ''',
        (vk_id, vk_id, status),
    )
    requests = cursor.fetchall()
    conn.close()
    return requests


def get_all_cities():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT DISTINCT city FROM requests WHERE status = %s', (STATUS_ACTIVE,))
    cities = [row['city'] for row in cursor.fetchall()]
    conn.close()
    return cities


def get_volunteer_rating(volunteer_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        '''
        SELECT COUNT(*) AS reviews_count,
               AVG(rating::numeric) AS average_rating
        FROM requests
        WHERE volunteer_id = %s AND rating IS NOT NULL
        ''',
        (volunteer_id,),
    )
    row = cursor.fetchone()
    conn.close()
    reviews_count = int(row['reviews_count'] or 0)
    average_rating = float(row['average_rating']) if row['average_rating'] is not None else None
    return {
        'reviews_count': reviews_count,
        'average_rating': average_rating,
    }


def get_volunteer_reviews(volunteer_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        '''
        SELECT r.id,
               r.category,
               r.description,
               r.review,
               r.rating,
               r.completed_at,
               u.name AS creator_name
        FROM requests r
        JOIN users u ON r.creator_id = u.vk_id
        WHERE r.volunteer_id = %s AND r.rating IS NOT NULL
        ORDER BY r.completed_at DESC NULLS LAST, r.id DESC
        ''',
        (volunteer_id,),
    )
    reviews = cursor.fetchall()
    conn.close()
    return reviews


def create_chat(request_id, creator_id, volunteer_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM chats WHERE request_id = %s AND volunteer_id = %s', (request_id, volunteer_id))
    existing_chat = cursor.fetchone()
    if existing_chat:
        conn.close()
        return existing_chat

    cursor.execute(
        '''
        INSERT INTO chats (request_id, creator_id, volunteer_id, status)
        VALUES (%s, %s, %s, 'pending')
        RETURNING *
        ''',
        (request_id, creator_id, volunteer_id),
    )
    chat = cursor.fetchone()
    conn.commit()
    conn.close()
    return chat


def get_chat(chat_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM chats WHERE id = %s', (chat_id,))
    chat = cursor.fetchone()
    conn.close()
    return chat


def set_chat_vk_chat_id(chat_id, vk_chat_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE chats SET vk_chat_id = %s WHERE id = %s', (vk_chat_id, chat_id))
    conn.commit()
    conn.close()


def confirm_chat(chat_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        '''
        UPDATE chats
        SET status = 'active', confirmed_at = CURRENT_TIMESTAMP
        WHERE id = %s
        ''',
        (chat_id,),
    )
    conn.commit()
    conn.close()


def get_chat_by_request_and_volunteer(request_id, volunteer_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        '''
        SELECT c.*,
               u.name AS creator_name,
               u2.name AS volunteer_name
        FROM chats c
        JOIN users u ON c.creator_id = u.vk_id
        JOIN users u2 ON c.volunteer_id = u2.vk_id
        WHERE c.request_id = %s AND c.volunteer_id = %s
        ''',
        (request_id, volunteer_id),
    )
    chat = cursor.fetchone()
    conn.close()
    return chat


def get_user_chats(vk_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        '''
        SELECT c.*, r.description AS request_description
        FROM chats c
        JOIN requests r ON c.request_id = r.id
        WHERE c.creator_id = %s OR c.volunteer_id = %s
        ORDER BY c.created_at DESC
        ''',
        (vk_id, vk_id),
    )
    chats = cursor.fetchall()
    conn.close()
    return chats


def get_pending_responses(creator_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        '''
        SELECT r.*,
               u.name AS volunteer_name,
               u.phone AS volunteer_phone,
               req.description AS request_description
        FROM responses r
        JOIN requests req ON r.request_id = req.id
        JOIN users u ON r.volunteer_id = u.vk_id
        WHERE req.creator_id = %s AND r.status = 'pending'
        ORDER BY r.response_date DESC
        ''',
        (creator_id,),
    )
    responses = cursor.fetchall()
    conn.close()
    return responses


def get_pending_responses_for_request(request_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        '''
        SELECT r.*, u.name AS volunteer_name, u.phone AS volunteer_phone
        FROM responses r
        JOIN users u ON r.volunteer_id = u.vk_id
        WHERE r.request_id = %s AND r.status = 'pending'
        ORDER BY r.response_date DESC
        ''',
        (request_id,),
    )
    responses = cursor.fetchall()
    conn.close()
    return responses


def reject_other_responses(request_id, accepted_volunteer_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        '''
        UPDATE responses
        SET status = 'rejected'
        WHERE request_id = %s AND volunteer_id != %s AND status = 'pending'
        ''',
        (request_id, accepted_volunteer_id),
    )
    conn.commit()
    conn.close()


def has_active_response(request_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        '''
        SELECT 1
        FROM responses
        WHERE request_id = %s AND status IN ('confirmed', 'accepted')
        LIMIT 1
        ''',
        (request_id,),
    )
    exists = cursor.fetchone() is not None
    conn.close()
    return exists


def is_request_taken(request_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        '''
        SELECT 1
        FROM requests
        WHERE id = %s AND status IN ('in_work', 'completed')
        ''',
        (request_id,),
    )
    taken = cursor.fetchone() is not None
    conn.close()
    return taken


def complete_chat(chat_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        '''
        UPDATE chats
        SET status = 'completed', completed_at = CURRENT_TIMESTAMP
        WHERE id = %s
        ''',
        (chat_id,),
    )
    conn.commit()
    conn.close()
