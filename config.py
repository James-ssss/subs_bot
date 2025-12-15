import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
# сюда впиши Telegram ID модераторов
MODERATOR_IDS = {7188942572}
# цена размещения (списывается при отправке в модерацию, затем либо публикация, либо возврат при отказе)
AD_PRICE = 50
