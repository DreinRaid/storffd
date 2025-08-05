from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uvicorn
import logging

# Импортируем наши функции из базы данных
from database import (
    get_all_accounts_by_user_id,
    get_all_proxies_by_user_id,
    add_proxy,
    delete_proxy,
    assign_proxy_to_account,
    update_account_status,
    delete_account as db_delete_account
)

# Настраиваем логирование
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Создаем приложение FastAPI
app = FastAPI()

# --- Модели данных для валидации ---
class ProxyData(BaseModel):
    user_id: int
    url: str

class AccountProxyAssign(BaseModel):
    user_id: int
    account_id: int
    proxy_id: int | None

# --- API эндпоинты ---

@app.get("/api/get_state/{user_id}")
async def get_state(user_id: int):
    """Отдает полное состояние для указанного пользователя."""
    try:
        accounts = get_all_accounts_by_user_id(user_id)
        proxies = get_all_proxies_by_user_id(user_id)
        return {
            "accounts": accounts,
            "proxies": proxies
        }
    except Exception as e:
        logging.error(f"Ошибка при получении состояния для user_id {user_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@app.post("/api/add_proxy")
async def handle_add_proxy(data: ProxyData):
    """Добавляет новый прокси."""
    try:
        add_proxy(data.user_id, data.url)
        return {"status": "ok", "message": f"Прокси {data.url} добавлен."}
    except Exception as e:
        logging.error(f"Ошибка при добавлении прокси: {e}")
        raise HTTPException(status_code=500, detail="Failed to add proxy")

@app.post("/api/assign_proxy")
async def handle_assign_proxy(data: AccountProxyAssign):
    """Привязывает прокси к аккаунту."""
    try:
        assign_proxy_to_account(data.account_id, data.proxy_id)
        return {"status": "ok", "message": "Прокси привязан."}
    except Exception as e:
        logging.error(f"Ошибка при привязке прокси: {e}")
        raise HTTPException(status_code=500, detail="Failed to assign proxy")

# --- Запуск сервера ---
if __name__ == "__main__":
    # Запускай этот файл, чтобы поднять сервер. Например: python web_server.py
    # Он будет доступен по адресу http://127.0.0.1:8000
    uvicorn.run(app, host="127.0.0.1", port=8000)