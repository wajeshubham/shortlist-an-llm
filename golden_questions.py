"""Hand-written golden dataset: (question, reference SQL) pairs, tagged by difficulty.

`ordered=True` means row order matters (the question asks for a ranking / sorted output).
The data covers calendar year 2025.
"""

def q(difficulty, question, sql, ordered=False):
    return {"difficulty": difficulty, "question": question, "sql": " ".join(sql.split()), "ordered": ordered}


GOLDEN = [
    # ------------------------------------------------------------------ EASY
    q("easy", "How many orders were placed in total?",
      "SELECT COUNT(*) FROM orders"),
    q("easy", "How many customers are from Bengaluru?",
      "SELECT COUNT(*) FROM customers WHERE city = 'Bengaluru'"),
    q("easy", "How many restaurants are currently active?",
      "SELECT COUNT(*) FROM restaurants WHERE is_active = 1"),
    q("easy", "What is the total revenue (sum of order totals) from delivered orders?",
      "SELECT ROUND(SUM(total), 2) FROM orders WHERE status = 'delivered'"),
    q("easy", "How many vegetarian menu items are there?",
      "SELECT COUNT(*) FROM menu_items WHERE is_veg = 1"),
    q("easy", "How many orders were cancelled?",
      "SELECT COUNT(*) FROM orders WHERE status = 'cancelled'"),
    q("easy", "What is the average review rating across all reviews, rounded to 2 decimals?",
      "SELECT ROUND(AVG(rating), 2) FROM reviews"),
    q("easy", "How many riders use a scooter?",
      "SELECT COUNT(*) FROM riders WHERE vehicle = 'scooter'"),
    q("easy", "How many distinct cuisines do the restaurants serve?",
      "SELECT COUNT(DISTINCT cuisine) FROM restaurants"),
    q("easy", "What is the price of the most expensive menu item?",
      "SELECT MAX(price) FROM menu_items"),
    q("easy", "How many orders were paid using UPI?",
      "SELECT COUNT(*) FROM orders WHERE payment_method = 'upi'"),
    q("easy", "How many orders used the promo code WELCOME50?",
      "SELECT COUNT(*) FROM orders WHERE promo_code = 'WELCOME50'"),
    q("easy", "How many customers signed up in 2025?",
      "SELECT COUNT(*) FROM customers WHERE strftime('%Y', signup_date) = '2025'"),
    q("easy", "How many reviews gave a rating of 1?",
      "SELECT COUNT(*) FROM reviews WHERE rating = 1"),
    q("easy", "What is the total delivery fee collected on delivered orders?",
      "SELECT ROUND(SUM(delivery_fee), 2) FROM orders WHERE status = 'delivered'"),

    # ---------------------------------------------------------------- MEDIUM
    q("medium", "Top 5 restaurants by revenue from delivered orders. Show restaurant name and total revenue (rounded to 2 decimals), highest first.",
      """SELECT r.name, ROUND(SUM(o.total), 2) FROM orders o JOIN restaurants r ON r.restaurant_id = o.restaurant_id
         WHERE o.status = 'delivered' GROUP BY r.restaurant_id ORDER BY SUM(o.total) DESC LIMIT 5""", ordered=True),
    q("medium", "How many delivered orders did the restaurants in each city receive? Show city and order count.",
      """SELECT r.city, COUNT(*) FROM orders o JOIN restaurants r ON r.restaurant_id = o.restaurant_id
         WHERE o.status = 'delivered' GROUP BY r.city"""),
    q("medium", "What is the average order total of delivered orders for each payment method, rounded to 2 decimals?",
      "SELECT payment_method, ROUND(AVG(total), 2) FROM orders WHERE status = 'delivered' GROUP BY payment_method"),
    q("medium", "What percentage of all orders were cancelled? Round to 2 decimals.",
      "SELECT ROUND(100.0 * SUM(status = 'cancelled') / COUNT(*), 2) FROM orders"),
    q("medium", "How many orders were placed in each month? Show the month as YYYY-MM and the order count.",
      "SELECT strftime('%Y-%m', order_ts), COUNT(*) FROM orders GROUP BY 1"),
    q("medium", "Which cuisine generated the highest revenue from delivered orders? Return only the cuisine name.",
      """SELECT r.cuisine FROM orders o JOIN restaurants r ON r.restaurant_id = o.restaurant_id
         WHERE o.status = 'delivered' GROUP BY r.cuisine ORDER BY SUM(o.total) DESC LIMIT 1"""),
    q("medium", "Who are the top 3 customers by total spend on delivered orders? Show customer name and total spend (rounded to 2 decimals), highest first.",
      """SELECT c.name, ROUND(SUM(o.total), 2) FROM orders o JOIN customers c ON c.customer_id = o.customer_id
         WHERE o.status = 'delivered' GROUP BY c.customer_id ORDER BY SUM(o.total) DESC LIMIT 3""", ordered=True),
    q("medium", "Which hour of the day (0-23) has the most orders placed? Return only the hour number.",
      "SELECT CAST(strftime('%H', order_ts) AS INTEGER) FROM orders GROUP BY 1 ORDER BY COUNT(*) DESC LIMIT 1"),
    q("medium", "What is the average review rating for each restaurant cuisine, rounded to 2 decimals? Show cuisine and average rating.",
      """SELECT r.cuisine, ROUND(AVG(rv.rating), 2) FROM reviews rv
         JOIN orders o ON o.order_id = rv.order_id JOIN restaurants r ON r.restaurant_id = o.restaurant_id GROUP BY r.cuisine"""),
    q("medium", "List the names of restaurants that have at least 40 reviews and an average review rating below 3.8.",
      """SELECT r.name FROM reviews rv JOIN orders o ON o.order_id = rv.order_id
         JOIN restaurants r ON r.restaurant_id = o.restaurant_id
         GROUP BY r.restaurant_id HAVING COUNT(*) >= 40 AND AVG(rv.rating) < 3.8"""),
    q("medium", "How much total discount was given for each promo code? Show promo code and total discount, ignoring orders without a promo.",
      "SELECT promo_code, ROUND(SUM(discount), 2) FROM orders WHERE promo_code IS NOT NULL GROUP BY promo_code"),
    q("medium", "What is the average delivery time in minutes for delivered orders (delivered_ts minus order_ts)? Round to 2 decimals.",
      "SELECT ROUND(AVG((julianday(delivered_ts) - julianday(order_ts)) * 24 * 60), 2) FROM orders WHERE status = 'delivered'"),
    q("medium", "How many refunded orders were there for each payment method?",
      "SELECT payment_method, COUNT(*) FROM orders WHERE status = 'refunded' GROUP BY payment_method"),
    q("medium", "How many menu items are there in each category?",
      "SELECT category, COUNT(*) FROM menu_items GROUP BY category"),
    q("medium", "How many distinct riders completed at least one delivered order in March 2025?",
      "SELECT COUNT(DISTINCT rider_id) FROM orders WHERE status = 'delivered' AND strftime('%Y-%m', order_ts) = '2025-03'"),
    q("medium", "Top 5 menu items by total quantity sold across all orders. Show item name, restaurant name and total quantity, highest first.",
      """SELECT m.name, r.name, SUM(oi.qty) FROM order_items oi JOIN menu_items m ON m.item_id = oi.item_id
         JOIN restaurants r ON r.restaurant_id = m.restaurant_id GROUP BY m.item_id ORDER BY SUM(oi.qty) DESC LIMIT 5""", ordered=True),
    q("medium", "What was the revenue from delivered orders in each month of Q1 2025 (Jan-Mar)? Show month as YYYY-MM and revenue rounded to 2 decimals.",
      """SELECT strftime('%Y-%m', order_ts), ROUND(SUM(total), 2) FROM orders
         WHERE status = 'delivered' AND strftime('%Y-%m', order_ts) IN ('2025-01', '2025-02', '2025-03') GROUP BY 1"""),
    q("medium", "How many customers have never placed an order?",
      "SELECT COUNT(*) FROM customers WHERE customer_id NOT IN (SELECT customer_id FROM orders)"),
    q("medium", "On average, how many items (total quantity) does an order contain? Round to 2 decimals.",
      "SELECT ROUND(1.0 * SUM(qty) / COUNT(DISTINCT order_id), 2) FROM order_items"),
    q("medium", "What is the average total of delivered orders placed on Saturdays or Sundays? Round to 2 decimals.",
      "SELECT ROUND(AVG(total), 2) FROM orders WHERE status = 'delivered' AND strftime('%w', order_ts) IN ('0', '6')"),

    # ------------------------------------------------------------------ HARD
    q("hard", "For each restaurant city, which restaurant earned the most revenue from delivered orders? Show city and restaurant name.",
      """WITH rev AS (SELECT r.city, r.name, SUM(o.total) AS t FROM orders o JOIN restaurants r ON r.restaurant_id = o.restaurant_id
                    WHERE o.status = 'delivered' GROUP BY r.restaurant_id),
              ranked AS (SELECT city, name, RANK() OVER (PARTITION BY city ORDER BY t DESC) AS rk FROM rev)
         SELECT city, name FROM ranked WHERE rk = 1"""),
    q("hard", "Show the cumulative (running total) revenue from delivered orders by month, as month (YYYY-MM) and running total rounded to 2 decimals, in month order.",
      """WITH m AS (SELECT strftime('%Y-%m', order_ts) AS month, SUM(total) AS rev FROM orders WHERE status = 'delivered' GROUP BY 1)
         SELECT month, ROUND(SUM(rev) OVER (ORDER BY month), 2) FROM m ORDER BY month""", ordered=True),
    q("hard", "Among customers who have placed at least one order, what percentage placed more than one order? Round to 2 decimals.",
      "SELECT ROUND(100.0 * SUM(n > 1) / COUNT(*), 2) FROM (SELECT COUNT(*) AS n FROM orders GROUP BY customer_id)"),
    q("hard", "How many customers placed their very first order in January 2025?",
      """SELECT COUNT(*) FROM (SELECT customer_id FROM orders GROUP BY customer_id
                              HAVING strftime('%Y-%m', MIN(order_ts)) = '2025-01')"""),
    q("hard", "List the names of restaurants whose average delivery time (in minutes, delivered orders only) is higher than the overall average delivery time of all delivered orders.",
      """WITH t AS (SELECT o.restaurant_id, (julianday(o.delivered_ts) - julianday(o.order_ts)) * 24 * 60 AS mins
                  FROM orders o WHERE o.status = 'delivered')
         SELECT r.name FROM t JOIN restaurants r ON r.restaurant_id = t.restaurant_id
         GROUP BY r.restaurant_id HAVING AVG(t.mins) > (SELECT AVG(mins) FROM t)"""),
    q("hard", "For each rider city, what is the highest number of delivered orders completed by any single rider? Show city and that count.",
      """SELECT city, MAX(n) FROM (SELECT rd.city, COUNT(*) AS n FROM orders o JOIN riders rd ON rd.rider_id = o.rider_id
                                   WHERE o.status = 'delivered' GROUP BY rd.rider_id) GROUP BY city"""),
    q("hard", "Among delivered orders, by what percentage is the average order total higher for orders that used a promo code compared to orders without one? Round to 2 decimals (negative if lower).",
      """WITH a AS (SELECT AVG(CASE WHEN promo_code IS NOT NULL THEN total END) AS p,
                         AVG(CASE WHEN promo_code IS NULL THEN total END) AS n FROM orders WHERE status = 'delivered')
         SELECT ROUND(100.0 * (p - n) / n, 2) FROM a"""),
    q("hard", "How many customers have ordered from at least 3 different cuisines?",
      """SELECT COUNT(*) FROM (SELECT o.customer_id FROM orders o JOIN restaurants r ON r.restaurant_id = o.restaurant_id
                              GROUP BY o.customer_id HAVING COUNT(DISTINCT r.cuisine) >= 3)"""),
    q("hard", "What percentage of total delivered-order revenue comes from the top 3 restaurants by revenue? Round to 2 decimals.",
      """WITH rev AS (SELECT restaurant_id, SUM(total) AS t FROM orders WHERE status = 'delivered' GROUP BY restaurant_id)
         SELECT ROUND(100.0 * (SELECT SUM(t) FROM (SELECT t FROM rev ORDER BY t DESC LIMIT 3)) / (SELECT SUM(t) FROM rev), 2)"""),
    q("hard", "For each restaurant city, what percentage of delivered orders took more than 45 minutes to deliver? Show city and percentage rounded to 2 decimals.",
      """SELECT r.city, ROUND(100.0 * SUM((julianday(o.delivered_ts) - julianday(o.order_ts)) * 24 * 60 > 45) / COUNT(*), 2)
         FROM orders o JOIN restaurants r ON r.restaurant_id = o.restaurant_id WHERE o.status = 'delivered' GROUP BY r.city"""),
    q("hard", "On which date were the most orders placed, and how many orders were placed that day? Show date (YYYY-MM-DD) and order count.",
      "SELECT date(order_ts), COUNT(*) FROM orders GROUP BY 1 ORDER BY 2 DESC LIMIT 1"),
    q("hard", "Among restaurants with at least 100 orders, which 3 have the highest refund rate (refunded orders as a percentage of all their orders)? Show restaurant name and refund rate rounded to 2 decimals, highest first.",
      """SELECT r.name, ROUND(100.0 * SUM(o.status = 'refunded') / COUNT(*), 2) FROM orders o
         JOIN restaurants r ON r.restaurant_id = o.restaurant_id GROUP BY r.restaurant_id HAVING COUNT(*) >= 100
         ORDER BY 100.0 * SUM(o.status = 'refunded') / COUNT(*) DESC LIMIT 3""", ordered=True),
    q("hard", "How many customers have a total spend on delivered orders that is above the average total spend per customer (among customers with delivered orders)?",
      """WITH s AS (SELECT customer_id, SUM(total) AS t FROM orders WHERE status = 'delivered' GROUP BY customer_id)
         SELECT COUNT(*) FROM s WHERE t > (SELECT AVG(t) FROM s)"""),
]

for i, item in enumerate(GOLDEN, start=1):
    item["id"] = f"Q{i:02d}"
