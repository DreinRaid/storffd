import sqlite3
import os

DB_DIR = os.path.expanduser("~")
DATABASE_NAME = os.path.join(DB_DIR, "accounts.db")

def init_db():
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    # Таблица аккаунтов с привязкой к прокси и статусом
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            session_string TEXT NOT NULL,
            status TEXT DEFAULT 'unknown',
            proxy_id INTEGER,
            FOREIGN KEY (proxy_id) REFERENCES proxies (id)
        )
    """)
    # Таблица прокси
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS proxies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            proxy_url TEXT NOT NULL UNIQUE
        )
    """)
    conn.commit()
    conn.close()

# --- Функции для аккаунтов ---
def save_session(user_id, session_string):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO accounts (user_id, session_string) VALUES (?, ?)", (user_id, session_string))
    conn.commit()
    conn.close()

def get_all_accounts_by_user_id(user_id):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT a.id, a.session_string, a.status, p.proxy_url
        FROM accounts a
        LEFT JOIN proxies p ON a.proxy_id = p.id
        WHERE a.user_id = ?
    """, (user_id,))
    results = cursor.fetchall()
    conn.close()
    return results

def delete_account(account_id):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM accounts WHERE id = ?", (account_id,))
    conn.commit()
    conn.close()

def update_account_status(account_id, status):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("UPDATE accounts SET status = ? WHERE id = ?", (status, account_id))
    conn.commit()
    conn.close()

def assign_proxy_to_account(account_id, proxy_id):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("UPDATE accounts SET proxy_id = ? WHERE id = ?", (proxy_id, account_id))
    conn.commit()
    conn.close()

# --- Функции для прокси ---
def add_proxy(user_id, proxy_url):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO proxies (user_id, proxy_url) VALUES (?, ?)", (user_id, proxy_url))
        conn.commit()
    except sqlite3.IntegrityError:
        print(f"Прокси {proxy_url} уже существует.")
    finally:
        conn.close()

def delete_proxy(proxy_id):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    # Сначала отвязываем аккаунты от этого прокси
    cursor.execute("UPDATE accounts SET proxy_id = NULL WHERE proxy_id = ?", (proxy_id,))
    # Затем удаляем сам прокси
    cursor.execute("DELETE FROM proxies WHERE id = ?", (proxy_id,))
    conn.commit()
    conn.close()

def get_all_proxies_by_user_id(user_id):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT id, proxy_url FROM proxies WHERE user_id = ?", (user_id,))
    results = cursor.fetchall()
    conn.close()
    return results

def get_proxy_by_id(proxy_id):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT proxy_url FROM proxies WHERE id = ?", (proxy_id,))
    result = cursor.fetchone()
    conn.close()
    return result[0] if result else None

# --- ВОЗВРАЩАЕМ НЕДОСТАЮЩУЮ ФУНКЦИЮ ---
def get_account_count(user_id):
    """Возвращает количество аккаунтов для пользователя."""
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(id) FROM accounts WHERE user_id = ?", (user_id,))
    count = cursor.fetchone()
    conn.close()
    return count[0] if count else 0