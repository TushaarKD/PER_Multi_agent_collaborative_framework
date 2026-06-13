# Simulated Codebase: services/payment.py
# Handles checkout flows, payment processing, and billing logic.

class PaymentService:
    """Core logic for checkout payment collection."""

    def authorize_charge(self, amount: float, card_token: str) -> bool:
        """Contacts payment providers to authorize payment. Returns True if authorized."""
        # Logs transaction details and checks with gateway APIs
        if card_token == "invalid_token":
            return False
        return True

    def capture_charge(self, transaction_id: str) -> bool:
        """Settles an authorized transaction payment charge."""
        return True

    def trigger_invoice(self, order_id: int) -> dict:
        """Sends invoice notifications to customer email coordinates."""
        return {"invoice_sent": True, "order_id": order_id}
