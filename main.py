import os
from functools import wraps

import stripe
from dotenv import load_dotenv
from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import (
    LoginManager,
    UserMixin,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

from forms import AddToCartForm, LoginForm, RegisterForm

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"), override=True)

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY", "dev-secret-change-me")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///shop.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message_category = "info"


def refresh_stripe_key() -> str:
    """Reload Stripe secret from .env (keys change without a process restart)."""
    load_dotenv(os.path.join(BASE_DIR, ".env"), override=True)
    key = (os.getenv("STRIPE_SECRET_KEY") or "").strip()
    stripe.api_key = key
    return key


refresh_stripe_key()


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    orders = db.relationship("Order", backref="buyer", lazy=True)

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=False)
    price_cents = db.Column(db.Integer, nullable=False)
    image_url = db.Column(db.String(500), nullable=False)
    category = db.Column(db.String(50), nullable=False, default="Books")

    @property
    def price_display(self) -> str:
        return f"${self.price_cents / 100:.2f}"


class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    stripe_session_id = db.Column(db.String(255), unique=True, nullable=False)
    amount_total = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(50), nullable=False, default="pending")


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def get_cart() -> dict:
    return session.setdefault("cart", {})


def cart_count() -> int:
    return sum(int(qty) for qty in get_cart().values())


def cart_items():
    cart = get_cart()
    items = []
    total = 0
    for product_id, quantity in cart.items():
        product = db.session.get(Product, int(product_id))
        if not product:
            continue
        quantity = int(quantity)
        line_total = product.price_cents * quantity
        total += line_total
        items.append(
            {
                "product": product,
                "quantity": quantity,
                "line_total": line_total,
                "line_total_display": f"${line_total / 100:.2f}",
            }
        )
    return items, total


@app.context_processor
def inject_globals():
    return {
        "cart_count": cart_count(),
        "stripe_publishable_key": os.getenv("STRIPE_PUBLISHABLE_KEY", ""),
    }


def stripe_configured(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        key = refresh_stripe_key()
        if not key or not key.startswith("sk_"):
            flash(
                "Stripe is not configured. Add your test keys to a .env file "
                "(add STRIPE_SECRET_KEY and STRIPE_PUBLISHABLE_KEY to .env).",
                "error",
            )
            return redirect(url_for("cart"))
        return view(*args, **kwargs)

    return wrapped


SEED_PRODUCTS = [
    {
        "name": "How to Think About Time",
        "description": (
            "A long-form hardcover that maps the shape of a human life — "
            "from Tuesday morning to deep time. Essays, diagrams, and footnotes "
            "for people who stay up too late thinking."
        ),
        "price_cents": 2800,
        "image_url": (
            "https://images.unsplash.com/photo-1544947950-fa07a98d237f"
            "?auto=format&fit=crop&w=900&q=80"
        ),
        "category": "Books",
    },
    {
        "name": "The Civilization Starter Kit",
        "description": (
            "A field guide to the systems that run everything — markets, "
            "cities, power plants, and the quiet glue of institutions. "
            "Printed on heavy stock with pull-out charts."
        ),
        "price_cents": 3400,
        "image_url": (
            "https://images.unsplash.com/photo-1512820538055-76bdd5922d8d"
            "?auto=format&fit=crop&w=900&q=80"
        ),
        "category": "Books",
    },
    {
        "name": "Curiosity Wall Map (24×36)",
        "description": (
            "A museum-quality print of the store's signature long-view map: "
            "ideas stacked from the Big Bang to coffee tomorrow morning."
        ),
        "price_cents": 4200,
        "image_url": (
            "https://images.unsplash.com/photo-1456513080800-b6a157f58356"
            "?auto=format&fit=crop&w=900&q=80"
        ),
        "category": "Prints",
    },
    {
        "name": "Procrastination Field Notes",
        "description": (
            "A pocket notebook ruled for rabbit holes: half blank pages, "
            "half prompt lines so your tangents stay findable later."
        ),
        "price_cents": 1600,
        "image_url": (
            "https://images.unsplash.com/photo-1531346878377-a5be20888e57"
            "?auto=format&fit=crop&w=900&q=80"
        ),
        "category": "Stationery",
    },
    {
        "name": "Deep Work Desk Mat",
        "description": (
            "Cork-backed mat with a muted ink grid — room for a laptop, "
            "a mug, and one idea that refuses to leave."
        ),
        "price_cents": 3800,
        "image_url": (
            "https://images.unsplash.com/photo-1497366754035-f200968a6e72"
            "?auto=format&fit=crop&w=900&q=80"
        ),
        "category": "Desk",
    },
    {
        "name": "Signal vs Noise Mug",
        "description": (
            "Porcelain mug with a two-circle diagram on the side. "
            "Holds 12 oz of whatever keeps the thinking going."
        ),
        "price_cents": 2200,
        "image_url": (
            "https://images.unsplash.com/photo-1514228742587-6b1558fcca3d"
            "?auto=format&fit=crop&w=900&q=80"
        ),
        "category": "Merch",
    },
]


def seed_database() -> None:
    if Product.query.first():
        return
    for item in SEED_PRODUCTS:
        db.session.add(Product(**item))
    db.session.commit()


@app.route("/")
def home():
    products = Product.query.order_by(Product.id).all()
    return render_template("index.html", products=products)


@app.route("/product/<int:product_id>", methods=["GET", "POST"])
def product_detail(product_id):
    product = db.get_or_404(Product, product_id)
    form = AddToCartForm()
    if form.validate_on_submit():
        cart = get_cart()
        key = str(product.id)
        cart[key] = cart.get(key, 0) + form.quantity.data
        session["cart"] = cart
        session.modified = True
        flash(f"Added {form.quantity.data} × {product.name} to your cart.", "success")
        return redirect(url_for("cart"))
    return render_template("product.html", product=product, form=form)


@app.route("/cart")
def cart():
    items, total = cart_items()
    return render_template(
        "cart.html",
        items=items,
        total=total,
        total_display=f"${total / 100:.2f}",
    )


@app.route("/cart/add/<int:product_id>", methods=["POST"])
def add_to_cart(product_id):
    product = db.get_or_404(Product, product_id)
    cart = get_cart()
    key = str(product.id)
    cart[key] = cart.get(key, 0) + 1
    session["cart"] = cart
    session.modified = True
    flash(f"Added {product.name} to your cart.", "success")
    return redirect(request.referrer or url_for("home"))


@app.route("/cart/update/<int:product_id>", methods=["POST"])
def update_cart(product_id):
    quantity = request.form.get("quantity", type=int)
    cart = get_cart()
    key = str(product_id)
    if quantity is None or quantity < 1:
        cart.pop(key, None)
        flash("Item removed from cart.", "info")
    else:
        cart[key] = min(quantity, 20)
        flash("Cart updated.", "success")
    session["cart"] = cart
    session.modified = True
    return redirect(url_for("cart"))


@app.route("/cart/remove/<int:product_id>", methods=["POST"])
def remove_from_cart(product_id):
    cart = get_cart()
    cart.pop(str(product_id), None)
    session["cart"] = cart
    session.modified = True
    flash("Item removed from cart.", "info")
    return redirect(url_for("cart"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("home"))
    form = RegisterForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        if User.query.filter_by(email=email).first():
            flash("An account with that email already exists. Please log in.", "error")
            return redirect(url_for("login"))
        user = User(name=form.name.data.strip(), email=email)
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        login_user(user)
        flash("Welcome — your account is ready.", "success")
        return redirect(url_for("home"))
    return render_template("register.html", form=form)


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("home"))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.strip().lower()).first()
        if user and user.check_password(form.password.data):
            login_user(user)
            flash(f"Welcome back, {user.name}.", "success")
            next_page = request.args.get("next")
            return redirect(next_page or url_for("home"))
        flash("Invalid email or password.", "error")
    return render_template("login.html", form=form)


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("home"))


@app.route("/checkout", methods=["POST"])
@login_required
@stripe_configured
def checkout():
    items, total = cart_items()
    if not items:
        flash("Your cart is empty.", "error")
        return redirect(url_for("cart"))

    line_items = [
        {
            "price_data": {
                "currency": "usd",
                "product_data": {
                    "name": item["product"].name,
                    "description": item["product"].description[:500],
                    "images": [item["product"].image_url],
                },
                "unit_amount": item["product"].price_cents,
            },
            "quantity": item["quantity"],
        }
        for item in items
    ]

    try:
        checkout_session = stripe.checkout.Session.create(
            payment_method_types=["card"],
            mode="payment",
            customer_email=current_user.email,
            line_items=line_items,
            success_url=url_for("checkout_success", _external=True)
            + "?session_id={CHECKOUT_SESSION_ID}",
            cancel_url=url_for("checkout_cancel", _external=True),
            metadata={"user_id": str(current_user.id)},
        )
    except stripe.error.StripeError as exc:
        flash(f"Payment could not be started: {exc.user_message or str(exc)}", "error")
        return redirect(url_for("cart"))

    order = Order(
        user_id=current_user.id,
        stripe_session_id=checkout_session.id,
        amount_total=total,
        status="pending",
    )
    db.session.add(order)
    db.session.commit()
    return redirect(checkout_session.url, code=303)


@app.route("/checkout/success")
@login_required
def checkout_success():
    session_id = request.args.get("session_id")
    if session_id:
        order = Order.query.filter_by(stripe_session_id=session_id).first()
        if order and order.user_id == current_user.id:
            try:
                stripe_session = stripe.checkout.Session.retrieve(session_id)
                if stripe_session.payment_status == "paid":
                    order.status = "paid"
                    order.amount_total = stripe_session.amount_total or order.amount_total
                    db.session.commit()
            except stripe.error.StripeError:
                pass
    session["cart"] = {}
    session.modified = True
    flash("Payment successful. Thank you for your order.", "success")
    return render_template("success.html")


@app.route("/checkout/cancel")
@login_required
def checkout_cancel():
    flash("Checkout cancelled — your cart is still waiting.", "info")
    return render_template("cancel.html")


with app.app_context():
    db.create_all()
    seed_database()


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
