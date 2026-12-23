class DomainError(Exception):
    """Base exception for all domain-level errors."""


class CurrencyMismatchError(DomainError):
    """Raised when an operation involves incompatible currencies."""


class InvalidAmountError(DomainError):
    """Raised when a monetary amount is invalid."""


class InvalidCurrencyError(DomainError):
    """Raised when a currency definition is invalid or unsupported."""


class UnbalancedTransactionError(DomainError):
    """Raised when journal debits and credits do not balance."""


class InsufficientFundsError(DomainError):
    """Raised when an operation exceeds available funds."""


class AccountFrozenError(DomainError):
    """Raised when an operation is attempted on a frozen account."""


class InvalidAccountOperationError(DomainError):
    """Raised when an account operation violates business rules."""


class InvalidQuoteError(DomainError):
    """Raised when an FX quote is invalid."""


class QuoteExpiredError(DomainError):
    """Raised when an expired FX quote is accepted."""


class QuoteAlreadyConsumedError(DomainError):
    """Raised when a single-use FX quote is reused."""


class InvalidHoldOperationError(DomainError):
    """Raised when a hold lifecycle transition is invalid."""


class InvalidHoldAmountError(InvalidHoldOperationError):
    """Raised when a hold operation exceeds its remaining authorization."""


class OverCaptureError(InvalidHoldAmountError):
    """Raised when a capture exceeds the remaining authorization."""
