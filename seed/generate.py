"""Synthetic data generator for the Meridian Wealth CRM (Postgres source).

Two modes:
  - seed:   initial population of branches/advisors/customers/accounts/notes.
  - mutate: applies N random INSERT/UPDATE/DELETE operations to simulate
            ongoing CRM activity -- this is what Debezium actually captures
            and turns into Kafka events.

All data is fake (Faker's fake-data generator). No real persons, institutions
or banks are represented.
"""
from __future__ import annotations

import argparse
import os
import random
import sys
from datetime import datetime, timezone

import psycopg2
from faker import Faker

DSN = os.environ.get(
    "MERIDIAN_PG_DSN",
    "host=localhost port=5432 dbname=meridian user=meridian password=meridian",
)

fake = Faker()
Faker.seed(42)
random.seed(42)

BRANCHES = [
    ("BR01", "Lakeside", "Switzerland", "EMEA"),
    ("BR02", "Harborview", "Singapore", "APAC"),
    ("BR03", "Meridian Central", "Luxembourg", "EMEA"),
    ("BR04", "Northgate", "United Kingdom", "EMEA"),
    ("BR05", "Bayfront", "Hong Kong", "APAC"),
]
CUSTOMER_TYPES = ["retail", "private_banking", "corporate"]
ACCOUNT_TYPES = ["checking", "savings", "investment", "custody"]
CURRENCIES = ["CHF", "EUR", "USD", "SGD", "GBP"]
NOTE_TYPES = ["call", "meeting", "email", "review"]


def connect():
    return psycopg2.connect(DSN)


def seed(n_customers: int = 200) -> None:
    conn = connect()
    cur = conn.cursor()

    for branch_id, name, country, region in BRANCHES:
        cur.execute(
            "INSERT INTO branches (branch_id, branch_name, country, region) "
            "VALUES (%s,%s,%s,%s) ON CONFLICT (branch_id) DO NOTHING",
            (branch_id, name, country, region),
        )

    n_advisors = max(5, n_customers // 20)
    for i in range(1, n_advisors + 1):
        branch_id = random.choice(BRANCHES)[0]
        cur.execute(
            "INSERT INTO advisors (advisor_id, advisor_name, branch_id, hire_date) "
            "VALUES (%s,%s,%s,%s) ON CONFLICT (advisor_id) DO NOTHING",
            (
                f"ADV{i:03d}",
                fake.name(),
                branch_id,
                fake.date_between(start_date="-10y", end_date="-30d"),
            ),
        )

    for i in range(1, n_customers + 1):
        customer_id = f"CUST{i:05d}"
        branch_id = random.choice(BRANCHES)[0]
        advisor_id = f"ADV{random.randint(1, n_advisors):03d}"
        cur.execute(
            """INSERT INTO customers
               (customer_id, first_name, last_name, national_id, email, phone,
                birth_date, branch_id, advisor_id, customer_type)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
               ON CONFLICT (customer_id) DO NOTHING""",
            (
                customer_id,
                fake.first_name(),
                fake.last_name(),
                fake.ssn(),
                fake.email(),
                fake.phone_number(),
                fake.date_of_birth(minimum_age=22, maximum_age=85),
                branch_id,
                advisor_id,
                random.choice(CUSTOMER_TYPES),
            ),
        )
        cur.execute(
            "INSERT INTO advisor_customer_access (advisor_id, customer_id) "
            "VALUES (%s,%s) ON CONFLICT DO NOTHING",
            (advisor_id, customer_id),
        )
        if random.random() < 0.15:  # ~15% of customers also get a backup/covering advisor
            other = f"ADV{random.randint(1, n_advisors):03d}"
            if other != advisor_id:
                cur.execute(
                    "INSERT INTO advisor_customer_access (advisor_id, customer_id) "
                    "VALUES (%s,%s) ON CONFLICT DO NOTHING",
                    (other, customer_id),
                )

        for j in range(random.randint(1, 3)):
            cur.execute(
                """INSERT INTO accounts
                   (account_id, customer_id, account_type, currency, opened_date, status)
                   VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (account_id) DO NOTHING""",
                (
                    f"{customer_id}-ACC{j + 1}",
                    customer_id,
                    random.choice(ACCOUNT_TYPES),
                    random.choice(CURRENCIES),
                    fake.date_between(start_date="-5y", end_date="today"),
                    "active",
                ),
            )

        if random.random() < 0.6:
            cur.execute(
                """INSERT INTO commercial_notes
                   (note_id, customer_id, advisor_id, note_type, note_text, note_date)
                   VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (note_id) DO NOTHING""",
                (
                    f"{customer_id}-NOTE1",
                    customer_id,
                    advisor_id,
                    random.choice(NOTE_TYPES),
                    fake.sentence(nb_words=12),
                    fake.date_between(start_date="-1y", end_date="today"),
                ),
            )

    conn.commit()
    cur.close()
    conn.close()
    print(f"Seeded {len(BRANCHES)} branches, {n_advisors} advisors, {n_customers} customers.")


def mutate(n_ops: int = 30) -> None:
    """Apply random INSERT/UPDATE/DELETE-ish operations so CDC has something to capture."""
    conn = connect()
    cur = conn.cursor()
    cur.execute("SELECT customer_id FROM customers ORDER BY random() LIMIT %s", (n_ops,))
    ids = [r[0] for r in cur.fetchall()]

    for customer_id in ids:
        op = random.choices(
            ["update_contact", "update_type", "new_note", "close_account"],
            weights=[4, 2, 3, 1],
        )[0]
        if op == "update_contact":
            cur.execute(
                "UPDATE customers SET email=%s, phone=%s, updated_at=now() WHERE customer_id=%s",
                (fake.email(), fake.phone_number(), customer_id),
            )
        elif op == "update_type":
            cur.execute(
                "UPDATE customers SET customer_type=%s, updated_at=now() WHERE customer_id=%s",
                (random.choice(CUSTOMER_TYPES), customer_id),
            )
        elif op == "new_note":
            cur.execute(
                """INSERT INTO commercial_notes
                   (note_id, customer_id, advisor_id, note_type, note_text, note_date)
                   SELECT %s, customer_id, advisor_id, %s, %s, %s
                   FROM customers WHERE customer_id=%s""",
                (
                    f"{customer_id}-NOTE{random.randint(2, 9999)}",
                    random.choice(NOTE_TYPES),
                    fake.sentence(nb_words=12),
                    datetime.now(timezone.utc).date(),
                    customer_id,
                ),
            )
        elif op == "close_account":
            cur.execute(
                "UPDATE accounts SET status='closed', updated_at=now() "
                "WHERE customer_id=%s AND status='active'",
                (customer_id,),
            )
    conn.commit()
    cur.close()
    conn.close()
    print(f"Applied ~{n_ops} random mutations across customers/notes/accounts.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)

    p_seed = sub.add_parser("seed", help="initial population")
    p_seed.add_argument("--customers", type=int, default=200)

    p_mut = sub.add_parser("mutate", help="apply random changes (what CDC captures)")
    p_mut.add_argument("--ops", type=int, default=30)

    args = parser.parse_args()
    if args.mode == "seed":
        seed(args.customers)
    else:
        mutate(args.ops)
    return 0


if __name__ == "__main__":
    sys.exit(main())
