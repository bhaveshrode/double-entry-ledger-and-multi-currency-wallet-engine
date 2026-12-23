from enum import StrEnum


class HoldStatus(StrEnum):
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    VOIDED = "VOIDED"
    EXPIRED = "EXPIRED"
