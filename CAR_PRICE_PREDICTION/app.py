from flask import Flask, render_template, request, redirect, session
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import pandas as pd
import pickle
import os

app = Flask(__name__)
app.secret_key = "your_secret_key_here"


# --------------------- LOAD MODEL + DATA -------------------------

model = pickle.load(open("LinearRegressionmodel.pkl", "rb"))
columns = pickle.load(open("columns.pkl", "rb"))
car_model = pickle.load(open("car_model.pkl", "rb"))

df = pd.read_csv("cleaned_car_data.csv")   # Your dataset
print("COLUMNS IN CSV → ", df.columns)
print("UNIQUE BRANDS → ", df[df.columns[0]].unique())
BRAND_COLUMN_NAME = df.columns[0]



# --------------------- DATABASE FUNCTIONS -------------------------

def get_db():
    conn = sqlite3.connect("users.db")
    conn.row_factory = sqlite3.Row
    return conn
@app.route("/")
def index():
    return redirect("/login")


# --------------------- HOME ROUTE -------------------------

@app.route("/home")
def home():
    if "user" not in session:
        return redirect("/login")

    brands = sorted(df[BRAND_COLUMN_NAME].unique())  # <-- CHANGED LINE
    return render_template("home.html", brands=brands)


# --------------------- LOGIN ROUTE -------------------------

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()

        if user and check_password_hash(user["password"], password):
            session["user"] = username
            return redirect("/home")

        return render_template("login.html", error="Invalid username or password")

    return render_template("login.html")


# --------------------- SIGNUP ROUTE -------------------------

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        name = request.form["name"]
        phone = request.form["phone"]
        email = request.form["email"]
        username = request.form["username"]
        password = generate_password_hash(request.form["password"])

        conn = get_db()

        try:
            conn.execute("INSERT INTO users (name, phone, email, username, password) VALUES (?, ?, ?, ?, ?)",
                         (name, phone, email, username, password))
            conn.commit()
            return redirect("/login")

        except:
            return render_template("signup.html", error="User already exists")

    return render_template("signup.html")

@app.route("/predict/<brand>", methods=["GET", "POST"])
def predict(brand):
    # require login (if you use session)
    if "user" not in session:
        return redirect("/login")

    # normalize incoming brand for comparison with dataframe
    brand = brand.lower()

    # Filter rows by brand (df likely uses 'brand' lowercase)
    brand_df = df[df[BRAND_COLUMN_NAME].str.lower() == brand]
    

    # year dropdown
    years = sorted(df["year"].unique(), reverse=True)

    # models list for dropdown (if brand_df empty leave empty)
    models = []
    if not brand_df.empty and "model" in brand_df.columns:
        models = sorted(brand_df["model"].unique())

    price = None

    if request.method == "POST":
        # get form inputs
        model_name = request.form.get("model")
        year = int(request.form.get("year"))
        kms = int(request.form.get("kms"))
        fuel = request.form.get("fuel")

        # Create sample DataFrame using the same column names you used when training
        # IMPORTANT: use the `columns` variable you loaded from columns.pkl (if available)
        # If you don't have `columns` variable, adjust the list to match your trained columns.
        sample = pd.DataFrame([[brand, model_name, year, kms, fuel]],
                              columns=["brand", "model", "year", "kms", "fuel"])

        # One-hot encode & reorder columns to match the model training
        sample = pd.get_dummies(sample)
        # If you have a `columns` list you saved when training use it. Example:
        try:
            sample = sample.reindex(columns=columns, fill_value=0)
        except Exception:
            # fallback: reindex using whatever `columns` variable exists or skip if not present
            pass

        # predict (catch exceptions)
        try:
            price = int(model.predict(sample)[0])
        except Exception as e:
            price = f"Prediction error: {e}"

    # render predict page
    return render_template("predict.html",
                           brand=brand,
                           models=models,
                           years=years,
                           price=price)

# --------------------- LOGOUT -------------------------

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# --------------------- RUN FLASK -------------------------

if __name__ == "__main__":
    app.run(debug=True)
