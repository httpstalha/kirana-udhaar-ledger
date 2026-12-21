from __future__ import annotations
import os
from dataclasses import dataclass

@dataclass(frozen=True)
class Settings:
    shop_name: str = "Meri Dukaan"
    default_credit_days: int = 30
    default_credit_limit: float = 10000.0
    currency: str = "PKR"

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            shop_name=os.getenv("UDHAARBOOK_SHOP_NAME", cls.shop_name),
            default_credit_days=int(os.getenv("UDHAARBOOK_CREDIT_DAYS", cls.default_credit_days)),
            default_credit_limit=float(os.getenv("UDHAARBOOK_CREDIT_LIMIT", cls.default_credit_limit)),
            currency=os.getenv("UDHAARBOOK_CURRENCY", cls.currency),
        )
