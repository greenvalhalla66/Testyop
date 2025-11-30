import sqlite3
import os
from contextlib import contextmanager
from typing import Optional, Dict, List

DB_NAME = 'access.db'

@contextmanager
def get_db():
    """Контекстный менеджер для работы с БД"""
    conn = sqlite3.connect(DB_NAME, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def init_db():
    """Инициализация структуры БД"""
    with get_db() as conn:
        # Пользователи
        conn.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                balance REAL DEFAULT 0.0,
                referred_by INTEGER,
                access_granted BOOLEAN DEFAULT 0,
                access_since TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Реферальные связи
        conn.execute('''
            CREATE TABLE IF NOT EXISTS referrals (
                user_id INTEGER PRIMARY KEY,
                level1_count INTEGER DEFAULT 0,
                level2_count INTEGER DEFAULT 0,
                earnings REAL DEFAULT 0.0
            )
        ''')
        
        # Транзакции
        conn.execute('''
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                amount REAL,
                type TEXT,
                status TEXT DEFAULT 'pending',
                admin_note TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Контент
        conn.execute('''
            CREATE TABLE IF NOT EXISTS content (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT,
                body TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Пользовательское соглашение
        conn.execute('''
            CREATE TABLE IF NOT EXISTS user_agreement (
                user_id INTEGER PRIMARY KEY,
                accepted BOOLEAN DEFAULT 0,
                accepted_at TIMESTAMP
            )
        ''')
        conn.commit()

def add_user(user_id: int, username: str, referred_by: Optional[int] = None):
    """Добавление пользователя в БД"""
    with get_db() as conn:
        conn.execute(
            'INSERT OR IGNORE INTO users (user_id, username, referred_by) VALUES (?, ?, ?)',
            (user_id, username, referred_by)
        )
        
        if referred_by:
            # Проверяем существование реферера в таблице referrals
            referrer_exists = conn.execute(
                'SELECT 1 FROM referrals WHERE user_id = ?', (referred_by,)
            ).fetchone()
            
            if not referrer_exists:
                conn.execute(
                    'INSERT INTO referrals (user_id, level1_count) VALUES (?, 1)',
                    (referred_by,)
                )
            else:
                conn.execute(
                    'UPDATE referrals SET level1_count = level1_count + 1 WHERE user_id = ?',
                    (referred_by,)
                )
            
            # Получаем значение из .env только один раз
            referral_amount = float(os.getenv('REFERRAL_LEVEL1', 0))
            update_balance(referred_by, referral_amount)
        
        conn.commit()

def get_user(user_id: int) -> Optional[Dict]:
    """Получение данных пользователя"""
    with get_db() as conn:
        row = conn.execute(
            'SELECT * FROM users WHERE user_id = ?', (user_id,)
        ).fetchone()
        return dict(row) if row else None


def update_balance(user_id: int, amount: float):
    """Обновление баланса пользователя"""
    if amount == 0:
        return  # Нет смысла обновлять при нулевом изменении
    
    with get_db() as conn:
        conn.execute(
            'UPDATE users SET balance = balance + ? WHERE user_id = ?',
            (amount, user_id)
        )
        conn.commit()

def create_transaction(user_id: int, amount: float, type: str, status: str = 'pending') -> int:
    """Создание новой транзакции"""
    with get_db() as conn:
        cursor = conn.execute(
            'INSERT INTO transactions (user_id, amount, type, status) VALUES (?, ?, ?, ?)',
            (user_id, amount, type, status)
        )
        conn.commit()
        return cursor.lastrowid

def confirm_transaction(tx_id: int, admin_note: str = ''):
    """Подтверждение транзакции"""
    with get_db() as conn:
        conn.execute(
            'UPDATE transactions SET status = "confirmed", admin_note = ? WHERE id = ?',
            (admin_note, tx_id)
        )
        conn.commit()

def reject_transaction(tx_id: int, admin_note: str = ''):
    """Отмена транзакции"""
    with get_db() as conn:
        conn.execute(
            'UPDATE transactions SET status = "rejected", admin_note = ? WHERE id = ?',
            (admin_note, tx_id)
        )
        conn.commit()

def grant_access(user_id: int):
    """Предоставление доступа пользователю"""
    with get_db() as conn:
        conn.execute(
            'UPDATE users SET access_granted = 1, access_since = CURRENT_TIMESTAMP WHERE user_id = ?',
            (user_id,)
        )
        conn.commit()

def get_referral_stats(user_id: int) -> Dict[str, float]:
    """Получение статистики по рефералам"""
    with get_db() as conn:
        stats = conn.execute(
            '''SELECT level1_count, level2_count, earnings FROM referrals WHERE user_id = ?''',
            (user_id,)
        ).fetchone()
        
        if not stats:
            return {'level1': 0, 'level2': 0, 'earnings': 0.0}
        
        return {
            'level1': stats['level1_count'],
            'level2': stats['level2_count'],
            'earnings': stats['earnings']
        }

def get_user_transactions(user_id: int) -> List[Dict]:
    """Получение списка транзакций пользователя"""
    with get_db() as conn:
        return conn.execute(
            'SELECT * FROM transactions WHERE user_id = ? ORDER BY created_at DESC',
            (user_id,)
        ).fetchall()

def get_content() -> List[Dict]:
    """Получение контента"""
    with get_db() as conn:
        return conn.execute('SELECT * FROM content ORDER BY created_at DESC').fetchall()


def accept_agreement(user_id: int):
    """Фиксация принятия пользовательского соглашения"""
    with get_db() as conn:
        conn.execute(
            'INSERT OR REPLACE INTO user_agreement (user_id, accepted, accepted_at) VALUES (?, 1, CURRENT_TIMESTAMP)',
            (user_id,)
        )
        conn.commit()

def has_accepted_agreement(user_id: int) -> bool:
    """Проверка принятия соглашения пользователем"""
    with get_db() as conn:
        row = conn.execute(
            'SELECT accepted FROM user_agreement WHERE user_id = ?',
            (user_id,)
        ).fetchone()
        return bool(row) and row['accepted'] == 1
