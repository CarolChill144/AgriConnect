# Wallet.py — AgriConnect individual wallet model
# -----------------------------------------------------------------------------
# Represents a single wallet within the AgriConnect backend system.
# Each wallet can:
#   - Hold balances (USD / USDC)
#   - Send or receive transfers
#   - Record transaction history
#   - Support escrow locking and releasing
# -----------------------------------------------------------------------------

import uuid
import datetime
from decimal import Decimal

class Wallet:
    def __init__(self, owner_id, owner_type, blockchain="TESTNET", currency="USDC", initial_balance=0.0):
        self.wallet_id = f"w_{uuid.uuid4().hex[:8]}"
        self.owner_id = owner_id
        self.owner_type = owner_type        # "farmer", "investor", or "verifier"
        self.blockchain = blockchain
        self.currency = currency
        self.balance = Decimal(initial_balance)
        self.locked_balance = Decimal("0.0")
        self.transactions = []              # list of tx dicts

    def __repr__(self):
        return f"<Wallet {self.wallet_id} ({self.owner_type}) — {self.balance} {self.currency}>"

    # --------------- BASIC BALANCE OPS ---------------
    def deposit(self, amount, source="external"):
        amount = Decimal(amount)
        self.balance += amount
        self._record_tx("deposit", amount, source)
        return self.balance

    def withdraw(self, amount, destination="external"):
        amount = Decimal(amount)
        if self.balance >= amount:
            self.balance -= amount
            self._record_tx("withdraw", amount, destination)
            return True
        return False

    def lock_funds(self, amount, purpose="escrow_lock"):
        amount = Decimal(amount)
        if self.balance >= amount:
            self.balance -= amount
            self.locked_balance += amount
            self._record_tx("lock", amount, purpose)
            return True
        return False

    def release_locked(self, amount, purpose="escrow_release"):
        amount = Decimal(amount)
        if self.locked_balance >= amount:
            self.locked_balance -= amount
            self.balance += amount
            self._record_tx("release", amount, purpose)
            return True
        return False

    # --------------- TRANSACTIONS ---------------
    def _record_tx(self, tx_type, amount, counterparty):
        tx = {
            "tx_id": f"tx_{uuid.uuid4().hex[:8]}",
            "timestamp": datetime.datetime.utcnow().isoformat(),
            "type": tx_type,
            "amount": float(amount),
            "currency": self.currency,
            "counterparty": counterparty,
            "balance_after": float(self.balance),
        }
        self.transactions.append(tx)

    def get_transactions(self):
        """Return all transactions."""
        return self.transactions

    # --------------- DISPLAY HELPERS ---------------
    def print_wallet(self):
        print(f"\nWallet ID: {self.wallet_id}")
        print(f"Owner ID: {self.owner_id}")
        print(f"Type: {self.owner_type}")
        print(f"Balance: {self.balance} {self.currency}")
        print(f"Locked: {self.locked_balance} {self.currency}")
        print("Transactions:")
        for tx in self.transactions:
            print(f"  - {tx['type']} {tx['amount']} {self.currency} | after: {tx['balance_after']}")

    def to_dict(self):
        """Return wallet data as dictionary."""
        return {
            "wallet_id": self.wallet_id,
            "owner_id": self.owner_id,
            "owner_type": self.owner_type,
            "blockchain": self.blockchain,
            "currency": self.currency,
            "balance": float(self.balance),
            "locked_balance": float(self.locked_balance),
            "transactions": self.transactions,
        }


# ======================
# DEMO USAGE
# ======================
if __name__ == "__main__":
    w = Wallet(owner_id="farmer_1", owner_type="farmer", initial_balance=100)
    w.deposit(50, "investor_1")
    w.lock_funds(30)
    w.release_locked(10)
    w.withdraw(20, "external_wallet")
    w.print_wallet()
