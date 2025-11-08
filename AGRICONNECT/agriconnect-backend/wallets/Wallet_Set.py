# Wallet_Set.py — AgriConnect multi-wallet controller
# -----------------------------------------------------------------------------
# Combines multiple Wallet objects into a single ledger.
# Handles:
#   - Creating wallets (farmer / investor / verifier)
#   - Listing balances and transaction histories
#   - Transferring funds (simulated)
# -----------------------------------------------------------------------------

import uuid
from decimal import Decimal
from wallets.Wallet import Wallet


class WalletSet:
    def __init__(self):
        self.wallets = {}  # owner_id -> Wallet

    # -------------------- CREATE / GET --------------------
    def create_wallet(self, owner_id, owner_type, initial_balance=0.0):
        if owner_id in self.wallets:
            return self.wallets[owner_id]
        wallet = Wallet(owner_id=owner_id, owner_type=owner_type, initial_balance=initial_balance)
        self.wallets[owner_id] = wallet
        return wallet

    def get_wallet(self, owner_id):
        return self.wallets.get(owner_id, None)

    def get_all_wallets(self):
        """Return all wallet summaries as list of dicts."""
        return [w.to_dict() for w in self.wallets.values()]

    # -------------------- TRANSFERS --------------------
    def transfer(self, sender_id, receiver_id, amount, description="peer_transfer"):
        sender = self.get_wallet(sender_id)
        receiver = self.get_wallet(receiver_id)
        amount = Decimal(amount)

        if not sender or not receiver:
            raise ValueError("Sender or receiver wallet not found")

        if sender.balance < amount:
            raise ValueError("Insufficient funds")

        # Perform transfer
        sender.withdraw(amount, destination=receiver_id)
        receiver.deposit(amount, source=sender_id)

        return {
            "tx_id": f"tx_{uuid.uuid4().hex[:8]}",
            "from": sender_id,
            "to": receiver_id,
            "amount": float(amount),
            "currency": sender.currency,
            "description": description,
        }

    # -------------------- ESCROW --------------------
    def lock_escrow(self, investor_id, farmer_id, amount):
        """Investor locks funds into escrow for a farmer milestone."""
        investor = self.get_wallet(investor_id)
        if not investor:
            raise ValueError("Investor wallet not found")

        if not investor.lock_funds(amount, purpose=f"escrow_for_{farmer_id}"):
            raise ValueError("Investor has insufficient balance to lock escrow")

        return {
            "escrow_id": f"escrow_{uuid.uuid4().hex[:6]}",
            "investor": investor_id,
            "farmer": farmer_id,
            "amount_locked": float(amount),
            "status": "locked",
        }

    def release_escrow(self, farmer_id, amount):
        """Release locked funds to farmer after verification."""
        farmer = self.get_wallet(farmer_id)
        if not farmer:
            raise ValueError("Farmer wallet not found")

        farmer.deposit(amount, source="escrow_release")
        return {
            "farmer": farmer_id,
            "amount_released": float(amount),
            "status": "released",
        }

    # -------------------- SUMMARIES --------------------
    def get_total_balance(self):
        total = sum(w.balance for w in self.wallets.values())
        return float(total)

    def get_ledger_snapshot(self):
        """Return all wallets + total system balance."""
        return {
            "wallets": self.get_all_wallets(),
            "total_balance": self.get_total_balance(),
        }


# ======================
# DEMO TEST (local run)
# ======================
if __name__ == "__main__":
    ws = WalletSet()

    investor = ws.create_wallet("investor_1", "investor", 500)
    farmer = ws.create_wallet("farmer_1", "farmer", 20)
    verifier = ws.create_wallet("verifier_1", "verifier", 0)

    print("Initial Ledger:", ws.get_ledger_snapshot())

    esc = ws.lock_escrow("investor_1", "farmer_1", 100)
    print("Escrow Locked:", esc)

    rel = ws.release_escrow("farmer_1", 100)
    print("Escrow Released:", rel)

    ws.transfer("farmer_1", "verifier_1", 10, description="tip for verification")

    print("Final Ledger:", ws.get_ledger_snapshot())
