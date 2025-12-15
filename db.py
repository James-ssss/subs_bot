import aiosqlite
from datetime import datetime

DB_PATH = "bot.sqlite3"

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tg_id INTEGER UNIQUE NOT NULL,
            role TEXT NOT NULL DEFAULT 'user',
            contacts TEXT,
            is_subscribed INTEGER NOT NULL DEFAULT 1,
            balance INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS ads(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            text TEXT NOT NULL,
            price INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL,
            moderated_at TEXT,
            reject_reason TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS promo_codes(
            code TEXT PRIMARY KEY,
            amount INTEGER NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1,
            uses_left INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS transactions(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            amount INTEGER NOT NULL,
            type TEXT NOT NULL,
            meta TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        """)
        await db.commit()

async def now():
    return datetime.utcnow().isoformat()

async def get_user_by_tg(tg_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT id, tg_id, role, contacts, is_subscribed, balance FROM users WHERE tg_id=?", (tg_id,))
        return await cur.fetchone()

async def create_user_if_needed(tg_id: int, role: str = "user"):
    user = await get_user_by_tg(tg_id)
    if user:
        return user
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO users(tg_id, role, created_at) VALUES(?,?,?)",
            (tg_id, role, await now())
        )
        await db.commit()
    return await get_user_by_tg(tg_id)

async def set_role(tg_id: int, role: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET role=? WHERE tg_id=?", (role, tg_id))
        await db.commit()

async def update_contacts(tg_id: int, contacts: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET contacts=? WHERE tg_id=?", (contacts, tg_id))
        await db.commit()

async def add_balance(tg_id: int, amount: int, tx_type="admin_topup", meta=""):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET balance = balance + ? WHERE tg_id=?", (amount, tg_id))
        # tx
        cur = await db.execute("SELECT id FROM users WHERE tg_id=?", (tg_id,))
        row = await cur.fetchone()
        if row:
            await db.execute(
                "INSERT INTO transactions(user_id, amount, type, meta, created_at) VALUES(?,?,?,?,?)",
                (row[0], amount, tx_type, meta, await now())
            )
        await db.commit()

async def charge_balance(tg_id: int, amount: int, tx_type="ad_charge", meta=""):
    # amount positive -> списать
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT balance, id FROM users WHERE tg_id=?", (tg_id,))
        row = await cur.fetchone()
        if not row:
            return False, 0
        bal, user_id = row
        if bal < amount:
            return False, bal
        await db.execute("UPDATE users SET balance = balance - ? WHERE tg_id=?", (amount, tg_id))
        await db.execute(
            "INSERT INTO transactions(user_id, amount, type, meta, created_at) VALUES(?,?,?,?,?)",
            (user_id, -amount, tx_type, meta, await now())
        )
        await db.commit()
        return True, bal - amount

async def create_ad(tg_id: int, text: str, price: int):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT id FROM users WHERE tg_id=?", (tg_id,))
        user = await cur.fetchone()
        if not user:
            return None
        user_id = user[0]
        await db.execute(
            "INSERT INTO ads(user_id, text, price, status, created_at) VALUES(?,?,?,?,?)",
            (user_id, text, price, "pending", await now())
        )
        await db.commit()
        cur = await db.execute("SELECT last_insert_rowid()")
        ad_id = (await cur.fetchone())[0]
        return ad_id

async def pending_ads(limit=20):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("""
            SELECT ads.id, users.tg_id, ads.text, ads.price, ads.created_at
            FROM ads
            JOIN users ON users.id = ads.user_id
            WHERE ads.status='pending'
            ORDER BY ads.id ASC
            LIMIT ?
        """, (limit,))
        return await cur.fetchall()

async def set_ad_status(ad_id: int, status: str, reason: str | None = None):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            UPDATE ads
            SET status=?, moderated_at=?, reject_reason=?
            WHERE id=?
        """, (status, await now(), reason, ad_id))
        await db.commit()

async def get_ad(ad_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("""
            SELECT ads.id, users.tg_id, ads.text, ads.price, ads.status
            FROM ads
            JOIN users ON users.id = ads.user_id
            WHERE ads.id=?
        """, (ad_id,))
        return await cur.fetchone()

async def subscribed_users():
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT tg_id FROM users WHERE is_subscribed=1")
        rows = await cur.fetchall()
        return [r[0] for r in rows]

async def redeem_promo(tg_id: int, code: str):
    code = code.strip()
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT amount, is_active, uses_left FROM promo_codes WHERE code=?", (code,))
        row = await cur.fetchone()
        if not row:
            return False, "Промокод не найден"
        amount, is_active, uses_left = row
        if not is_active or uses_left <= 0:
            return False, "Промокод недействителен"
        await db.execute("UPDATE promo_codes SET uses_left = uses_left - 1 WHERE code=?", (code,))
        await db.execute("UPDATE users SET balance = balance + ? WHERE tg_id=?", (amount, tg_id))
        # tx
        cur2 = await db.execute("SELECT id FROM users WHERE tg_id=?", (tg_id,))
        u = await cur2.fetchone()
        if u:
            await db.execute(
                "INSERT INTO transactions(user_id, amount, type, meta, created_at) VALUES(?,?,?,?,?)",
                (u[0], amount, "promo", code, await now())
            )
        await db.commit()
        return True, amount
