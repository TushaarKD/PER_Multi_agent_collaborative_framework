# Simulated Codebase: models.py
# This file defines the database ORM models for the e-commerce platform.

class User:
    """Represents a customer or admin account in the system."""
    def __init__(self, user_id: int, email: str, name: str, role: str = "customer"):
        self.user_id = user_id
        self.email = email
        self.name = name
        self.role = role
        self.is_active = True

    def deactivate(self) -> None:
        """Deactivates the user account."""
        self.is_active = False


class Product:
    """Represents an item available for purchase in the store."""
    def __init__(self, product_id: int, name: str, price: float, stock: int):
        self.product_id = product_id
        self.name = name
        self.price = price
        self.stock = stock

    def update_stock(self, quantity: int) -> bool:
        """Adjusts the inventory level of the product. Returns True if successful."""
        if self.stock + quantity < 0:
            return False
        self.stock += quantity
        return True


class Order:
    """Represents a purchase order placed by a customer."""
    def __init__(self, order_id: int, user_id: int, total_amount: float, status: str = "pending"):
        self.order_id = order_id
        self.user_id = user_id
        self.total_amount = total_amount
        self.status = status  # pending, paid, shipped, cancelled, refunded
        self.created_at = "2026-06-13T00:00:00Z"

    def update_status(self, new_status: str) -> None:
        """Updates the tracking status of the order."""
        valid_statuses = ["pending", "paid", "shipped", "cancelled", "refunded"]
        if new_status in valid_statuses:
            self.status = new_status


class PaymentTransaction:
    """Records payment details for orders processed through gateways."""
    def __init__(self, transaction_id: str, order_id: int, amount: float, gateway: str, status: str = "initiated"):
        self.transaction_id = transaction_id
        self.order_id = order_id
        self.amount = amount
        self.gateway = gateway  # stripe, paypal, manual
        self.status = status  # initiated, success, failed, reversed

    def mark_success(self) -> None:
        """Marks the transaction as successfully settled."""
        self.status = "success"

    def mark_failed(self) -> None:
        """Marks the transaction as failed."""
        self.status = "failed"
