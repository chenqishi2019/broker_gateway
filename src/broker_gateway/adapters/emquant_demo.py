"""Deterministic synthetic lifecycle. No terminal, account or file access."""
from __future__ import annotations

from ..config import account_reference
from ..errors import GatewayError
from .emquant_csv import parse_snapshot
from .emquant_preview import preview_cancel, preview_order


def demo_snapshot() -> tuple[dict, dict]:
    account = "synthetic"
    identity = dict(account_ref=account_reference("emquant", account), run_id="offline", binding_epoch=1)
    buy = dict(**identity, operation="place_order", command_id="demo-buy",
               payload=dict(symbol="600000.XSHG", side="BUY", quantity="200", limit_price="10"))
    sell = dict(**identity, operation="place_order", command_id="demo-sell",
                payload=dict(symbol="000001.XSHE", side="SELL", quantity="100", limit_price="12"))
    cancel = dict(**identity, operation="cancel_order", command_id="demo-cancel",
                  payload=dict(client_order_id="demo-buy"))
    bid = preview_order(account, buy, {"orders": []})
    ask = preview_order(account, sell, {"orders": []})
    if (bid["symbol"] != "SHSE.600000" or bid["order_business(order_biz)"] != "1"
            or ask["symbol"] != "SZSE.000001" or ask["order_business(order_biz)"] != "2"):
        raise GatewayError("合成委托映射检查失败。")

    # Independent downlink fixtures. A preview never changes a holding or balance.
    funds = b"account_id,available,balance,order_frozen(ord_frozen),nav\r\n"
    orders = (b"account_id,sid,scan_name,cl_ord_id,order_id,symbol,order_type,order_business(order_biz),"
              b"status,price,volume,filled_volume(filled_vol),filled_vwap(filledvwap),filled_amount(filled_amt)\r\n"
              b"synthetic,demo-buy,demo-scan,c1,o1,SHSE.600000,1,1,")
    files = {
        "cash.csv": funds + b"synthetic,8010,9010,1000,10000\r\n",
        "position.csv": (
            b"account_id,symbol,side,volume,volume_today(vol_today),available_now(avl_now),vwap,market_value(market_val)\r\n"
            b"synthetic,SHSE.600000,1,100,100,0,9.90,990\r\n"
        ),
        "order_status.csv": orders + b"2,10,200,100,9.90,990\r\n",
        "execution_report.csv": (
            b"account_id,sid,scan_name,cl_ord_id,order_id,exec_id,symbol,order_business(order_biz),"
            b"exec_type,volume,price,amount\r\n"
            b"synthetic,demo-buy,demo-scan,c1,o1,e1,SHSE.600000,1,15,100,9.90,990\r\n"
        ),
    }
    partial = parse_snapshot(files, account)
    request = preview_cancel(account, "demo-scan", cancel, buy, partial)
    if (request["sid"] != bid["sid"] or partial["orders"][0]["status"] != 2
            or partial["cash"]["available"] != "8010" or partial["cash"]["order_frozen"] != "1000"):
        raise GatewayError("合成部成回报或撤单映射检查失败。")
    files["cash.csv"] = funds + b"synthetic,9010,9010,0,10000\r\n"
    files["order_status.csv"] = orders + b"5,10,200,100,9.90,990\r\n"
    canceled = parse_snapshot(files, account)
    if (canceled["orders"][0]["status"] != 5 or canceled["cash"]["order_frozen"] != "0"
            or canceled["cash"]["available"] != "9010" or canceled["positions"][0]["available_now"] != "0"
            or canceled["positions"][0]["volume"] != "100" or canceled["executions"] != partial["executions"]
            or len(canceled["executions"]) != 1):
        raise GatewayError("合成撤单后的资金、持仓或成交核对失败。")
    return partial, canceled
