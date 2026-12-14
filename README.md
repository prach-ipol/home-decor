# Home Deckor

A home decor online store built entirely in Python: Flask serves both the backend and the
server-rendered pages (Jinja templates), and MongoDB stores the data.

## Run it

1. Make sure MongoDB is running on `localhost:27017`.
2. Install the dependencies, load the sample data, and start the site:

```
pip install -r requirements.txt
python seed.py
python app.py
```

3. Open http://127.0.0.1:5000

`seed.py` adds 18 sample products and an admin account. It is safe to run again.

## Admin

Sign in at http://127.0.0.1:5000/admin/login

- Email: `admin@homedeckor.com`
- Password: `Admin@12345`

This is a default password for local use. To choose your own, set `ADMIN_EMAIL` and
`ADMIN_PASSWORD` before the first `python seed.py`.

## Pages

| Page | Address |
| --- | --- |
| Home | `/` |
| Product listing (search, category filter, sort) | `/products` |
| Product page | `/product/<id>` |
| Register / sign in | `/register`, `/login` |
| Cart | `/cart/` |
| Checkout | `/checkout` |
| Orders and order tracking | `/orders`, `/orders/<id>` |
| Profile (details, address, password) | `/profile/` |
| Admin sign in | `/admin/login` |
| Admin dashboard | `/admin/` |
| Admin orders, products, customers | `/admin/orders`, `/admin/products`, `/admin/customers` |

## Settings

All optional, read from environment variables:

| Variable | Default |
| --- | --- |
| `MONGO_URI` | `mongodb://localhost:27017` |
| `MONGO_DB` | `home_deckor` |
| `SECRET_KEY` | generated once and saved in `instance/secret_key` |
| `PORT` | `5000` |
| `FLASK_DEBUG` | off (set to `1` for auto-reload while developing) |

## Layout

```
app.py          app setup, login/CSRF checks, error pages
config.py       settings
db.py           MongoDB connection and indexes
helpers.py      login guards, cart totals, formatting
seed.py         sample products + admin account
routes/         auth, shop, cart, orders, account (profile), admin
templates/      pages (admin pages in templates/admin)
static/css/     stylesheet
```

## Good to know

- Payment is a demo: "UPI / Card" marks the order as paid without charging anything.
- Product pictures are built-in illustrations. Add a photo URL to a product in the admin
  to show a real photo instead.
- The cart lives in the browser session, so it is per browser, not per account.
