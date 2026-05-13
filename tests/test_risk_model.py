from collections import Counter

from app.mock_data import MOCK_LOANS, TODAY
from app.risk import RISK_FACTORS, assess_loan


def test_risk_factor_weights_sum_to_one() -> None:
    total = sum(factor.weight for factor in RISK_FACTORS.values())
    assert round(total, 4) == 1.0


def test_mock_portfolio_covers_all_risk_tiers() -> None:
    counts = Counter(assess_loan(loan, TODAY).risk_tier for loan in MOCK_LOANS)
    assert set(counts) == {"low", "watch", "high", "critical"}
    assert sum(counts.values()) == 12
