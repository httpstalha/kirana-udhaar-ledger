from datetime import date
import pytest
from udhaarbook.ledger import Ledger
from udhaarbook.models import Customer

AS_OF = date(2026, 12, 18)

@pytest.fixture
def ledger():
    led = Ledger()
    led.add_customer(Customer("C1", "Ahmed Raza", "0300-1234567", 10000, date(2025, 1, 1)))
    led.add_customer(Customer("C2", "Bilal Hussain", "0321-7654321", 5000, date(2026, 11, 1)))
    return led

@pytest.fixture
def as_of():
    return AS_OF
