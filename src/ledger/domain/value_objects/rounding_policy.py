from decimal import ROUND_DOWN, ROUND_FLOOR, ROUND_HALF_EVEN, ROUND_HALF_UP
from enum import StrEnum

# FX calculations frequently produce fractional minor units.
# For example: 
# 100 USD * 84.5075 = 8450.75 INR
# If the target currency has two decimal places, the result must be rounded to an integer number of paise.
# Policy Behavior
# ROUND_HALF_UP Half rounds away from zero
# ROUND_HALF_EVEN Half rounds to nearest even
# ROUND_DOWN Rounds toward zero
# ROUND_FLOOR Rounds toward negative infinity
# Important: Rounding policy selection should eventually be part of the FX business configuration, not something individual API requests can arbitrarily choose.

class RoundingPolicy(StrEnum):
    HALF_UP = ROUND_HALF_UP
    HALF_EVEN = ROUND_HALF_EVEN
    DOWN = ROUND_DOWN
    FLOOR = ROUND_FLOOR
    
    @property
    def decimal_rounding_mode(self) -> str:
        return self.value