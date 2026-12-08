from datetime import date
from decimal import Decimal

import pytest

from app.services import close
from app.services.errors import DomainError
from app.services.ledger import LineIn, account_balance, post_entry, reverse_entry


def L(acc, dr=0, cr=0):
    return LineIn(acc.id, debit=Decimal(str(dr)), credit=Decimal(str(cr)))


def test_balanced_entry_posts_and_numbers_sequentially(db, org):
    a = org.acc
    e1 = post_entry(db, org.id, date(2026, 11, 3), "Capital", [L(a["1010"], 1000), L(a["3000"], cr=1000)])
    e2 = post_entry(db, org.id, date(2026, 11, 4), "Rent", [L(a["6000"], 250), L(a["1010"], cr=250)])
    assert (e1.number, e2.number) == ("JE-2026-00001", "JE-2026-00002")
    assert account_balance(db, org.id, a["1010"]) == Decimal("750.000")


@pytest.mark.parametrize("lines,code", [
    (lambda a: [L(a["1010"], 100), L(a["3000"], cr=99.999)], "unbalanced"),
    (lambda a: [L(a["1010"], 100)], "too_few_lines"),
    (lambda a: [L(a["1010"], 0), L(a["3000"], 0)], "empty_line"),
    (lambda a: [LineIn(a["1010"].id, Decimal(5), Decimal(5)), L(a["3000"], cr=0.0)], "two_sided_line"),
])
def test_invalid_entries_are_rejected(db, org, lines, code):
    with pytest.raises(DomainError) as e:
        post_entry(db, org.id, date(2026, 11, 3), "bad", lines(org.acc))
    assert e.value.code == code


def test_cannot_post_to_another_entitys_account(db, org):
    from app.models import Account

    foreign = db.query(Account).filter(Account.org_id != org.id).first()
    with pytest.raises(DomainError) as e:
        post_entry(db, org.id, date(2026, 11, 3), "x", [LineIn(foreign.id, debit=Decimal(1)), L(org.acc["3000"], cr=1)])
    assert e.value.code == "unknown_account"


def test_closed_period_blocks_posting(db, org):
    close.lock_period(db, org.id, 2026, 10, "tester")
    with pytest.raises(DomainError) as e:
        post_entry(db, org.id, date(2026, 10, 15), "late", [L(org.acc["6000"], 10), L(org.acc["1010"], cr=10)])
    assert e.value.code == "period_closed"


def test_reversal_nets_to_zero_and_voids_original(db, org):
    a = org.acc
    e = post_entry(db, org.id, date(2026, 11, 3), "Rent", [L(a["6000"], 250), L(a["1010"], cr=250)])
    rev = reverse_entry(db, org.id, e.id, date(2026, 11, 4), "tester")
    assert e.status == "void" and rev.reversal_of == e.id
    assert account_balance(db, org.id, a["6000"]) == Decimal("0.000")
    with pytest.raises(DomainError):
        reverse_entry(db, org.id, e.id, date(2026, 11, 4), "tester")
