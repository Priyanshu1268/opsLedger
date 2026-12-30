"""TODO: seed at least 25 realistic orders, accounts, shipments, and refund records."""

def seed_database():
    raise NotImplementedError


from app.database.db import Base, engine, SessionLocal
from app.database.models import Customer, Account, Order, Shipment, Refund


def seed_database():
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()

    try:
        # Avoid inserting duplicate records when running again.
        if db.query(Customer).first():
            print("Database already contains data.")
            return

        tiers = ["Standard", "Plus", "Enterprise"]
        regions = ["India", "USA", "UK", "Canada"]

        # Create 30 customers and accounts.
        for i in range(1, 31):
            customer = Customer(
                customer_id=f"CUST{i:03d}",
                name=f"Customer {i}",
                email=f"customer{i}@example.com",
                region=regions[(i - 1) % len(regions)]
            )

            account = Account(
                account_id=f"ACC{i:03d}",
                customer_id=f"CUST{i:03d}",
                tier=tiers[(i - 1) % len(tiers)],
                status="active"
            )

            db.add_all([customer, account])

        db.flush()

        # Create 30 orders and shipments.
        statuses = [
            "delivered", "shipped", "processing",
            "cancelled", "delivered"
        ]

        for i in range(1, 31):
            order = Order(
                order_id=f"ORD{i:03d}",
                customer_id=f"CUST{i:03d}",
                total_amount_paise=(
                    100000 + (i * 25000)
                ),
                status=statuses[(i - 1) % len(statuses)]
            )

            shipment = Shipment(
                shipment_id=f"SHIP{i:03d}",
                order_id=f"ORD{i:03d}",
                tracking_number=f"TRACK{i:06d}",
                status=statuses[(i - 1) % len(statuses)]
            )

            db.add_all([order, shipment])

        db.flush()

        # Add three historical refund records.
        historical_refunds = [
            ("REF001", "ORD001", 125000, "completed", "HIST-KEY-001"),
            ("REF002", "ORD005", 225000, "completed", "HIST-KEY-002"),
            ("REF003", "ORD010", 350000, "completed", "HIST-KEY-003")
        ]

        for refund_id, order_id, amount, status, key in historical_refunds:
            refund = Refund(
                refund_id=refund_id,
                order_id=order_id,
                amount_paise=amount,
                status=status,
                idempotency_key=key
            )
            db.add(refund)

        db.commit()

        print("Database seeded successfully!")
        print("30 customers created.")
        print("30 accounts created.")
        print("30 orders created.")
        print("30 shipments created.")
        print("3 historical refunds created.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_database()

