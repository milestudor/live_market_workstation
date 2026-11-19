<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue';

const props = defineProps({ symbol: String, mode: String, cutoff: Number, datetime: Function });
const backtest = ref(null), paper = ref(null), anchor = ref(null);
const active = ref('backtest'), busy = ref(false), error = ref('');
const result = computed(() => active.value === 'paper' ? paper.value : backtest.value);
let generation = 0;
const usd = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });
const money = (value) => value == null ? '—' : usd.format(value);

async function load(kind, start = null) {
  const token = ++generation;
  const params = new URLSearchParams();
  if (props.mode === 'replay') params.set('as_of', props.cutoff ?? 0);
  if (kind === 'paper') params.set('paper', 'true');
  if (start !== null) params.set('start', start);
  busy.value = true;
  error.value = '';
  try {
    const response = await fetch(`/api/strategy/${props.symbol}?${params}`);
    if (!response.ok) throw new Error(`Strategy request failed (${response.status})`);
    const data = await response.json();
    if (token !== generation) return;
    if (kind === 'backtest') backtest.value = data;
    else {
      anchor.value ??= data.as_of;
      paper.value = data;
    }
  } catch (failure) {
    if (token === generation) error.value = failure.message;
  } finally {
    if (token === generation) busy.value = false;
  }
}

function launchPaper() {
  active.value = 'paper';
  load('paper');
}

watch(() => [props.symbol, props.mode], () => {
  generation++;
  active.value = 'backtest';
  backtest.value = paper.value = anchor.value = null;
  error.value = '';
  busy.value = false;
});
const timer = setInterval(() => {
  if (active.value === 'paper' && anchor.value !== null && !busy.value) load('paper', anchor.value);
}, 10000);
onBeforeUnmount(() => { clearInterval(timer); generation++; });

const equity = computed(() => {
  const points = result.value?.equity || [];
  if (points.length < 2) return '';
  const low = Math.min(...points.map(p => p.value));
  const high = Math.max(...points.map(p => p.value));
  const span = points.at(-1).time - points[0].time;
  return points.map(p => `${8 + 584 * (p.time - points[0].time) / span},${high === low ? 44 : 80 - 72 * (p.value - low) / (high - low)}`).join(' ');
});
</script>

<template>
  <section class="strategy-panel" aria-labelledby="strategy-heading">
    <div class="strategy-header">
      <div>
        <h2 id="strategy-heading">Strategy lab <span>{{ symbol }} · 1m · Simulation</span></h2>
        <p>SMA 5 crosses above SMA 20 to buy one share. A downward cross exits. Only completed 1-minute candles can trigger orders.</p>
      </div>
      <div class="strategy-actions">
        <button class="primary-button" :disabled="busy" @click="active = 'backtest'; load('backtest')">Run backtest</button>
        <button v-if="mode === 'live'" class="text-button" :disabled="busy" @click="anchor === null ? launchPaper() : active = 'paper'">
          {{ anchor === null ? 'Start paper session' : 'View paper session' }}
        </button>
      </div>
    </div>
    <p v-if="error" role="alert">{{ error }}</p>
    <p v-if="busy && !result" role="status">Reading saved receipts…</p>
    <template v-if="result">
      <p class="strategy-meta">
        {{ active === 'paper' ? 'Paper session · orders from new receipts only' : 'Backtest · latest 25,000 saved receipts at this cutoff' }}
        · {{ result.candles_seen }} decision checkpoints · Receipt {{ result.as_of }}
        <strong v-if="result.sources.includes('fixture-synthetic')"> · SYNTHETIC FIXTURE</strong>
        <span v-else-if="result.sources.length"> · {{ result.sources.join(' + ') }}</span>
      </p>
      <dl class="strategy-metrics">
        <div><dt>Equity</dt><dd>{{ money(result.account.equity) }}</dd></div>
        <div><dt>Cash</dt><dd>{{ money(result.account.cash) }}</dd></div>
        <div><dt>Position</dt><dd>{{ result.account.shares }} shares</dd></div>
        <div><dt>Cost basis</dt><dd>{{ money(result.account.basis) }}</dd></div>
        <div><dt>Realized P&amp;L</dt><dd>{{ money(result.account.realized) }}</dd></div>
        <div><dt>Unrealized P&amp;L</dt><dd>{{ money(result.account.unrealized) }}</dd></div>
        <div><dt>Return</dt><dd>{{ result.return_pct.toFixed(3) }}%</dd></div>
        <div><dt>Minute drawdown</dt><dd>{{ result.drawdown_pct.toFixed(3) }}%</dd></div>
      </dl>
      <div v-if="equity" class="equity-view">
        <strong>Equity over receipt time</strong>
        <svg viewBox="0 0 600 88" preserveAspectRatio="none" role="img" aria-label="Simulated account equity over receipt time">
          <polyline :points="equity" fill="none" stroke="#77d8bf" stroke-width="2" vector-effect="non-scaling-stroke" />
        </svg>
        <div><span>{{ datetime(result.equity[0].time) }}</span><span>{{ datetime(result.equity.at(-1).time) }}</span></div>
      </div>
      <h3>Order &amp; fill history</h3>
      <p v-if="!result.orders.length">No orders in this run. A quiet feed or insufficient completed candles can leave the account flat.</p>
      <div v-else class="strategy-table" tabindex="0" aria-label="Scrollable simulated trade history">
        <table>
          <thead><tr><th>Decision received</th><th>Order</th><th>Status</th><th>Fill received</th><th>Fill price</th><th>Fee</th></tr></thead>
          <tbody>
            <tr v-for="order in [...result.orders].reverse()" :key="order.decision_seq">
              <td>{{ datetime(order.decision_time) }} · #{{ order.decision_seq }}</td>
              <td>{{ order.side }} {{ order.quantity }}</td><td>{{ order.status }}<span v-if="order.reason"> · {{ order.reason }}</span></td>
              <td>{{ order.fill_time ? `${datetime(order.fill_time)} · #${order.fill_seq}` : '—' }}</td>
              <td>{{ money(order.fill_price) }}</td><td>{{ money(order.fee) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="strategy-meta">$10,000 starting cash · $1 per fill · Long-only · Fills use a later eligible receipt · No modeled spread, slippage or liquidity.</p>
    </template>
  </section>
</template>
