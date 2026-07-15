# Atlas Quill — Online Shop

Flask eCommerce store with product catalog, session cart, user authentication, and **Stripe Checkout** payments. Built in the spirit of [Wait But Why’s store](https://store.waitbutwhy.com/) as a Day 96–style portfolio project.

## Features

- Browse seeded products (books, prints, merch)
- Product detail pages with quantity
- Session-based shopping cart (add / update / remove)
- Register / login / logout (Flask-Login + hashed passwords)
- Checkout redirects to Stripe-hosted payment page
- Success & cancel pages after payment

## Setup

```bash
cd "Online shop"
python -m venv venv
# Windows Git Bash / macOS / Linux:
source venv/bin/activate
# Windows CMD: venv\Scripts\activate

pip install -r requirements.txt
cp .env.example .env
# Then edit .env with your Stripe test keys
```

### Stripe keys

1. Create a free account at [stripe.com](https://stripe.com)
2. Open [Test API keys](https://dashboard.stripe.com/test/apikeys)
3. Paste `Publishable key` and `Secret key` into `.env` (already created in the project root)

### Run

```bash
python main.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000)

## Test payment

Use Stripe’s test card:

| Field | Value |
|--------|--------|
| Number | `4242 4242 4242 4242` |
| Expiry | Any future date |
| CVC | Any 3 digits |

No real money is charged in test mode.

## Project layout

```
main.py              # App, models, routes, Stripe checkout
forms.py             # WTForms for auth + add-to-cart
templates/           # Jinja pages
static/css/style.css # Storefront styles
reflection.txt       # Assignment reflection
.env                 # Stripe keys and Flask secret (not committed)
```

## Notes

- Login is required before checkout (cart still works while logged out).
- Products are seeded into SQLite (`instance/shop.db`) on first run.
- Checkout creates a Stripe Checkout Session with line items from the cart, then redirects to Stripe.
