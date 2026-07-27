from app.db.pool import get_pool

async def init_db() -> None:

    pool = await get_pool()

    async with pool.acquire() as conn:

        #INIT USER TABLE
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                password_hash TEXT NOT NULL,
                name TEXT NOT NULL,
                department TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'student',
                created_at TIMESTAMP DEFAULT NOW()
            )
        """)

        #INIT SESSION TABLE
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                user_id TEXT PRIMARY KEY,
                messages JSONB,
                updated_at TIMESTAMP DEFAULT NOW()
            )
        """)

        await conn.execute("""
            CREATE TABLE IF NOT EXISTS kiosk_profiles (
                user_id TEXT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
                building_id INTEGER,
                building_name TEXT,
                bg_image_url TEXT,
                is_active BOOLEAN NOT NULL DEFAULT TRUE,
                updated_at TIMESTAMP DEFAULT NOW()
            )
        """)

        #INIT ACADEMIC_EVENTS TABLE (calendar)
        await conn.execute("""
        CREATE TABLE IF NOT EXISTS academic_events (
            calendar_type TEXT NOT NULL,
            from_date DATE NOT NULL,
            to_date DATE NOT NULL,
            comment TEXT NOT NULL
            )
        """)


        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_academic_events_type_date
            ON academic_events (calendar_type, from_date, to_date)
        """)

        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_academic_events_comment
            ON academic_events (comment)
        """)

        await conn.execute("""
            CREATE TABLE IF NOT EXISTS map_buildings (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                x INTEGER NOT NULL,
                y INTEGER NOT NULL,
                latitude DOUBLE PRECISION,
                longitude DOUBLE PRECISION,
                description TEXT,
                is_active BOOLEAN NOT NULL DEFAULT TRUE
            )
        """)

        await conn.execute("""
            CREATE TABLE IF NOT EXISTS map_building_aliases (
                building_id INTEGER NOT NULL REFERENCES map_buildings(id) ON DELETE CASCADE,
                alias TEXT NOT NULL,
                PRIMARY KEY (building_id, alias)
            )
        """)

        await conn.execute("""
            CREATE TABLE IF NOT EXISTS map_waypoints (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                x INTEGER NOT NULL,
                y INTEGER NOT NULL,
                is_active BOOLEAN NOT NULL DEFAULT TRUE
            )
        """)

        await conn.execute("""
            CREATE TABLE IF NOT EXISTS map_edges (
                id SERIAL PRIMARY KEY,
                from_id INTEGER NOT NULL,
                to_id INTEGER NOT NULL,
                is_active BOOLEAN NOT NULL DEFAULT TRUE
            )
        """)

        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_map_buildings_name
            ON map_buildings (name)
        """)

        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_map_building_aliases_alias
            ON map_building_aliases (alias)
        """)

        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_map_edges_from_to
            ON map_edges (from_id, to_id)
        """)

    print("[DB] initialized")
