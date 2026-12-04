"""Which serial numbers belong on which line of a bill (#1369).

The serial rows are linked to an invoice and a product, not to a line, so a
product billed on two lines has one pool of serials for both. These helpers
share the pool out over the lines, so no serial prints on two lines.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any, Sequence


def _whole_quantity(quantity: Any) -> int:
    try:
        return max(int(Decimal(str(quantity or 0))), 0)
    except (InvalidOperation, ValueError):
        return 0


def split_over_lines(codes: Sequence[str], quantities: Sequence[Any]) -> list[list[str]]:
    """Share *codes*, in order, over lines of the given quantities.

    Each line takes as many as its whole quantity; the last line also takes any
    left over, so none are lost. One line takes them all.
    """
    pool = list(codes)
    if len(quantities) <= 1:
        return [pool] if quantities else []
    shares: list[list[str]] = []
    pos = 0
    for index, quantity in enumerate(quantities):
        if index == len(quantities) - 1:
            shares.append(pool[pos:])
        else:
            take = _whole_quantity(quantity)
            shares.append(pool[pos:pos + take])
            pos += take
    return shares


def serials_by_line(items: Sequence[Any], by_product: dict[int, list[str]] | None) -> list[list[str]]:
    """The serials to show on each of *items*, in order.

    *by_product* is the pool per product. A product on one line shows its whole
    pool. A product on several lines shows each line's own record
    (``billed_serials``) when the records are complete and share nothing; a bill
    saved without them, or with the same serials recorded on two lines (#1369),
    has the pool shared over its lines by quantity instead.
    """
    by_product = by_product or {}
    positions: dict[int, list[int]] = {}
    for index, item in enumerate(items):
        positions.setdefault(item.product_id, []).append(index)

    out: list[list[str]] = [[] for _ in items]
    for product_id, indexes in positions.items():
        pool = list(by_product.get(product_id) or [])
        if len(indexes) == 1:
            out[indexes[0]] = pool
            continue
        records = [getattr(items[i], "billed_serials", None) for i in indexes]
        if all(record is not None for record in records):
            flat = [code for record in records for code in record]
            if len(flat) == len(set(flat)):
                for i, record in zip(indexes, records):
                    out[i] = list(record)
                continue
        shares = split_over_lines(pool, [items[i].quantity for i in indexes])
        for i, share in zip(indexes, shares):
            out[i] = share
    return out
