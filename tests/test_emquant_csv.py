"""Synthetic Eastmoney file-order exports. No terminal or broker is needed."""
import pytest

from broker_gateway.adapters.emquant_csv import parse_snapshot
from broker_gateway.errors import GatewayError


ACCOUNT = "paper-fixture-01"
SCAN = "offline-scan"
SID = "fixture-1"


def files() -> dict[str, bytes]:
    identity = f"{ACCOUNT},{SID},{SCAN},client-1,counter-1"
    return {
        "cash.csv": (
            "account_id,available,balance,order_frozen(ord_frozen),frozen,nav\r\n"
            f"{ACCOUNT},8000,9000,1000,0,9990\r\n"
        ).encode("utf-8-sig"),
        "position.csv": (
            "account_id,symbol,side,volume,volume_today(vol_today),available_now(avl_now),vwap,market_value(market_val)\r\n"
            f"{ACCOUNT},SHSE.600000,1,100,100,0,9.9,990\r\n"
        ).encode(),
        "order_status.csv": (
            "account_id,sid,scan_name,cl_ord_id,order_id,symbol,order_type,order_business(order_biz),"
            "status,price,volume,filled_volume(filled_vol),filled_vwap(filledvwap),filled_amount(filled_amt)\r\n"
            f"{identity},SHSE.600000,1,1,2,10,200,100,9.9,990\r\n"
        ).encode(),
        "execution_report.csv": (
            "account_id,sid,scan_name,cl_ord_id,order_id,exec_id,symbol,order_business(order_biz),"
            "exec_type,volume,price,amount\r\n"
            f"{identity},exec-1,SHSE.600000,1,15,100,9.9,990\r\n"
        ).encode(),
    }


def test_local_snapshot():
    source = files()
    row = source["execution_report.csv"].splitlines(keepends=True)[1]
    reject = row.replace(b"exec-1", b"cancel-2").replace(b",15,100,9.9,990", b",19,,,")
    source["execution_report.csv"] += row + reject
    source["order_status.csv"] = source["order_status.csv"].replace(b",2,10,200", b",5,10,200")
    result = parse_snapshot(source, ACCOUNT)
    assert result["cash"] == dict(available="8000", balance="9000", order_frozen="1000", nav="9990")
    assert result["positions"] == [dict(symbol="SHSE.600000", side=1, volume="100", volume_today="100",
                                         available_now="0", vwap="9.9", market_value="990")]
    order, = result["orders"]
    assert (order["account_id"], order["sid"], order["scan_name"]) == (ACCOUNT, SID, SCAN)
    assert (order["status"], order["filled_volume"], order["filled_amount"]) == (5, "100", "990")
    execution, = result["executions"]
    assert (execution["exec_type"], execution["volume"], execution["amount"]) == (15, "100", "990")
    rejection, = result["cancel_rejections"]
    assert rejection["exec_type"] == 19 and rejection["exec_id"] == "cancel-2"


def test_empty_tables():
    source = files()
    for name in ("position.csv", "order_status.csv", "execution_report.csv"):
        source[name] = source[name].splitlines(keepends=True)[0]
    result = parse_snapshot(source, ACCOUNT)
    assert result["positions"] == result["orders"] == result["executions"] == []


@pytest.mark.parametrize("case", [
    "missing", "extra", "truncated", "unclosed", "encoding", "duplicate-header", "short-header", "missing-cash",
    "cash.csv", "position.csv", "order_status.csv", "execution_report.csv", "duplicate-order", "duplicate-position",
    "cash-overdraw", "nan", "fractional", "product", "short", "locked", "business", "price-limit", "status",
    "incomplete", "amount", "average", "order-id", "scanner", "conflicting-fill", "unknown-report",
])
def test_invalid_exports(case):
    source = files()
    replacements = {
        "duplicate-header": ("cash.csv", b",frozen,", b",available,"),
        "short-header": ("cash.csv", b"order_frozen(ord_frozen)", b"ord_frozen"),
        "cash-overdraw": ("cash.csv", b"8000", b"8001"),
        "nan": ("cash.csv", b"8000", b"NaN"),
        "fractional": ("order_status.csv", b",200,", b",200.1,"),
        "product": ("position.csv", b"SHSE.600000", b"SHSE.510300"),
        "short": ("position.csv", b",1,100", b",2,100"),
        "locked": ("position.csv", b",100,0,", b",100,1,"),
        "business": ("order_status.csv", b",1,1,2,", b",1,200,2,"),
        "price-limit": ("order_status.csv", b",10,200,", b",9.8,200,"),
        "status": ("order_status.csv", b",2,10,", b",3,10,"),
        "amount": ("order_status.csv", b",990", b",991"),
        "average": ("order_status.csv", b",9.9,", b",9.99,"),
        "order-id": ("execution_report.csv", b"counter-1", b"counter-9"),
        "scanner": ("execution_report.csv", SCAN.encode(), b"other"),
        "unknown-report": ("execution_report.csv", b",15,", b",3,"),
    }
    if case in source:
        source[case] = source[case].replace(ACCOUNT.encode(), b"private-wrong-account")
    elif case in replacements:
        name, old, new = replacements[case]
        source[name] = source[name].replace(old, new)
    elif case == "missing":
        source.pop("execution_report.csv")
    elif case == "extra":
        source["extra.order.csv"] = b""
    elif case == "truncated":
        source["order_status.csv"] += b"incomplete"
    elif case == "unclosed":
        source["order_status.csv"] += b'"unterminated'
    elif case == "encoding":
        source["cash.csv"] += b"\xff"
    elif case in ("missing-cash", "incomplete"):
        name = "cash.csv" if case == "missing-cash" else "execution_report.csv"
        source[name] = source[name].splitlines(keepends=True)[0]
    elif case in ("duplicate-order", "duplicate-position"):
        name = "position.csv" if case == "duplicate-position" else "order_status.csv"
        source[name] += source[name].splitlines(keepends=True)[1]
    elif case == "conflicting-fill":
        source["execution_report.csv"] += source["execution_report.csv"].splitlines(keepends=True)[1].replace(
            b"100,9.9,990", b"100,9.8,980")
    with pytest.raises(GatewayError) as exc:
        parse_snapshot(source, ACCOUNT)
    assert all(item not in str(exc.value) for item in (ACCOUNT, SID, SCAN, "private-wrong-account", "counter-1"))


def test_reconcile_multiple_fills():
    source = files()
    source["order_status.csv"] = source["order_status.csv"].replace(
        b",2,10,200,100,9.9,990", b",3,10,200,200,9.95,1990")
    second = source["execution_report.csv"].splitlines(keepends=True)[1].replace(b"exec-1", b"exec-2")
    source["execution_report.csv"] += second.replace(b"9.9,990", b"10,1000")
    result = parse_snapshot(source, ACCOUNT)
    assert len(result["executions"]) == 2
    assert result["orders"][0]["filled_vwap"] == "9.95"
    source["execution_report.csv"] = source["execution_report.csv"].replace(b"10,1000", b"10,1001")
    with pytest.raises(GatewayError):
        parse_snapshot(source, ACCOUNT)


@pytest.mark.parametrize("status", [1, 5, 8, 10, 12, 2, 3, 6, 99])
def test_order_states(status):
    source = files()
    source["execution_report.csv"] = source["execution_report.csv"].splitlines(keepends=True)[0]
    source["order_status.csv"] = source["order_status.csv"].replace(
        b",2,10,200,100,9.9,990", f",{status},10,200,0,0,0".encode()
    ).replace(f"{SID},{SCAN},".encode(), b",,")
    if status in (2, 3, 6, 99):
        with pytest.raises(GatewayError):
            parse_snapshot(source, ACCOUNT)
    else:
        order, = parse_snapshot(source, ACCOUNT)["orders"]
        assert order["status"] == status and order["sid"] == ""
