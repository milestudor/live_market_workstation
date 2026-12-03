"""An opt-in, one-share AI simulation keyed to immutable receipt cutoffs."""
from collections import deque
from dataclasses import dataclass, field
from decimal import Decimal
import math
import time

from backend.ai_provider import InvalidReply, Unavailable
from backend.strategy import FEE, INITIAL_CASH, money, simulate

CROSSOVER_FIELDS = ('side', 'candle_time', 'decision_seq', 'decision_time',
                    'fast', 'slow', 'close', 'candle_source')


@dataclass
class PaperAccount:
    cash: Decimal = INITIAL_CASH
    basis: Decimal = Decimal(0)
    shares: int = 0
    realized: Decimal = Decimal(0)

    def state(self, mark=None):
        price = money(mark) if mark is not None else self.basis
        value = price * self.shares
        return dict(cash=float(self.cash), basis=float(self.basis), shares=self.shares,
                    realized=float(self.realized), unrealized=float(value - self.basis),
                    mark=mark, equity=float(self.cash + value))

    def apply(self, side, price):
        if side == 'buy':
            if self.shares:
                return 'Position limit reached.'
            if self.cash < price + FEE:
                return 'Insufficient simulated cash.'
            self.basis, self.shares = price + FEE, 1
            self.cash -= self.basis
        else:
            if not self.shares:
                return 'No simulated shares to sell.'
            proceeds = price - FEE
            self.cash += proceeds
            self.realized += proceeds - self.basis
            self.basis, self.shares = Decimal(0), 0
        return None


@dataclass
class Run:
    cursor: int = 0
    account: PaperAccount = field(default_factory=PaperAccount)
    entries: deque = field(default_factory=lambda: deque(maxlen=20))
    busy: bool = False
    armed: bool = False
    generation: int = 0
    mark: float | None = None


class TradingAssistant:
    def __init__(self, market, provider):
        self.market, self.provider = market, provider
        self.runs = {}

    def run(self, symbol, replay=False):
        return self.runs.setdefault((symbol, replay), Run())

    def cutoff(self, as_of):
        latest = self.market.store.latest_sequence()
        return latest if as_of is None else min(as_of, latest)

    def context(self, symbol, as_of, replay=False):
        snapshot = self.market.snapshot(symbol, 60, as_of)
        run = self.run(symbol, replay)
        activity = [entry for entry in run.entries if entry['cutoff'] <= as_of]
        account = (activity[-1]['account'] if activity else PaperAccount().state()) if replay else run.account.state(snapshot['price'])
        return dict(symbol=symbol, receipt_cutoff=as_of, mode='replay' if replay else 'live',
                    as_of_time=snapshot['as_of_time'], source=snapshot['source'],
                    source_time=snapshot['source_time'], receipt_time=snapshot['receipt_time'],
                    bars=snapshot['candles'][-20:], indicators=snapshot['indicators'][-4:],
                    simulated_account=account, recent_ai_activity=activity[-3:])

    def status(self, symbol, replay=False, cutoff=None):
        run = self.run(symbol, replay)
        entries = [entry for entry in run.entries if cutoff is None or entry['cutoff'] <= cutoff]
        account = entries[-1]['account'] if replay and entries else (
            PaperAccount().state() if replay else run.account.state(run.mark))
        return dict(armed=run.armed, busy=run.busy, cursor=run.cursor, account=account,
                    entries=entries, model=self.provider.model,
                    armed_symbols=[key[0] for key, active in self.runs.items()
                                   if not key[1] and active.armed])

    async def ask(self, context):
        result = await self.provider.decision(context)
        if (not isinstance(result, dict) or set(result) != {'decision', 'explanation'}
                or result['decision'] not in ('buy', 'sell', 'hold')
                or not isinstance(result['explanation'], str)
                or not 1 <= len(result['explanation'].strip()) <= 1200):
            raise InvalidReply('Model decision failed local validation.')
        return result

    def signal(self, symbol, start, cutoff):
        rows = self.market.store.strategy_events(symbol, cutoff, start)
        orders = simulate(rows, symbol, start)['orders']
        return orders[-1] if orders else None

    async def advance(self, symbol, cutoff, replay=False):
        run = self.run(symbol, replay)
        if run.busy or cutoff <= run.cursor or (not replay and not run.armed):
            return
        start, generation = run.cursor, run.generation
        run.cursor = cutoff
        run.busy = True
        try:
            signal = self.signal(symbol, start, cutoff)
            if not signal:
                return
            seq = signal['decision_seq']
            context = self.context(symbol, seq, replay)
            price = signal['close']
            run.mark = price
            context.update(crossover={key: signal[key] for key in CROSSOVER_FIELDS},
                           simulated_account=run.account.state(price))
            entry = dict(cutoff=seq, crossover=context['crossover'], source=context['source'],
                         source_time=context['source_time'], receipt_time=context['receipt_time'],
                         result=None, action='skipped', reason=None)
            try:
                if not replay and (
                    context['source'] != 'yahoo-stream'
                    or signal['candle_source'] != 'yahoo-stream'
                    or not 0 <= time.time() - context['source_time'] <= 120
                    or not 0 <= time.time() - signal['candle_time'] - 60 <= 120
                ):
                    entry['reason'] = 'Live automation requires a recent Yahoo stream observation and completed crossover.'
                else:
                    entry['result'] = await self.ask(context)
                    side = entry['result']['decision']
                    if not replay and (run.generation != generation or not run.armed):
                        entry['reason'] = 'Bot was stopped while the model was responding.'
                    elif not replay and (
                        time.time() - context['source_time'] > 120
                        or time.time() - signal['candle_time'] - 60 > 120
                    ):
                        entry['reason'] = 'The live observation or crossover expired while the model was responding.'
                    elif side == 'hold':
                        entry['reason'] = 'The model chose to hold.'
                    elif side != signal['side']:
                        entry['reason'] = 'Model direction disagrees with the confirmed crossover.'
                    elif not math.isfinite(price) or money(price) <= FEE:
                        entry['reason'] = 'Reference price cannot support a simulated fill.'
                    else:
                        entry['reason'] = run.account.apply(side, money(price))
                        if entry['reason'] is None:
                            entry.update(action=side, fill_price=float(money(price)), fee=float(FEE))
            except (InvalidReply, Unavailable) as exc:
                entry['reason'] = str(exc)
            entry['account'] = run.account.state(price)
            run.entries.append(entry)
        finally:
            run.busy = False
