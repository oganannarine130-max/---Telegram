import asyncpg
from config import DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD

class Database:
    def __init__(self):
        self.pool = None

    async def connect(self):
        self.pool = await asyncpg.create_pool(
            host=DB_HOST,
            port=DB_PORT,
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD,
            min_size=1,
            max_size=10
        )
        print("✅ Подключено к PostgreSQL")
        await self._ensure_gender_column()

    async def _ensure_gender_column(self):
        """Добавляет колонку gender в таблицу Antety, если её нет"""
        async with self.pool.acquire() as conn:
            try:
                await conn.execute("""
                    ALTER TABLE Antety ADD COLUMN IF NOT EXISTS gender VARCHAR(20)
                """)
                print("✅ Колонка gender добавлена (если её не было)")
            except Exception as e:
                print(f"Ошибка при добавлении колонки gender: {e}")

    async def close(self):
        if self.pool:
            await self.pool.close()

    # ========== ПОЛЬЗОВАТЕЛИ ==========
    async def get_user_by_tg(self, tg_id: int):
        async with self.pool.acquire() as conn:
            return await conn.fetchrow(
                "SELECT * FROM Polzovateli WHERE TelegramId = $1", tg_id
            )

    async def get_user_by_id(self, user_id: int):
        async with self.pool.acquire() as conn:
            return await conn.fetchrow(
                "SELECT Id, TelegramId FROM Polzovateli WHERE Id = $1", user_id
            )

    async def create_user(self, tg_id: int):
        async with self.pool.acquire() as conn:
            return await conn.fetchrow(
                "INSERT INTO Polzovateli (TelegramId) VALUES ($1) ON CONFLICT DO NOTHING RETURNING Id",
                tg_id
            )

    async def deactivate_profile(self, user_id: int):
        async with self.pool.acquire() as conn:
            await conn.execute(
                "UPDATE Polzovateli SET AntetaAktivna = FALSE WHERE Id = $1", user_id
            )

    # ========== МОДЕРАЦИЯ ==========
    async def is_user_verified(self, user_id: int):
        async with self.pool.acquire() as conn:
            row = await conn.fetchval(
                "SELECT IsVerified FROM Polzovateli WHERE Id = $1", user_id
            )
            return row or False

    async def create_moderation_request(self, user_id: int, photo_url: str):
        async with self.pool.acquire() as conn:
            return await conn.fetchrow(
                "INSERT INTO ModerationRequests (UserId, StudentCardPhoto) VALUES ($1, $2) RETURNING Id",
                user_id, photo_url
            )

    async def get_pending_moderation_requests(self):
        async with self.pool.acquire() as conn:
            return await conn.fetch(
                "SELECT * FROM ModerationRequests WHERE Status = 'pending' ORDER BY CreatedAt"
            )

    async def get_moderation_request_by_user(self, user_id: int):
        async with self.pool.acquire() as conn:
            return await conn.fetchrow(
                "SELECT * FROM ModerationRequests WHERE UserId = $1 AND Status = 'pending'",
                user_id
            )

    async def approve_moderation(self, request_id: int, moderator_tg_id: int):
        async with self.pool.acquire() as conn:
            async with conn.transaction():
                moderator = await conn.fetchrow(
                    "SELECT Id FROM Polzovateli WHERE TelegramId = $1", moderator_tg_id
                )
                if not moderator:
                    print(f"Модератор с TelegramId {moderator_tg_id} не найден в таблице Polzovateli")
                    return None
                
                moderator_db_id = moderator["id"]
                
                await conn.execute(
                    "UPDATE ModerationRequests SET Status = 'approved', ModeratedBy = $1, ModeratedAt = NOW() WHERE Id = $2",
                    moderator_db_id, request_id
                )
                req = await conn.fetchrow("SELECT UserId FROM ModerationRequests WHERE Id = $1", request_id)
                if req:
                    await conn.execute(
                        "UPDATE Polzovateli SET IsVerified = TRUE WHERE Id = $1",
                        req["userid"]
                    )
                    return req["userid"]
        return None

    async def reject_moderation(self, request_id: int, moderator_tg_id: int, comment: str = None):
        async with self.pool.acquire() as conn:
            async with conn.transaction():
                moderator = await conn.fetchrow(
                    "SELECT Id FROM Polzovateli WHERE TelegramId = $1", moderator_tg_id
                )
                if not moderator:
                    print(f"Модератор с TelegramId {moderator_tg_id} не найден в таблице Polzovateli")
                    return
                
                moderator_db_id = moderator["id"]
                
                await conn.execute(
                    "UPDATE ModerationRequests SET Status = 'rejected', ModeratedBy = $1, Comment = $2, ModeratedAt = NOW() WHERE Id = $3",
                    moderator_db_id, comment, request_id
                )

    # ========== АНКЕТЫ ==========
    async def get_profile(self, user_id: int):
        async with self.pool.acquire() as conn:
            return await conn.fetchrow("""
                SELECT a.*, f.Nazvanie as FacultetNazvanie 
                FROM Antety a
                LEFT JOIN Facultety f ON f.Id = a.FacultetId
                WHERE a.PolzovatelId = $1
            """, user_id)

    async def save_profile(self, user_id: int, name: str, age: int, course: int, 
                           faculty_id: int, photo_url: str, about: str = None, gender: str = None):
        async with self.pool.acquire() as conn:
            return await conn.execute("""
                INSERT INTO Antety (PolzovatelId, Imya, Vozrast, Kurs, FacultetId, SsilkaNaFoto, OSele, gender, AntetaZapolnena)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, TRUE)
                ON CONFLICT (PolzovatelId) DO UPDATE SET
                    Imya = $2, Vozrast = $3, Kurs = $4, FacultetId = $5, 
                    SsilkaNaFoto = $6, OSele = $7, gender = $8, AntetaZapolnena = TRUE, DataObnovleniya = NOW()
            """, user_id, name, age, course, faculty_id, photo_url, about, gender)

    # ========== ФАКУЛЬТЕТЫ ==========
    async def get_faculties(self):
        async with self.pool.acquire() as conn:
            return await conn.fetch("SELECT Id, Nazvanie FROM Facultety ORDER BY Nazvanie")

    async def get_faculty_id_by_name(self, name: str):
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow("SELECT Id FROM Facultety WHERE Nazvanie = $1", name)
            return row["id"] if row else None

    # ========== ЛАЙКИ ==========
    async def check_mutual_like(self, user1_id: int, user2_id: int):
        async with self.pool.acquire() as conn:
            return await conn.fetchval("""
                SELECT EXISTS(
                    SELECT 1 FROM Layki 
                    WHERE OtPolzovatelyaId = $1 AND PolzovatelyuId = $2 AND TipOtsenki = 'like'
                )
            """, user1_id, user2_id)

    async def get_likes_count(self, user_id: int):
        async with self.pool.acquire() as conn:
            return await conn.fetchval(
                "SELECT COUNT(*) FROM Layki WHERE PolzovatelyuId = $1 AND TipOtsenki = 'like'",
                user_id
            )

    async def get_unseen_likes_count(self, user_id: int):
        """Получает количество непросмотренных лайков пользователя"""
        async with self.pool.acquire() as conn:
            return await conn.fetchval("""
                SELECT COUNT(DISTINCT l.Id)
                FROM Layki l
                WHERE l.PolzovatelyuId = $1 
                  AND l.TipOtsenki = 'like'
                  AND NOT EXISTS (
                      SELECT 1 FROM PropuschennyeAntety p 
                      WHERE p.PolzovatelId = $1 
                        AND p.PropuschennyyPolzovatelId = l.OtPolzovatelyaId
                  )
            """, user_id)

    async def get_user_gender(self, user_id: int):
        """Получает пол пользователя из анкеты"""
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow("""
                SELECT gender FROM Antety WHERE PolzovatelId = $1
            """, user_id)
            return row["gender"] if row else None

    async def add_like(self, from_user_id: int, to_user_id: int):
        async with self.pool.acquire() as conn:
            async with conn.transaction():
                await conn.execute(
                    "INSERT INTO Layki (OtPolzovatelyaId, PolzovatelyuId, TipOtsenki) VALUES ($1, $2, 'like') ON CONFLICT DO NOTHING",
                    from_user_id, to_user_id
                )
                await conn.execute(
                    "DELETE FROM PropuschennyeAntety WHERE PolzovatelId = $1 AND PropuschennyyPolzovatelId = $2",
                    from_user_id, to_user_id
                )

    async def add_dislike(self, from_user_id: int, to_user_id: int):
        async with self.pool.acquire() as conn:
            async with conn.transaction():
                await conn.execute(
                    "INSERT INTO Layki (OtPolzovatelyaId, PolzovatelyuId, TipOtsenki) VALUES ($1, $2, 'dislike') ON CONFLICT DO NOTHING",
                    from_user_id, to_user_id
                )
                await conn.execute(
                    "DELETE FROM PropuschennyeAntety WHERE PolzovatelId = $1 AND PropuschennyyPolzovatelId = $2",
                    from_user_id, to_user_id
                )

    async def add_skip(self, user_id: int, skipped_id: int):
        async with self.pool.acquire() as conn:
            await conn.execute(
                "INSERT INTO PropuschennyeAntety (PolzovatelId, PropuschennyyPolzovatelId) VALUES ($1, $2) ON CONFLICT DO NOTHING",
                user_id, skipped_id
            )

    async def clear_skips(self, user_id: int):
        async with self.pool.acquire() as conn:
            await conn.execute(
                "DELETE FROM PropuschennyeAntety WHERE PolzovatelId = $1", user_id
            )

    async def get_random_profile(self, current_user_id: int):
        async with self.pool.acquire() as conn:
            return await conn.fetchrow("""
                SELECT a.*, p.TelegramId, f.Nazvanie as FacultetNazvanie
                FROM Antety a
                JOIN Polzovateli p ON p.Id = a.PolzovatelId
                LEFT JOIN Facultety f ON f.Id = a.FacultetId
                WHERE p.AntetaAktivna = TRUE
                  AND p.Zablokirovan = FALSE
                  AND p.IsVerified = TRUE
                  AND a.PolzovatelId != $1
                  AND a.PolzovatelId NOT IN (SELECT PolzovatelyuId FROM Layki WHERE OtPolzovatelyaId = $1)
                  AND a.PolzovatelId NOT IN (SELECT PropuschennyyPolzovatelId FROM PropuschennyeAntety WHERE PolzovatelId = $1)
                ORDER BY RANDOM()
                LIMIT 1
            """, current_user_id)

    async def create_chat(self, user1_id: int, user2_id: int):
        async with self.pool.acquire() as conn:
            chat = await conn.fetchrow(
                "INSERT INTO Chaty (Uchastnik1Id, Uchastnik2Id) VALUES ($1, $2) ON CONFLICT DO NOTHING RETURNING Id",
                user1_id, user2_id
            )
            if not chat:
                chat = await conn.fetchrow(
                    "SELECT Id FROM Chaty WHERE (Uchastnik1Id = $1 AND Uchastnik2Id = $2) OR (Uchastnik1Id = $2 AND Uchastnik2Id = $1)",
                    user1_id, user2_id
                )
            return chat["id"] if chat else None

    async def save_message(self, chat_id: int, from_user_id: int, text: str):
        async with self.pool.acquire() as conn:
            return await conn.execute(
                "INSERT INTO Soobscheniya (ChatId, OtPolzovatelyaId, Tekst) VALUES ($1, $2, $3)",
                chat_id, from_user_id, text
            )


# Создаём экземпляр базы данных
db = Database()