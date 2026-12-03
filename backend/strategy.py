"""SMA signals and receipt-ordered, long-only simulation."""
from collections import deque
from decimal import Decimal, ROUND_HALF_UP
from itertools import groupby
from math import fsum

FAST, SLOW = 5, 20
INITIAL_CASH = Decimal('10000.00')
FEE = Decimal('1.00')
CENT = Decimal('0.01')


def averages(values):
    fast = fsum(values[-FAST:]) / FAST if len(values) >= FAST else None
    slow = fsum(values[-SLOW:]) / SLOW if len(values) >= SLOW else None
    return fast, slow


class SMA:
    def __init__(self):
        self.closes = deque(maxlen=SLOW)
        self.previous_side = 0

    def add(self, close):
        self.closes.append(close)
        fast, slow = averages(list(self.closes))
        signal = None
        if slow is not None:
            side = (fast > slow) - (fast < slow)
            if side and self.previous_side and side != self.previous_side:
                signal = 'buy' if side > 0 else 'sell'
            self.previous_side = side or self.previous_side
        return fast, slow, signal


def indicators(chart):
    sma = SMA()
    points = []
    for bar in chart:
        # An unfinished candle may display a preview without advancing the
        # confirmed series or affecting the next completed candle's crossover.
        candidate = sma
        if not bar['complete']:
            candidate = SMA()
            candidate.closes.extend(sma.closes)
            candidate.previous_side = sma.previous_side
        fast, slow, signal = candidate.add(bar['close'])
        points.append(dict(time=bar['time'], fast=fast, slow=slow,
                           signal=signal, complete=bar['complete']))
    return points


def money(value):
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def simulate(events, symbol, start_after=0):
    """Evaluate only after a receipt group, with at most one pending order."""
    cash, basis, realized = INITIAL_CASH, Decimal(0), Decimal(0)
    held = 0
    pending = None
    orders, equity = [], []
    latest_closed = -1
    last_side = 0
    bars, ticks = {}, {}
    mark = None
    mark_time = -1
    clock = 0
    cutoff = 0
    candles_seen = 0
    sources = set()

    def account():
        market_value = (mark or Decimal(0)) * held
        return dict(cash=float(cash), shares=held, basis=float(basis), mark=float(mark) if mark is not None else None,
                    realized=float(realized), unrealized=float(market_value - basis),
                    equity=float(cash + market_value))

    for receipt, group in groupby(events, key=lambda event: event['receipt_time']):
        clock = max(clock, receipt)
        rows = list(group)
        cutoff = rows[-1]['seq']
        for event in rows:
            source_time = event['source_time']
            bucket = int(source_time) // 60 * 60
            payload = event['payload']
            sources.add(event['source'])
            price = None
            if event['kind'] == 'tick' and source_time <= clock:
                if bucket not in ticks or source_time >= ticks[bucket][0]:
                    ticks[bucket] = source_time, payload['price'], event['source']
                price, observed_at = payload['price'], source_time
            elif event['kind'] == 'bar' and source_time + 60 <= clock and payload.get('complete'):
                bars[bucket] = payload['close'], event['source']
                price, observed_at = payload['close'], source_time + 60

            if price is None:
                continue
            if observed_at >= mark_time:
                mark, mark_time = money(price), observed_at

            if (pending and receipt > pending['decision_time']
                    and source_time >= pending['decision_time']
                    and event['revision'] == 1 and not event['duplicate']):
                fill = money(price)
                if pending['side'] == 'buy' and cash < fill + FEE:
                    pending.update(status='rejected', reason='Insufficient cash')
                else:
                    if pending['side'] == 'buy':
                        basis, held = fill + FEE, 1
                        cash -= basis
                    else:
                        proceeds = fill - FEE
                        cash += proceeds
                        realized += proceeds - basis
                        basis, held = Decimal(0), 0
                    pending.update(status='filled', fill_price=float(fill), fee=float(FEE),
                                   fill_time=receipt, fill_seq=event['seq'], fill_source_time=source_time)
                pending = None

        # A bulk backfill becomes visible all at once. It can warm the
        # averages, but its internal crossovers never become past orders.
        closed = sorted(t for t in bars.keys() | ticks.keys() if t + 60 <= clock)
        if closed and closed[-1] > latest_closed:
            latest_closed = closed[-1]
            candles_seen += 1
            closes = [ticks[t][1] if t in ticks else bars[t][0] for t in closed[-SLOW:]]
            if len(closes) == SLOW:
                fast, slow = averages(closes)
                side = (fast > slow) - (fast < slow)
                if cutoff > start_after and side and last_side and side != last_side:
                    order = dict(side='buy' if side > 0 else 'sell', quantity=1,
                                 candle_time=latest_closed, decision_time=clock, decision_seq=cutoff,
                                 fast=fast, slow=slow, close=closes[-1],
                                 candle_source=(ticks[latest_closed][-1] if latest_closed in ticks
                                                else bars[latest_closed][-1]))
                    if pending:
                        order.update(status='skipped', reason='An order is already pending')
                    elif (side > 0 and held) or (side < 0 and not held):
                        order.update(status='skipped', reason='Position limit' if held else 'No shares to sell')
                    else:
                        order.update(status='pending')
                        pending = order
                    orders.append(order)
                last_side = side or last_side
            # Keep the latest observed buckets by count, including across gaps.
            if len(closed) > SLOW:
                keep_from = closed[-SLOW - 1]
                bars = {t: value for t, value in bars.items() if t >= keep_from}
                ticks = {t: value for t, value in ticks.items() if t >= keep_from}

        if cutoff > start_after and (mark is not None or equity):
            sample = dict(time=clock, value=account()['equity'])
            if equity and int(equity[-1]['time']) // 60 == int(clock) // 60:
                equity[-1] = sample
            else:
                equity.append(sample)

    result = account()
    peak, drawdown = float(INITIAL_CASH), 0
    for point in equity:
        peak = max(peak, point['value'])
        drawdown = max(drawdown, (peak - point['value']) / peak * 100)
    return dict(symbol=symbol, initial_cash=float(INITIAL_CASH), account=result, orders=orders,
                equity=equity, return_pct=(result['equity'] / float(INITIAL_CASH) - 1) * 100,
                drawdown_pct=drawdown, candles_seen=candles_seen, cutoff=cutoff, sources=sorted(sources))
