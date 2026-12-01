import pytest
from src.models import Bill, Parameters, TenantSettlement, ApartmentSettlement, Transfer
from src.manager import Manager


def test_settlement_due_between_tanants_and_apartment():
    manager = Manager(Parameters())

    settlement: ApartmentSettlement = manager.get_settlement('apart-polanka', 2025, 1)
    
    tenants_settlements: list[TenantSettlement] = manager.create_tenants_settlements(settlement)
    assert len(tenants_settlements) == 3

    total_due = sum([tenant_settlement.total_due_pln for tenant_settlement in tenants_settlements])
    assert total_due == settlement.total_due_pln

def test_debtors_calculation():
    manager = Manager(Parameters())

    debtors = manager.get_debtors('apart-polanka', 2025, 1)
    assert len(debtors) == 0

    debtors = manager.get_debtors('apart-polanka', 2025, 2)
    assert len(debtors) == 3


def test_tax_calculation():
    manager = Manager(Parameters())
    
    tax = manager.calculate_tax(2025, 1, 0.085)
    assert tax == 638 # 0.085 * 7500.0

    tax = manager.calculate_tax(2025, 2, 0.085)
    assert tax == 0

def test_deposits_calculation():
    manager = Manager(Parameters())
    
    deposit_balance = manager.check_deposits()
    assert deposit_balance == -8700.0 # no deposit in transfers

    manager.transfers.append(Transfer(
        tenant='tenant-1',
        date='2025-01-01',
        settlement_year=None,
        settlement_month=None,
        amount_pln=1000.0,
        type='deposit'
    ))

    deposit_balance = manager.check_deposits()
    assert deposit_balance == -7700.0 # 1000.0 deposit in transfers

def test_annual_balance_calculation():
    manager = Manager(Parameters())
    
    annual_balance = manager.get_annual_balance(2025)
    assert annual_balance == 6490.0 # 7500.0 in transfers minus 910.0 in bills

    manager.bills.append(Bill(
        apartment='apart-polanka',
        date_due='2025-02-15',
        settlement_year=2025,
        settlement_month=5,
        amount_pln=500.0,
        type='rent'
    ))

    manager.bills.append(Bill(
        apartment='apart-polanka',
        date_due='2025-02-15',
        settlement_year=2025,
        settlement_month=5,
        amount_pln=4500.0,
        type='renovation'
    ))

    annual_balance = manager.get_annual_balance(2025)
    assert annual_balance == 1490.0 # 7500.0 in transfers minus 910.0 in bills minus new bills 500.0 and 4500.0

def test_apartment_has_any_bills():
    manager = Manager(Parameters())
    
    has_bills = manager.has_any_bills('apart-polanka', 2025, 1)
    assert has_bills == True

    has_bills = manager.has_any_bills('apart-polanka', 2025, 3)
    assert has_bills == False


# ==============================================================================
# WIELKA WYMIANA FUNKCJONALNA - WARIANT A (Zleceniodawca: Osoba 1)
# System walidacji wartości skrajnych przelewów w klasie Manager.
# WYMOGI DLA OSOBY 2:
# 1. manager.set_transfer_limits(min_amount: float, max_amount: float) -> None
#    - Ustawia minimalną i maksymalną dozwoloną kwotę przelewu/zwrotu.
#    - Podnosi ValueError, gdy min_amount > max_amount lub gdy min_amount < 0.
# 2. manager.is_transfer_valid(transfer: Transfer) -> bool
#    - Sprawdza, czy kwota danego przelewu mieści się w zdefiniowanym przedziale:
#      min_amount <= transfer.amount_pln <= max_amount.
# 3. manager.get_invalid_transfers() -> list[Transfer]
#    - Zwraca listę obiektów Transfer z manager.transfers, które wykraczają poza
#      ustalone limity (kwota < min_amount lub kwota > max_amount).
# ==============================================================================

def test_variant_a_limits_validation_error_on_invalid_bounds():
    """
    Sprawdza, czy próba ustawienia limitów z min_amount > max_amount
    lub min_amount < 0 podnosi ValueError.
    """
    manager = Manager(Parameters())
    
    with pytest.raises(ValueError):
        manager.set_transfer_limits(min_amount=5000.0, max_amount=1000.0)

    with pytest.raises(ValueError):
        manager.set_transfer_limits(min_amount=-10.0, max_amount=1000.0)


def test_variant_a_all_transfers_valid_within_limits():
    """
    Dla standardowego zestawu przelewów (wszystkie po 2500 PLN),
    przy limitach 100 - 5000 PLN, żaden przelew nie powinien być uznany za błędny.
    """
    manager = Manager(Parameters())
    manager.set_transfer_limits(min_amount=100.0, max_amount=5000.0)

    invalid_transfers = manager.get_invalid_transfers()
    assert isinstance(invalid_transfers, list)
    assert len(invalid_transfers) == 0


def test_variant_a_detects_extreme_transfers_below_min_and_above_max():
    """
    Weryfikuje, czy manager poprawnie wykrywa skrajne przelewy:
    - poniżej kwoty minimalnej (np. podejrzanie niski przelew 5 PLN)
    - powyżej kwoty maksymalnej (np. przelew na 1 000 000 PLN)
    """
    manager = Manager(Parameters())
    manager.set_transfer_limits(min_amount=100.0, max_amount=10_000.0)

    too_low_transfer = Transfer(
        amount_pln=5.0,
        date="2025-01-10",
        tenant="tenant-1",
        settlement_year=2025,
        settlement_month=1
    )
    too_high_transfer = Transfer(
        amount_pln=1_000_000.0,
        date="2025-01-11",
        tenant="tenant-2",
        settlement_year=2025,
        settlement_month=1
    )

    manager.transfers.append(too_low_transfer)
    manager.transfers.append(too_high_transfer)

    invalid_transfers = manager.get_invalid_transfers()
    assert len(invalid_transfers) == 2
    assert too_low_transfer in invalid_transfers
    assert too_high_transfer in invalid_transfers


def test_variant_a_is_transfer_valid_helper():
    """
    Testuje pomocniczą metodę is_transfer_valid(transfer),
    weryfikującą pojedynczy obiekt Transfer.
    """
    manager = Manager(Parameters())
    manager.set_transfer_limits(min_amount=200.0, max_amount=3000.0)

    valid_transfer = Transfer(amount_pln=1500.0, date="2025-01-01", tenant="tenant-1", settlement_year=None, settlement_month=None)
    too_low = Transfer(amount_pln=50.0, date="2025-01-01", tenant="tenant-1", settlement_year=None, settlement_month=None)
    too_high = Transfer(amount_pln=5000.0, date="2025-01-01", tenant="tenant-1", settlement_year=None, settlement_month=None)

    assert manager.is_transfer_valid(valid_transfer) is True
    assert manager.is_transfer_valid(too_low) is False
    assert manager.is_transfer_valid(too_high) is False
