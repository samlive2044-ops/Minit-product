import os
import sqlite3
import threading
import time


class DB:
    def __init__(self, path):
        d = os.path.dirname(path)
        if d:
            os.makedirs(d, exist_ok=True)
        self.path = path
        self._lock = threading.Lock()
        self._c = sqlite3.connect(path, check_same_thread=False)
        self._c.row_factory = sqlite3.Row
        self._init()

    def _init(self):
        with self._lock:
            self._c.executescript("""
            CREATE TABLE IF NOT EXISTS users(
                user_id INTEGER PRIMARY KEY,
                lang TEXT,
                username TEXT,
                full_name TEXT,
                first_seen INTEGER
            );
            CREATE TABLE IF NOT EXISTS orders(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                status TEXT NOT NULL,
                price INTEGER NOT NULL,
                check_file_id TEXT,
                check_kind TEXT,
                created_at INTEGER,
                updated_at INTEGER,
                decided_by INTEGER
            );
            CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id);
            """)
            cols = {r[1] for r in self._c.execute("PRAGMA table_info(users)")}
            if "subscribed" not in cols:
                self._c.execute("ALTER TABLE users ADD COLUMN subscribed INTEGER DEFAULT 1")
            if "blocked" not in cols:
                self._c.execute("ALTER TABLE users ADD COLUMN blocked INTEGER DEFAULT 0")
            self._c.commit()

    # ---- users ----
    def upsert_user(self, user_id, username, full_name):
        with self._lock:
            row = self._c.execute("SELECT user_id FROM users WHERE user_id=?", (user_id,)).fetchone()
            if row:
                self._c.execute("UPDATE users SET username=?, full_name=?, blocked=0 WHERE user_id=?",
                                (username, full_name, user_id))
            else:
                self._c.execute("INSERT INTO users(user_id,lang,username,full_name,first_seen) VALUES(?,?,?,?,?)",
                                (user_id, None, username, full_name, int(time.time())))
            self._c.commit()

    def set_lang(self, user_id, lang):
        with self._lock:
            self._c.execute("UPDATE users SET lang=? WHERE user_id=?", (lang, user_id))
            self._c.commit()

    def set_subscribed(self, user_id, flag):
        with self._lock:
            self._c.execute("UPDATE users SET subscribed=? WHERE user_id=?", (1 if flag else 0, user_id))
            self._c.commit()

    def is_subscribed(self, user_id):
        u = self.get_user(user_id)
        return bool(u is None or u["subscribed"] is None or u["subscribed"])

    def mark_blocked(self, user_id):
        with self._lock:
            self._c.execute("UPDATE users SET blocked=1 WHERE user_id=?", (user_id,))
            self._c.commit()

    def recipients(self, segment):
        """segment: all | paid | unpaid. Only people who did not unsubscribe and did not block the bot."""
        q = "SELECT user_id FROM users WHERE COALESCE(subscribed,1)=1 AND COALESCE(blocked,0)=0"
        if segment == "paid":
            q += " AND user_id IN (SELECT user_id FROM orders WHERE status='paid')"
        elif segment == "unpaid":
            q += " AND user_id NOT IN (SELECT user_id FROM orders WHERE status='paid')"
        with self._lock:
            return [r[0] for r in self._c.execute(q).fetchall()]

    def revert_review(self, order_id):
        with self._lock:
            self._c.execute("UPDATE orders SET status='awaiting_check', updated_at=? WHERE id=? AND status='review'",
                            (int(time.time()), order_id))
            self._c.commit()

    def backup_to(self, path):
        with self._lock:
            dst = sqlite3.connect(path)
            try:
                self._c.backup(dst)
            finally:
                dst.close()

    def get_user(self, user_id):
        with self._lock:
            return self._c.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone()

    # ---- orders ----
    def has_paid(self, user_id):
        with self._lock:
            return self._c.execute("SELECT 1 FROM orders WHERE user_id=? AND status='paid'", (user_id,)).fetchone() is not None

    def open_order(self, user_id):
        with self._lock:
            return self._c.execute(
                "SELECT * FROM orders WHERE user_id=? AND status IN ('awaiting_check','review') ORDER BY id DESC LIMIT 1",
                (user_id,)).fetchone()

    def create_order(self, user_id, price):
        now = int(time.time())
        with self._lock:
            cur = self._c.execute(
                "INSERT INTO orders(user_id,status,price,created_at,updated_at) VALUES(?,?,?,?,?)",
                (user_id, "awaiting_check", price, now, now))
            self._c.commit()
            return cur.lastrowid

    def get_order(self, order_id):
        with self._lock:
            return self._c.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()

    def set_review(self, order_id, file_id, kind):
        with self._lock:
            cur = self._c.execute("UPDATE orders SET status='review', check_file_id=?, check_kind=?, updated_at=? WHERE id=? AND status='awaiting_check'",
                                  (file_id, kind, int(time.time()), order_id))
            self._c.commit()
            return cur.rowcount == 1

    def decide(self, order_id, approve, admin_id):
        """Only an order in 'review' can be decided. Returns True if this call changed it."""
        new = "paid" if approve else "awaiting_check"
        with self._lock:
            cur = self._c.execute(
                "UPDATE orders SET status=?, decided_by=?, updated_at=? WHERE id=? AND status='review'",
                (new, admin_id, int(time.time()), order_id))
            self._c.commit()
            return cur.rowcount == 1

    def stats(self):
        with self._lock:
            users = self._c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            paid = self._c.execute("SELECT COUNT(*), COALESCE(SUM(price),0) FROM orders WHERE status='paid'").fetchone()
            review = self._c.execute("SELECT COUNT(*) FROM orders WHERE status='review'").fetchone()[0]
            return {"users": users, "paid": paid[0], "revenue": paid[1], "review": review}

    def pending(self):
        with self._lock:
            return self._c.execute("SELECT * FROM orders WHERE status='review' ORDER BY id").fetchall()

    def size_mb(self):
        try:
            return os.path.getsize(self.path) / 1024 / 1024
        except OSError:
            return 0.0
