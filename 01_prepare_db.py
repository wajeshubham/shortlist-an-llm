"""Step 1: create the food-delivery SQLite DB and fill it with realistic, reproducible fake data.

    python 01_prepare_db.py
"""
import random
import sqlite3
from datetime import date, datetime, timedelta

from config import DB_PATH
from schema import SCHEMA_SQL

rng = random.Random(42)  # fixed seed -> everyone gets the exact same data

CITIES = {"Bengaluru": 0.30, "Mumbai": 0.25, "Delhi": 0.20, "Hyderabad": 0.15, "Pune": 0.10}
CUISINES = ["North Indian", "South Indian", "Chinese", "Italian", "Biryani", "Fast Food", "Desserts", "Healthy"]
DISHES = {
    "North Indian": ["Butter Chicken", "Paneer Tikka", "Dal Makhani", "Naan Basket", "Chole Bhature", "Rajma Chawal", "Tandoori Platter", "Kadai Paneer"],
    "South Indian": ["Masala Dosa", "Idli Sambar", "Medu Vada", "Uttapam", "Filter Coffee", "Curd Rice", "Pongal", "Rava Dosa"],
    "Chinese": ["Hakka Noodles", "Manchurian", "Fried Rice", "Spring Rolls", "Chilli Chicken", "Hot & Sour Soup", "Dim Sum", "Schezwan Paneer"],
    "Italian": ["Margherita Pizza", "Penne Arrabbiata", "Lasagna", "Garlic Bread", "Tiramisu", "Pesto Pasta", "Farmhouse Pizza", "Risotto"],
    "Biryani": ["Chicken Biryani", "Veg Biryani", "Mutton Biryani", "Egg Biryani", "Raita", "Mirchi Ka Salan", "Paneer Biryani", "Kebab Platter"],
    "Fast Food": ["Cheeseburger", "Veg Burger", "French Fries", "Chicken Wings", "Hot Dog", "Onion Rings", "Milkshake", "Wrap Roll"],
    "Desserts": ["Chocolate Brownie", "Gulab Jamun", "Ice Cream Sundae", "Cheesecake", "Rasmalai", "Waffle", "Donut Box", "Kulfi"],
    "Healthy": ["Quinoa Bowl", "Greek Salad", "Grilled Chicken", "Smoothie Bowl", "Avocado Toast", "Protein Wrap", "Fruit Bowl", "Soup of the Day"],
}
NAME_A = ["Spice", "Royal", "Urban", "Golden", "Tasty", "Fresh", "Desi", "Smoky", "Happy", "Grand"]
NAME_B = ["Kitchen", "Bites", "Darbar", "Corner", "Express", "Junction", "House", "Tadka", "Table", "Cafe"]
FIRST = ["Aarav", "Diya", "Vihaan", "Ananya", "Kabir", "Ishita", "Rohan", "Meera", "Arjun", "Sara", "Neha", "Karan", "Priya", "Aditya", "Tara"]
LAST = ["Sharma", "Verma", "Reddy", "Iyer", "Khan", "Patel", "Nair", "Gupta", "Singh", "Mehta", "Das", "Joshi"]
PROMOS = ["WELCOME50", "FEAST20", "FREEDEL"]

SIGNUP_START, SIGNUP_END = date(2024, 1, 1), date(2025, 6, 30)
ORDER_START, ORDER_END = date(2025, 1, 1), date(2025, 12, 31)
N_CUSTOMERS, N_RESTAURANTS, N_RIDERS, N_ORDERS = 300, 40, 30, 6000

# Lunch (12-14) and dinner (19-22) peaks
HOUR_WEIGHTS = [1, 1, 0.5, 0.3, 0.3, 0.5, 1, 2, 3, 3, 4, 7, 10, 9, 5, 4, 4, 5, 8, 12, 14, 12, 7, 3]


def rand_date(start: date, end: date) -> date:
    return start + timedelta(days=rng.randint(0, (end - start).days))


def pick_city() -> str:
    return rng.choices(list(CITIES), weights=list(CITIES.values()))[0]


def make_customers():
    return [(i, f"{rng.choice(FIRST)} {rng.choice(LAST)}", pick_city(), str(rand_date(SIGNUP_START, SIGNUP_END)))
            for i in range(1, N_CUSTOMERS + 1)]


def make_restaurants():
    rows = []
    for i in range(1, N_RESTAURANTS + 1):
        city = list(CITIES)[(i - 1) % 5] if i <= 15 else pick_city()  # guarantee every city has restaurants
        rows.append((i, f"{rng.choice(NAME_A)} {rng.choice(NAME_B)} #{i}", city, rng.choice(CUISINES),
                     round(rng.uniform(3.2, 4.8), 1), 1 if rng.random() < 0.9 else 0))
    return rows


def make_menu(restaurants):
    rows, item_id = [], 1
    for rid, _, _, cuisine, _, _ in restaurants:
        for dish in rng.sample(DISHES[cuisine], rng.randint(6, 8)):
            category = rng.choices(["Starter", "Main", "Dessert", "Beverage"], weights=[2, 5, 1.5, 1.5])[0]
            rows.append((item_id, rid, dish, category, float(rng.randrange(80, 460, 10)), rng.randint(0, 1)))
            item_id += 1
    return rows


def make_riders():
    return [(i, f"{rng.choice(FIRST)} {rng.choice(LAST)}", list(CITIES)[(i - 1) % 5], str(rand_date(date(2023, 1, 1), date(2025, 6, 30))),
             rng.choices(["bike", "scooter", "ev_bike"], weights=[5, 3, 2])[0]) for i in range(1, N_RIDERS + 1)]


def make_orders(customers, restaurants, menu, riders):
    items_by_rest = {}
    for item in menu:
        items_by_rest.setdefault(item[1], []).append(item)
    rest_by_city, rider_by_city = {}, {}
    for r in restaurants:
        rest_by_city.setdefault(r[2], []).append(r)
    for r in riders:
        rider_by_city.setdefault(r[2], []).append(r)

    # Some customers order a lot, ~25 never order at all
    weights = [0 if i < 25 else rng.paretovariate(1.3) for i in range(N_CUSTOMERS)]
    rng.shuffle(weights)

    orders, order_items, reviews = [], [], []
    oi_id = rv_id = 1
    for order_id in range(1, N_ORDERS + 1):
        cust = rng.choices(customers, weights=weights)[0]
        city = cust[2]
        # Better-rated restaurants get more orders; inactive ones get far fewer
        pool = rest_by_city[city]
        rest = rng.choices(pool, weights=[(r[4] ** 3) * (1 if r[5] else 0.2) for r in pool])[0]
        rider = rng.choice(rider_by_city[city])

        day = rand_date(max(ORDER_START, date.fromisoformat(cust[3])), ORDER_END)
        hour = rng.choices(range(24), weights=HOUR_WEIGHTS)[0]
        placed = datetime(day.year, day.month, day.day, hour, rng.randint(0, 59), rng.randint(0, 59))

        # Delivery takes longer at dinner peak
        minutes = max(15, min(95, rng.gauss(32, 8) + (8 if 19 <= hour <= 21 else 0)))
        roll = rng.random()
        if roll < 0.07:
            status = "cancelled"
        elif roll < 0.10 or (minutes > 55 and rng.random() < 0.25):
            status = "refunded"
        else:
            status = "delivered"
        delivered = None if status == "cancelled" else str(placed + timedelta(minutes=minutes))
        rider_id = None if status == "cancelled" and rng.random() < 0.5 else rider[0]

        chosen = rng.sample(items_by_rest[rest[0]], rng.randint(1, min(4, len(items_by_rest[rest[0]]))))
        subtotal = 0.0
        for item in chosen:
            qty = rng.choices([1, 2, 3], weights=[6, 3, 1])[0]
            subtotal += qty * item[4]
            order_items.append((oi_id, order_id, item[0], qty, item[4]))
            oi_id += 1

        fee = rng.choice([0.0, 20.0, 30.0, 40.0])
        promo, discount = None, 0.0
        if rng.random() < 0.25:
            promo = rng.choice(PROMOS)
            discount = {"WELCOME50": 50.0, "FEAST20": round(subtotal * 0.2, 2), "FREEDEL": fee}[promo]
        total = round(max(subtotal + fee - discount, 0), 2)
        orders.append((order_id, cust[0], rest[0], rider_id, str(placed), delivered, status,
                       rng.choices(["upi", "card", "cash", "wallet"], weights=[5, 3, 1.5, 1])[0],
                       subtotal, fee, discount, total, promo))

        # Reviews: ~55% of non-cancelled orders; slow deliveries and refunds get worse ratings
        if status != "cancelled" and rng.random() < 0.55:
            if status == "refunded":
                rating = rng.choice([1, 1, 2])
            elif minutes > 50:
                rating = rng.choices([1, 2, 3, 4, 5], weights=[1, 3, 5, 4, 2])[0]
            else:
                rating = rng.choices([1, 2, 3, 4, 5], weights=[1, 2, 5, 12, 14])[0]
            comment = {1: "Terrible experience", 2: "Not great", 3: "Okay", 4: "Good food", 5: "Loved it!"}[rating]
            reviews.append((rv_id, order_id, rating, comment, str(datetime.fromisoformat(delivered) + timedelta(minutes=rng.randint(5, 240)))))
            rv_id += 1
    return orders, order_items, reviews


def main():
    DB_PATH.unlink(missing_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA_SQL)

    customers, restaurants = make_customers(), make_restaurants()
    menu, riders = make_menu(restaurants), make_riders()
    orders, order_items, reviews = make_orders(customers, restaurants, menu, riders)

    def insert(table, rows):
        conn.executemany(f"INSERT INTO {table} VALUES ({','.join('?' * len(rows[0]))})", rows)

    insert("customers", customers); insert("restaurants", restaurants); insert("menu_items", menu)
    insert("riders", riders); insert("orders", orders); insert("order_items", order_items); insert("reviews", reviews)
    conn.commit()

    print(f"Created {DB_PATH.name}")
    for table in ["customers", "restaurants", "menu_items", "riders", "orders", "order_items", "reviews"]:
        print(f"  {table:<12} {conn.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]:>6} rows")


if __name__ == "__main__":
    main()
