import os
import pickle
import sqlite3
from pathlib import Path

from flask import Flask, Response, redirect, render_template, request, session


BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = Path(os.environ.get("DATABASE_PATH", BASE_DIR / "sales_insights.db"))

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-me-in-production")


def get_db_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    with get_db_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS sales (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                price REAL NOT NULL,
                cost REAL NOT NULL,
                country TEXT NOT NULL
            )
            """
        )


def query_all(query, params=()):
    with get_db_connection() as connection:
        rows = connection.execute(query, params).fetchall()
    return rows


def query_one(query, params=()):
    with get_db_connection() as connection:
        row = connection.execute(query, params).fetchone()
    return row


def execute_query(query, params=()):
    with get_db_connection() as connection:
        connection.execute(query, params)
        connection.commit()


try:
    with open(BASE_DIR / "model" / "sales_model.pkl", "rb") as model_file:
        model = pickle.load(model_file)
except Exception:
    model = None


init_db()


@app.route("/")
def home():
    return render_template("login.html", error=request.args.get("error"), message=request.args.get("message"))


@app.route("/register_page")
def register_page():
    return render_template("register.html", error=request.args.get("error"))


@app.route("/register", methods=["POST"])
def register():
    user = {
        "name": request.form["name"].strip(),
        "email": request.form["email"].strip().lower(),
        "password": request.form["password"],
    }

    if query_one("SELECT id FROM users WHERE email = ?", (user["email"],)):
        return redirect("/register_page?error=User+already+exists")

    execute_query(
        "INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
        (user["name"], user["email"], user["password"]),
    )
    return redirect("/?message=Account+created.+Please+log+in.")


@app.route("/login", methods=["POST"])
def login():
    email = request.form["email"].strip().lower()
    password = request.form["password"]

    user = query_one("SELECT email FROM users WHERE email = ? AND password = ?", (email, password))

    if not user:
        return redirect("/?error=Invalid+email+or+password")

    session["user"] = user["email"]
    return redirect("/dashboard")


@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect("/?error=Please+log+in+first")

    sales = query_all("SELECT id, product, quantity, price, cost, country FROM sales ORDER BY id DESC")

    total_sales = sum(s["quantity"] for s in sales)
    revenue = sum(s["price"] * s["quantity"] for s in sales)
    profit = sum((s["price"] - s["cost"]) * s["quantity"] for s in sales)
    products = len({s["product"] for s in sales})

    product_data = {}
    for sale in sales:
        product_data[sale["product"]] = product_data.get(sale["product"], 0) + sale["quantity"]

    country_data = {}
    for sale in sales:
        country_data[sale["country"]] = country_data.get(sale["country"], 0) + sale["quantity"]

    recent_sales = sales[:5]

    return render_template(
        "dashboard.html",
        total_sales=total_sales,
        revenue=round(revenue, 2),
        profit=round(profit, 2),
        products=products,
        product_labels=list(product_data.keys()),
        product_values=list(product_data.values()),
        country_labels=list(country_data.keys()),
        country_values=list(country_data.values()),
        recent_sales=recent_sales,
        prediction=session.pop("prediction", None),
    )


@app.route("/add_sales", methods=["POST"])
def add_sales():
    if "user" not in session:
        return redirect("/?error=Please+log+in+first")

    execute_query(
        "INSERT INTO sales (product, quantity, price, cost, country) VALUES (?, ?, ?, ?, ?)",
        (
            request.form["product"].strip(),
            int(request.form["quantity"]),
            float(request.form["price"]),
            float(request.form["cost"]),
            request.form["country"].strip(),
        ),
    )
    return redirect("/dashboard")


@app.route("/predict", methods=["POST"])
def predict():
    if "user" not in session:
        return redirect("/?error=Please+log+in+first")

    if model:
        day = int(request.form["day"])
        month = int(request.form["month"])
        year = int(request.form["year"])
        qty = int(request.form["quantity"])
        price = float(request.form["price"])

        pred = model.predict([[day, month, year, qty, price]])[0]
        session["prediction"] = round(float(pred), 2)
    else:
        session["prediction"] = "Model missing"

    return redirect("/dashboard")


@app.route("/export_csv")
def export_csv():
    if "user" not in session:
        return redirect("/?error=Please+log+in+first")

    sales = query_all("SELECT product, quantity, price, cost, country FROM sales ORDER BY id DESC")

    def generate():
        yield "Product,Quantity,Price,Cost,Country\n"
        for sale in sales:
            yield (
                f"{sale['product']},{sale['quantity']},{sale['price']},"
                f"{sale['cost']},{sale['country']}\n"
            )

    return Response(
        generate(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment;filename=sales.csv"},
    )


@app.route("/clear_data")
def clear_data():
    if "user" not in session:
        return redirect("/?error=Please+log+in+first")

    execute_query("DELETE FROM sales")
    return redirect("/dashboard")


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/?message=Logged+out+successfully")


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
