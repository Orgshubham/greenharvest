import sqlite3
import os

from flask import Flask, render_template, redirect, url_for, session, request
from database import create_database


app = Flask(__name__)

app.secret_key = "organic-farm-secret-key"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "organic_farm.db")

create_database()


# ================= HOME =================

@app.route("/")
def home():
    return render_template("index.html")


# ================= PRODUCTS =================

@app.route("/products")
def products():

    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, name, price, unit, emoji, stock, description
        FROM products
        ORDER BY id ASC
    """)

    products = cursor.fetchall()

    conn.close()

    return render_template(
        "products.html",
        products=products
    )


# ================= ADD TO CART =================

@app.route("/add-to-cart/<int:product_id>")
def add_to_cart(product_id):

    cart = session.get("cart", {})

    product_id = str(product_id)

    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    cursor.execute(
        "SELECT stock FROM products WHERE id = ?",
        (int(product_id),)
    )

    product = cursor.fetchone()

    conn.close()

    if not product:
        return redirect(url_for("products"))

    stock = product[0]
    current_quantity = cart.get(product_id, 0)

    if current_quantity < stock:
        cart[product_id] = current_quantity + 1

    session["cart"] = cart

    return redirect(url_for("products"))


# ================= REMOVE FROM CART =================

@app.route("/remove-from-cart/<int:product_id>")
def remove_from_cart(product_id):

    cart = session.get("cart", {})

    product_id = str(product_id)

    if product_id in cart:
        del cart[product_id]

    session["cart"] = cart

    return redirect(url_for("cart"))


# ================= CART =================

@app.route("/cart")
def cart():

    cart = session.get("cart", {})

    cart_items = []
    total = 0

    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    for product_id, quantity in cart.items():

        cursor.execute("""
            SELECT id, name, price, unit, emoji, stock, description
            FROM products
            WHERE id = ?
        """, (int(product_id),))

        product = cursor.fetchone()

        if product:

            subtotal = product["price"] * quantity

            cart_items.append({
                "product": product,
                "quantity": quantity,
                "subtotal": subtotal
            })

            total += subtotal

    conn.close()

    return render_template(
        "cart.html",
        cart_items=cart_items,
        total=total
    )


# ================= CHECKOUT =================

@app.route("/checkout", methods=["GET", "POST"])
def checkout():

    cart = session.get("cart", {})

    if not cart:
        return redirect(url_for("products"))

    total = 0

    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    for product_id, quantity in cart.items():

        cursor.execute("""
            SELECT price, stock
            FROM products
            WHERE id = ?
        """, (int(product_id),))

        product = cursor.fetchone()

        if product:

            if quantity > product["stock"]:
                conn.close()
                return "Sorry, some products are out of stock."

            total += product["price"] * quantity

    if request.method == "POST":

        name = request.form["name"].strip()
        phone = request.form["phone"].strip()
        address = request.form["address"].strip()

        if not name or not phone or not address:
            conn.close()

            return render_template(
                "checkout.html",
                total=total,
                error="Please fill all details."
            )

        # Save order
        cursor.execute("""
            INSERT INTO orders
            (name, phone, address, total)
            VALUES (?, ?, ?, ?)
        """, (
            name,
            phone,
            address,
            total
        ))

        order_id = cursor.lastrowid

        # Reduce stock
        for product_id, quantity in cart.items():

            cursor.execute("""
                UPDATE products
                SET stock = stock - ?
                WHERE id = ?
            """, (
                quantity,
                int(product_id)
            ))

        conn.commit()
        conn.close()

        order = {
            "id": order_id,
            "name": name,
            "phone": phone,
            "address": address,
            "total": total
        }

        session["last_order"] = order
        session["cart"] = {}

        return redirect(url_for("order_success"))

    conn.close()

    return render_template(
        "checkout.html",
        total=total
    )


# ================= ORDER SUCCESS =================

@app.route("/order-success")
def order_success():

    order = session.get("last_order")

    if not order:
        return redirect(url_for("products"))

    return render_template(
        "success.html",
        order=order
    )


# ================= ADMIN LOGIN =================

@app.route("/admin-login", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        if username == "admin" and password == "1234":

            session["admin_logged_in"] = True

            return redirect(url_for("admin"))

        return render_template(
            "admin_login.html",
            error="Wrong username or password"
        )

    return render_template("admin_login.html")


# ================= ADMIN LOGOUT =================

@app.route("/admin-logout")
def admin_logout():

    session.pop("admin_logged_in", None)

    return redirect(url_for("admin_login"))


# ================= ADMIN DASHBOARD =================

@app.route("/admin")
def admin():

    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Orders
    cursor.execute("""
        SELECT id, name, phone, address, total, status
        FROM orders
        ORDER BY id DESC
    """)

    orders = cursor.fetchall()

    # Products
    cursor.execute("""
        SELECT id, name, price, unit, emoji, stock, description
        FROM products
        ORDER BY id ASC
    """)

    products = cursor.fetchall()

    # Total sales
    cursor.execute("""
        SELECT COALESCE(SUM(total), 0)
        FROM orders
    """)

    total_sales = cursor.fetchone()[0]

    # Pending orders
    cursor.execute("""
        SELECT COUNT(*)
        FROM orders
        WHERE status = 'Pending'
    """)

    pending = cursor.fetchone()[0]

    # Total products
    cursor.execute("""
        SELECT COUNT(*)
        FROM products
    """)

    product_count = cursor.fetchone()[0]

    conn.close()

    return render_template(
        "admin.html",
        orders=orders,
        products=products,
        total_sales=total_sales,
        pending=pending,
        product_count=product_count
    )


# ================= UPDATE ORDER STATUS =================

@app.route(
    "/admin/update-status/<int:order_id>",
    methods=["POST"]
)
def update_status(order_id):

    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    status = request.form["status"]

    allowed_statuses = [
        "Pending",
        "Confirmed",
        "Delivered",
        "Cancelled"
    ]

    if status not in allowed_statuses:
        return redirect(url_for("admin"))

    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE orders
        SET status = ?
        WHERE id = ?
    """, (
        status,
        order_id
    ))

    conn.commit()
    conn.close()

    return redirect(url_for("admin"))


# ================= ADD PRODUCT =================

@app.route(
    "/admin/add-product",
    methods=["GET", "POST"]
)
def add_product():

    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    if request.method == "POST":

        name = request.form["name"].strip()
        price = float(request.form["price"])
        stock = int(request.form["stock"])
        description = request.form["description"].strip()

        unit = request.form.get("unit", "kg")
        emoji = request.form.get("emoji", "🌱")

        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO products
            (name, price, unit, emoji, stock, description)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            name,
            price,
            unit,
            emoji,
            stock,
            description
        ))

        conn.commit()
        conn.close()

        return redirect(url_for("admin"))

    return render_template(
        "add_product.html"
    )


# ================= EDIT PRODUCT =================

@app.route(
    "/admin/edit-product/<int:product_id>",
    methods=["GET", "POST"]
)
def edit_product(product_id):

    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    if request.method == "POST":

        name = request.form["name"].strip()
        price = float(request.form["price"])
        stock = int(request.form["stock"])
        description = request.form["description"].strip()

        unit = request.form.get("unit", "kg")
        emoji = request.form.get("emoji", "🌱")

        cursor.execute("""
            UPDATE products
            SET name = ?,
                price = ?,
                unit = ?,
                emoji = ?,
                stock = ?,
                description = ?
            WHERE id = ?
        """, (
            name,
            price,
            unit,
            emoji,
            stock,
            description,
            product_id
        ))

        conn.commit()
        conn.close()

        return redirect(url_for("admin"))

    cursor.execute("""
        SELECT *
        FROM products
        WHERE id = ?
    """, (
        product_id,
    ))

    product = cursor.fetchone()

    conn.close()

    if not product:
        return "Product not found"

    return render_template(
        "edit_product.html",
        product=product
    )


# ================= DELETE PRODUCT =================

# ---------------- DELETE PRODUCT ----------------

@app.route("/admin/delete-product/<int:product_id>", methods=["POST"])
def delete_product(product_id):

    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    cursor.execute(
        "DELETE FROM products WHERE id = ?",
        (product_id,)
    )

    conn.commit()
    conn.close()

    return redirect(url_for("admin"))


# ================= RUN SERVER =================

if __name__ == "__main__":
    app.run(debug=True)