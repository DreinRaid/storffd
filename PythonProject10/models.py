from collections import defaultdict
from database import get_account_count

user_stats_db = defaultdict(lambda: {
    "uploaded_accounts": 0,
    "invited_users": 0,
    "published_stories": 0,
    "mentioned_users": 0,
    "comments_left": 0,
    "stories_viewed": 0,
    "reactions_put": 0,
    "tasks_completed": 0,
    "valid_accounts": 0,
    "working_accounts": 0,
    "invalid_accounts": 0,
    "spam_blocked_accounts": 0,
})

def get_user_stats(user_id):
    stats = user_stats_db[user_id]
    # Динамически подтягиваем актуальное количество аккаунтов
    actual_account_count = get_account_count(user_id)
    stats['uploaded_accounts'] = actual_account_count
    stats['valid_accounts'] = actual_account_count
    return stats