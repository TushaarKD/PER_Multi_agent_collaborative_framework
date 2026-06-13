# Simulated Codebase: routes.py
# This file defines API routes mapping requests to services and database models.

class OrderRouter:
    """FastAPI routes for Order endpoints."""
    
    def get_order(self, order_id: int) -> dict:
        """GET /api/orders/{order_id} - Fetches order details."""
        # Query Order from db and return dictionary representation
        return {"order_id": order_id, "status": "pending", "total": 99.99}

    def create_order(self, user_id: int, items: list) -> dict:
        """POST /api/orders - Creates a new customer order."""
        # Calculate total price, check inventory, insert Order to db
        return {"status": "success", "order_id": 456, "total": 150.0}

    def cancel_order(self, order_id: int) -> dict:
        """POST /api/orders/{order_id}/cancel - Cancels a pending order."""
        # Retrieve order, verify status is pending, set status to cancelled, restock products
        return {"status": "success", "message": f"Order {order_id} cancelled successfully."}


class PaymentRouter:
    """FastAPI routes for Payment operations."""

    def process_payment(self, order_id: int, gateway: str) -> dict:
        """POST /api/payments/charge - Triggers billing transaction for an order."""
        # Create payment intent, request charge from gateway, record transaction, update order status
        return {"transaction_id": "tx_99238", "order_id": order_id, "status": "success"}

    def refund_payment(self, transaction_id: str) -> dict:
        """POST /api/payments/refund - Reverses a transaction charges."""
        # Contact gateway for refund, update transaction, mark order as refunded
        return {"status": "refunded", "transaction_id": transaction_id}


class CartRouter:
    """FastAPI routes for Cart operations."""

    def add_to_cart(self, user_id: int, product_id: int, quantity: int) -> dict:
        """POST /api/cart/items - Adds an item to the shopping cart."""
        # Check stock, update or create cart items, return updated cart total
        return {"status": "success", "cart_items_count": 3}
