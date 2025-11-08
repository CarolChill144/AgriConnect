# Developer_Controlled_Wallet_Set.py — AgriConnect backend wallet simulation
# -----------------------------------------------------------------------------
# Simulates Circle's Developer-Controlled Wallet system for hackathon prototype.
# This module:
#   - Manages in-memory wallet balances (USD / USDC)
#   - Supports escrow creation and release
#   - Logs all simulated transactions
# -----------------------------------------------------------------------------

import uuid
import datetime
from decimal import Decimal

# ======================
# WALLET CLASS
# ======================
class Wallet:
    def __init__(self, owner_type, owner_id, initial_balance=0.0):
        self.wallet_id = f"w_{uuid.uuid4().hex[:8]}"
        self.owner_type = owner_type  # "farmer" | "investor" | "verifier"
        self.owner_id = owner_id
        self.balance = Decimal(initial_balance)
        self.locked_balance = Decimal("0.0")

    def __repr__(self):
        return f"<Wallet {self.wallet_id} ({self.owner_type}) — balance: {self.balance}>"

    def deposit(self, amount):
        amount = Decimal(amount)
        self.balance += amount
        return self.balance

    def withdraw(self, amount):
        amount = Decimal(amount)
        if self.balance >= amount:
            self.balance -= amount
            return True
        return False

    def lock(self, amount):
        amount = Decimal(amount)
        if self.balance >= amount:
            self.balance -= amount
            self.locked_balance += amount
            return True
        return False

    def release_locked(self, amount):
        amount = Decimal(amount)
        if self.locked_balance >= amount:
            self.locked_balance -= amount
            self.balance += amount
            return True
        return False


# ======================
# WALLET SET CONTROLLER
# ======================
class DeveloperControlledWalletSet:
    def __init__(self):
        self.wallets = {}       # wallet_id → Wallet
        self.escrows = {}       # escrow_id → escrow dict

    # Create new wallet for farmer or investor
    def create_wallet(self, owner_type, owner_id, initial_balance=0.0):
        wallet = Wallet(owner_type, owner_id, initial_balance)
        self.wallets[wallet.wallet_id] = wallet
        return wallet

    # Lookup wallet by owner_id
    def get_wallet_by_owner(self, owner_id):
        for w in self.wallets.values():
            if w.owner_id == owner_id:
                return w
        return None

    # Escrow initiation: investor funds locked for farmer
    def initiate_escrow(self, investor_id, farmer_id, amount_usdc, milestone):
        investor_wallet = self.get_wallet_by_owner(investor_id)
        if not investor_wallet:
            raise ValueError("Investor wallet not found")

        if not investor_wallet.lock(amount_usdc):
            raise ValueError("Insufficient balance to initiate escrow")

        escrow_id = f"escrow_{uuid.uuid4().hex[:6]}"
        escrow = {
            "escrow_id": escrow_id,
            "investor_id": investor_id,
            "farmer_id": farmer_id,
            "amount_usdc": Decimal(amount_usdc),
            "milestone": milestone,
            "status": "locked",
            "created_at": datetime.datetime.utcnow().isoformat(),
        }

        self.escrows[escrow_id] = escrow
        return escrow

    # Release escrow after verification
    def release_escrow(self, escrow_id, verified_by):
        escrow = self.escrows.get(escrow_id)
        if not escrow:
            raise ValueError("Escrow not found")

        if escrow["status"] != "locked":
            raise ValueError("Escrow already released or invalid")

        farmer_wallet = self.get_wallet_by_owner(escrow["farmer_id"])
        investor_wallet = self.get_wallet_by_owner(escrow["investor_id"])

        if not farmer_wallet:
            raise ValueError("Farmer wallet not found")

        farmer_wallet.deposit(escrow["amount_usdc"])
        escrow["status"] = "released"
        escrow["verified_by"] = verified_by
        escrow["released_at"] = datetime.datetime.utcnow().isoformat()

        return escrow

    # Get all wallet states
    def get_all_wallets(self):
        return [
            {
                "wallet_id": w.wallet_id,
                "owner": w.owner_id,
                "type": w.owner_type,
                "balance": float(w.balance),
                "locked": float(w.locked_balance),
            }
            for w in self.wallets.values()
        ]

    # Get all escrow records
    def get_all_escrows(self):
        return list(self.escrows.values())


# ======================
# DEMO USAGE (local test)
# ======================
if __name__ == "__main__":
    dws = DeveloperControlledWalletSet()
    investor = dws.create_wallet("investor", "investor_1", 200)
    farmer = dws.create_wallet("farmer", "farmer_1", 20)

    print("Investor:", investor)
    print("Farmer:", farmer)

    esc = dws.initiate_escrow("investor_1", "farmer_1", 50, "Soil test milestone")
    print("Created Escrow:", esc)

    rel = dws.release_escrow(esc["escrow_id"], verified_by="verifier_1")
    print("Released Escrow:", rel)

    print("All Wallets:", dws.get_all_wallets())
