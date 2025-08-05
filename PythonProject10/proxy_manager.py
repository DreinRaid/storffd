from urllib.parse import urlparse
import logging
from database import get_proxy_by_id

def parse_proxy_url(proxy_url):
    """Парсит URL прокси в словарь для Telethon."""
    if not proxy_url:
        return None
    try:
        parsed = urlparse(proxy_url)
        proxy_dict = {
            "scheme": parsed.scheme,
            "hostname": parsed.hostname,
            "port": parsed.port,
        }
        if parsed.username:
            proxy_dict["username"] = parsed.username
        if parsed.password:
            proxy_dict["password"] = parsed.password
        return proxy_dict
    except Exception as e:
        logging.error(f"Не удалось распарсить прокси-URL: {proxy_url} - {e}")
        return None

def get_proxy_for_account(proxy_id):
    """Получает и парсит прокси по его ID из базы данных."""
    if not proxy_id:
        return None
    proxy_url = get_proxy_by_id(proxy_id)
    return parse_proxy_url(proxy_url)