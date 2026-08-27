import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "organic_farm.db")


def create_database():

    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            address TEXT NOT NULL,
            total REAL NOT NULL,
            status TEXT DEFAULT 'Pending'
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            price REAL NOT NULL,
            unit TEXT NOT NULL,
            emoji TEXT DEFAULT '🌱',
            stock INTEGER DEFAULT 0,
            description TEXT DEFAULT ''
        )
    """)

    products = [
        ("Organic Tomato", 60, "kg", "🍅", 50, "Fresh organic tomatoes"),
        ("Organic Potato", 40, "kg", "🥔", 50, "Fresh organic potatoes"),
        ("Organic Spinach", 30, "bunch", "🥬", 50, "Fresh organic spinach"),
        ("Organic Carrot", 70, "kg", "🥕", 50, "Fresh organic carrots"),
        ("Organic Rice", 90, "kg", "🌾", 50, "Organic farm rice"),
        ("Organic Apple", 160, "kg", "🍎", 50, "Fresh organic apples")
    ]

    for product in products:
        cursor.execute("""
            SELECT id FROM products
            WHERE name = ?
        """, (product[0],))

        if cursor.fetchone() is None:
            cursor.execute("""
                INSERT INTO products
                (name, price, unit, emoji, stock, description)
                VALUES (?, ?, ?, ?, ?, ?)
            """, product)

    conn.commit()
    conn.close()


if __name__ == "__main__":
    create_database()
    print("Database created successfully!")