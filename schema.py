"""The database schema. It is used twice: to create the DB, and pasted into the model's prompt."""

SCHEMA_SQL = """
CREATE TABLE customers (
    customer_id  INTEGER PRIMARY KEY,
    name         TEXT,
    city         TEXT,      -- Bengaluru, Mumbai, Delhi, Hyderabad, Pune
    signup_date  TEXT       -- 'YYYY-MM-DD'
);

CREATE TABLE restaurants (
    restaurant_id INTEGER PRIMARY KEY,
    name          TEXT,
    city          TEXT,
    cuisine       TEXT,     -- e.g. 'North Indian', 'Chinese', 'Biryani'
    rating        REAL,     -- listing rating 1.0-5.0
    is_active     INTEGER   -- 1 = currently accepting orders, 0 = inactive
);

CREATE TABLE menu_items (
    item_id       INTEGER PRIMARY KEY,
    restaurant_id INTEGER REFERENCES restaurants(restaurant_id),
    name          TEXT,
    category      TEXT,     -- 'Starter', 'Main', 'Dessert', 'Beverage'
    price         REAL,
    is_veg        INTEGER   -- 1 = vegetarian, 0 = non-vegetarian
);

CREATE TABLE riders (
    rider_id     INTEGER PRIMARY KEY,
    name         TEXT,
    city         TEXT,
    joined_date  TEXT,      -- 'YYYY-MM-DD'
    vehicle      TEXT       -- 'bike', 'scooter', 'ev_bike'
);

CREATE TABLE orders (
    order_id       INTEGER PRIMARY KEY,
    customer_id    INTEGER REFERENCES customers(customer_id),
    restaurant_id  INTEGER REFERENCES restaurants(restaurant_id),
    rider_id       INTEGER REFERENCES riders(rider_id),  -- NULL if cancelled before pickup
    order_ts       TEXT,    -- 'YYYY-MM-DD HH:MM:SS' when the order was placed
    delivered_ts   TEXT,    -- 'YYYY-MM-DD HH:MM:SS', NULL if cancelled
    status         TEXT,    -- 'delivered', 'cancelled', 'refunded'
    payment_method TEXT,    -- 'upi', 'card', 'cash', 'wallet'
    subtotal       REAL,    -- sum of item prices
    delivery_fee   REAL,
    discount       REAL,
    total          REAL,    -- subtotal + delivery_fee - discount
    promo_code     TEXT     -- NULL if no promo used
);

CREATE TABLE order_items (
    order_item_id INTEGER PRIMARY KEY,
    order_id      INTEGER REFERENCES orders(order_id),
    item_id       INTEGER REFERENCES menu_items(item_id),
    qty           INTEGER,
    unit_price    REAL
);

CREATE TABLE reviews (
    review_id  INTEGER PRIMARY KEY,
    order_id   INTEGER REFERENCES orders(order_id),
    rating     INTEGER,     -- 1 to 5
    comment    TEXT,
    created_at TEXT         -- 'YYYY-MM-DD HH:MM:SS'
);
"""
