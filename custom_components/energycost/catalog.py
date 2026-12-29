"""Phase 0 checks for extracted tariff rows. No network or storage."""
from decimal import Decimal
import re


def validate_rows(rows, year, month):
    """Return candidate rates only. Reject the entire batch on schema drift."""
    result = []
    for row in rows:
        if len(row) != 12:
            raise ValueError("Unexpected column count")
        provider, y, m, plan, _, price, *_ = (cell.strip() for cell in row)
        if not provider or not plan or y != str(year) or m not in {str(month), f"{month:02}"}:
            raise ValueError("Unexpected identity or period")
        if price == "Η τιμή δεν είναι ακόμα γνωστή":
            status, rate = "pending", None
        elif re.fullmatch(r"[0-9]+(?:[.,][0-9]+)?", price):
            rate = Decimal(price.replace(",", "."))
            status = "candidate" if rate else "review_zero"
        else:
            raise ValueError("Unknown rate format")
        result.append((provider, plan, status, rate))
    if not result:
        raise ValueError("Missing tariff rows")
    return result
