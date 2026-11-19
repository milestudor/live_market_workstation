import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.main import create_app
from backend.store import Store
from backend.strategy import FAST, SLOW, indicators, simulate

BASE = 1800000000
CLOSES = list(range(30, 10, -1)) + list(range(12, 32)) + list(range(30, 10, -1))
CLOSES[48] = 25


def seed(store, closes=CLOSES, offset=0):
    for index, close in enumerate(closes, start=offset):
        start = BASE + index * 60
        bar(store, start, close, start + 60)


def bar(store, start, close, receipt):
    return store.ingest('AAPL', 'fixture-synthetic', 'bar', start,
                        dict(open=close, high=close, low=close, close=close,
                             volume=1, complete=True), receipt)[0]


def test_incremental_smas_and_crossovers_match_pandas_batch():
    close = pd.Series(CLOSES)
    fast, slow = close.rolling(FAST).mean(), close.rolling(SLOW).mean()
    sign = (fast > slow).astype(int) - (fast < slow).astype(int)
    prior = sign.where(sign != 0).ffill().shift()
    signals = {i: 'buy' if sign[i] > 0 else 'sell'
               for i in close.index if prior[i] in (-1, 1) and sign[i] == -prior[i]}
    points = indicators([dict(time=i, close=p, complete=True) for i, p in enumerate(CLOSES)])
    for i, point in enumerate(points):
        assert point['fast'] == (None if pd.isna(fast[i]) else pytest.approx(fast[i]))
        assert point['slow'] == (None if pd.isna(slow[i]) else pytest.approx(slow[i]))
        assert point['signal'] == signals.get(i)
    assert signals == {27: 'buy', 47: 'sell'}


def test_forming_bar_previews_without_advancing_confirmed_state():
    chart = [dict(time=i, close=p, complete=True) for i, p in enumerate(CLOSES[:27])]
    preview = dict(time=27, close=CLOSES[27], complete=False)
    assert indicators(chart + [preview])[-1]['signal'] == 'buy'
    following = dict(time=28, close=CLOSES[26], complete=True)
    assert indicators(chart + [preview, following])[-1] == indicators(chart + [following])[-1]


def test_pending_fills_fees_and_accounting(tmp_path):
    store = Store(tmp_path / 'sim.sqlite3')
    seed(store)
    pending = simulate(store.strategy_events('AAPL', 28), 'AAPL')
    assert pending['orders'][0]['status'] == 'pending'
    assert pending['account']['cash'] == 10000
    opened = simulate(store.strategy_events('AAPL', 30), 'AAPL')
    assert opened['account'] == dict(cash=9979, shares=1, basis=21, mark=21,
                                     realized=0, unrealized=0, equity=10000)
    result = simulate(store.strategy_events('AAPL', 60), 'AAPL')
    buy, sell = result['orders']
    assert (buy['decision_seq'], buy['fill_seq'], buy['fill_price']) == (28, 29, 20)
    assert (sell['decision_seq'], sell['fill_seq'], sell['fill_price']) == (48, 49, 25)
    assert result['account']['cash'] == result['account']['equity'] == 10003
    assert result['account']['shares'] == 0
    assert result['account']['realized'] == 3
    assert result['account']['unrealized'] == 0
    store.close()


def test_late_revision_and_bulk_backfill_cannot_rewrite_trades(tmp_path):
    store = Store(tmp_path / 'sim.sqlite3')
    seed(store)
    prior = simulate(store.strategy_events('AAPL', 60), 'AAPL')
    bar(store, BASE + 26 * 60, 99, BASE + 62 * 60)
    now = simulate(store.strategy_events('AAPL', 61), 'AAPL')
    assert now['orders'] == prior['orders']
    assert now['account'] == prior['account']
    store.close()

    store = Store(tmp_path / 'bulk.sqlite3')
    for i, close in enumerate(CLOSES):
        bar(store, BASE + i * 60, close, BASE + 100 * 60)
    bulk = simulate(store.strategy_events('AAPL', 60), 'AAPL')
    assert bulk['orders'] == []
    assert bulk['candles_seen'] == 1
    store.close()


def test_api_paper_anchor_isolates_past_orders(tmp_path):
    db = tmp_path / 'sim.sqlite3'
    store = Store(db)
    seed(store, CLOSES[:26])
    store.close()
    with TestClient(create_app(db, live=False)) as client:
        start = client.get('/api/strategy/AAPL?paper=true').json()
        assert start['start'] == start['as_of'] == 26
        assert start['orders'] == []
        seed(client.app.state.market.store, CLOSES[26:], offset=26)
        result = client.get('/api/strategy/AAPL?paper=true&start=26').json()
        assert [order['status'] for order in result['orders']] == ['filled', 'filled']
        assert client.get('/api/strategy/AAPL?start=26&as_of=25').status_code == 422


def test_order_waits_for_new_price_after_decision(tmp_path):
    store = Store(tmp_path / 'sim.sqlite3')
    seed(store, CLOSES[:28])
    decision = BASE + 28 * 60
    late, _ = store.ingest('AAPL', 'fixture-synthetic', 'tick', decision - 1,
                           {'price': 100}, decision + 1)
    assert simulate(store.strategy_events('AAPL', late), 'AAPL')['orders'][0]['status'] == 'pending'
    fill, _ = store.ingest('AAPL', 'fixture-synthetic', 'tick', decision + 1.5,
                           {'price': 20.126}, decision + 2)
    result = simulate(store.strategy_events('AAPL', fill), 'AAPL')
    assert result['orders'][0]['fill_seq'] == fill
    assert result['orders'][0]['fill_price'] == 20.13
    assert result['account']['unrealized'] == -1
    store.close()
