from enum import StrEnum


class AccountType(StrEnum):
    ASSET = "ASSET"
    LIABILITY = "LIABILITY"
    EQUITY = "EQUITY"
    REVENUE = "REVENUE"
    EXPENSE = "EXPENSE"

    @property
    def normal_balance_is_debit(self) -> bool:
        return self in {
            AccountType.ASSET,
            AccountType.EXPENSE,
        }
