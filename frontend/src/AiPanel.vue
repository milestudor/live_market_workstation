<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';

const props = defineProps({
  symbol: String, mode: String, cutoff: Number, interval: Number,
  screenshot: Function, datetime: Function, chartReady: Boolean,
});
const bot = ref(null), config = ref(null), busy = ref(false), error = ref('');
const answer = ref(null), preview = ref(null), question = ref(''), thread = ref([]);
const tab = ref('bot'), audioState = ref('Idle'), audioEl = ref(null), voiceActive = ref(false);
const replay = computed(() => props.mode === 'replay');
const selection = () => ({ as_of: replay.value ? (props.cutoff ?? 0) : null });
const identity = () => [props.symbol, props.mode, replay.value ? props.cutoff : null].join(':');
const usd = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });
const money = value => value == null ? '—' : usd.format(value);
let peer, stream, audioRequest, audioTimer, generation = 0, poll;
const suffix = () => replay.value ? `?as_of=${props.cutoff ?? 0}` : '';

async function api(path, data, signal) {
  const response = await fetch(`/api/ai/${path}`, data === undefined ? {} : {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data), signal,
  });
  const result = await response.json();
  if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'Request failed.');
  return result;
}

async function refresh() {
  const key = identity();
  try {
    const data = await api(`bot/${props.symbol}${suffix()}`);
    if (key === identity()) bot.value = data;
  } catch (failure) {
    if (key === identity() && !bot.value && !busy.value) error.value = failure.message;
  }
}

async function submit(kind) {
  const token = ++generation;
  const key = identity();
  const symbol = props.symbol;
  const body = selection();
  error.value = '';
  busy.value = true;
  try {
    if (kind === 'decision') {
      const data = await api(`decision/${symbol}`, body);
      if (token === generation && key === identity()) preview.value = data;
    } else if (kind === 'vision') {
      const image = props.screenshot();
      if (!image) throw new Error('Wait for a populated chart before capturing it.');
      const data = await api(`vision/${symbol}`, {
        ...body, image, interval: props.interval,
        question: 'What do the visible candles and moving averages show?',
      });
      if (token === generation && key === identity()) answer.value = data;
    } else if (kind === 'chat') {
      const prompt = question.value.trim();
      const history = thread.value.at(-1);
      const followup = history ? `Previous question: ${history.question.slice(0, 220)}\nPrevious answer: ${history.answer.slice(0, 330)}\n` : '';
      const data = await api(`chat/${symbol}`, { ...body, question: followup + prompt });
      if (token === generation && key === identity()) {
        thread.value = [...thread.value.slice(-5), { ...data, question: prompt }];
        question.value = '';
      }
    } else {
      const data = await api(`bot/${symbol}/${kind}`, body);
      if (token === generation && key === identity()) bot.value = data;
    }
  } catch (failure) {
    if (token === generation && key === identity()) error.value = failure.message;
  } finally {
    if (token === generation) busy.value = false;
  }
}

function stopAudio(message = 'Idle') {
  clearTimeout(audioTimer);
  audioRequest?.abort();
  audioRequest = null;
  voiceActive.value = false;
  const connection = peer;
  peer = null;
  connection?.close();
  stream?.getTracks().forEach(track => track.stop());
  stream = null;
  if (audioEl.value) audioEl.value.srcObject = null;
  audioState.value = message;
}

async function startAudio() {
  error.value = '';
  const request = new AbortController();
  audioRequest = request;
  voiceActive.value = true;
  const symbol = props.symbol;
  const body = selection();
  audioState.value = 'Requesting microphone…';
  audioTimer = setTimeout(() => {
    if (audioRequest === request) stopAudio('Audio session timed out.');
  }, 25000);
  try {
    if (!navigator.mediaDevices?.getUserMedia || !window.RTCPeerConnection) {
      throw new Error('Microphone or WebRTC is unavailable in this browser.');
    }
    const microphone = await navigator.mediaDevices.getUserMedia({ audio: true });
    if (request.signal.aborted) {
      microphone.getTracks().forEach(track => track.stop());
      return;
    }
    stream = microphone;
    const connection = new RTCPeerConnection();
    peer = connection;
    connection.ontrack = event => {
      if (peer === connection && event.track.kind === 'audio' && audioEl.value) {
        audioEl.value.srcObject = event.streams[0] || new MediaStream([event.track]);
        audioEl.value.play().catch(() => {
          if (peer === connection) audioState.value = 'Connected. Press Play to hear the reply.';
        });
      }
    };
    connection.onconnectionstatechange = () => {
      if (peer !== connection) return;
      if (connection.connectionState === 'connected') {
        clearTimeout(audioTimer);
        audioState.value = 'Connected · Speak to the workstation';
      }
      if (['failed', 'closed', 'disconnected'].includes(connection.connectionState)) {
        stopAudio('Voice connection ended. You can reconnect.');
      }
    };
    const events = connection.createDataChannel('oai-events');
    events.onmessage = event => {
      if (peer !== connection) return;
      try {
        if (JSON.parse(event.data).type === 'error') stopAudio('The audio provider reported a session error.');
      } catch {
        stopAudio('The audio provider sent an invalid session event.');
      }
    };
    for (const track of stream.getAudioTracks()) connection.addTrack(track, stream);
    await connection.setLocalDescription(await connection.createOffer());
    audioState.value = 'Connecting to live audio…';
    const data = await api(`audio/${symbol}`, { ...body, sdp: connection.localDescription.sdp }, request.signal);
    if (request.signal.aborted) return;
    await connection.setRemoteDescription({ type: 'answer', sdp: data.sdp });
  } catch (failure) {
    if (!request.signal.aborted) stopAudio(`Audio unavailable. ${failure.message}`);
  }
}

watch(identity, () => {
  generation++;
  busy.value = false;
  bot.value = answer.value = preview.value = null;
  thread.value = [];
  error.value = '';
  stopAudio();
  refresh();
});
watch(tab, value => {
  error.value = '';
  if (value !== 'audio') stopAudio();
});
onMounted(async () => {
  refresh();
  poll = setInterval(refresh, 1500);
  try {
    config.value = await api('config');
  } catch (failure) {
    error.value = failure.message;
  }
});
onBeforeUnmount(() => { clearInterval(poll); generation++; stopAudio(); });
</script>

<template>
  <section class="strategy-panel ai-panel" aria-labelledby="ai-heading">
    <div class="strategy-header">
      <div>
        <h2 id="ai-heading">AI workstation <span>{{ symbol }} · {{ replay ? 'Replay' : 'Live view' }} · Simulation only</span></h2>
        <p>Review model decisions, ask about the market record, or discuss the chart aloud.</p>
      </div>
      <span v-if="config" class="source-chip" :class="{ warning: !config.configured }">
        {{ config.configured ? config.model : 'AI key missing on server' }}
      </span>
    </div>
    <nav class="mode-switch ai-tabs" aria-label="AI workstation views">
      <button v-for="[id, label] in [['bot', 'Paper bot'], ['chat', 'Chat'], ['vision', 'Chart vision'], ['audio', 'Live voice']]"
              :key="id" :class="{ active: tab === id }" :aria-pressed="tab === id" @click="tab = id">{{ label }}</button>
    </nav>
    <p v-if="error" class="ai-error" role="alert">{{ error }}</p>
    <p v-if="busy" role="status">Working…</p>
    <div v-if="tab === 'bot'">
      <p>Completed 1-minute SMA 5/20 crossovers set the allowed direction. Matching decisions can fill one simulated share at the crossover close with a $1 fee.</p>
      <div class="strategy-actions ai-controls">
        <template v-if="replay">
          <button class="primary-button" :disabled="busy || !cutoff || !chartReady" @click="submit('evaluate')">Evaluate replay</button>
          <button class="text-button" :disabled="busy" @click="submit('reset')">Reset replay account</button>
        </template>
        <button v-else class="primary-button" :disabled="busy || !bot" @click="submit(bot.armed ? 'stop' : 'start')">
          {{ bot?.armed ? 'Stop live paper bot' : 'Start live paper bot' }}
        </button>
        <button class="text-button" :disabled="busy || !chartReady" @click="submit('decision')">Preview decision</button>
      </div>
      <p v-if="bot?.armed_symbols.length && (replay || !bot.armed)" role="status">
        Live bot armed for {{ bot.armed_symbols.join(', ') }}. Switch to its Live view to stop it.
      </p>
      <p v-if="replay">Evaluates the latest new crossover through this receipt. The replay account is separate from the live paper account.</p>
      <p v-else-if="bot?.armed" role="status">{{ bot.busy ? 'Checking a crossover with the model…' : 'Armed. Waiting for a fresh Yahoo crossover. The bot keeps running until stopped or the server exits.' }}</p>
      <div v-if="bot" class="ai-account" aria-label="AI simulated account">
        <div><span>Cash</span><strong>{{ money(bot.account.cash) }}</strong></div>
        <div><span>Shares</span><strong>{{ bot.account.shares }}</strong></div>
        <div><span>Equity at last decision</span><strong>{{ money(bot.account.equity) }}</strong></div>
        <div><span>Realized P/L</span><strong>{{ money(bot.account.realized) }}</strong></div>
      </div>
      <article v-if="preview" class="ai-entry">
        <strong>Preview · {{ preview.result.decision.toUpperCase() }}</strong>
        <p>{{ preview.result.explanation }}</p>
        <small>Receipt {{ preview.context.receipt_cutoff }} · {{ preview.context.source }} · account untouched</small>
      </article>
      <div v-if="!bot?.entries.length" class="ai-empty">No completed crossover evaluated at this position.</div>
      <article v-for="entry in [...(bot?.entries || [])].reverse()" :key="entry.cutoff" class="ai-entry">
        <header>
          <strong>{{ entry.crossover.side === 'buy' ? 'Bullish crossover' : 'Bearish crossover' }} · {{ entry.result?.decision.toUpperCase() ?? 'No usable decision' }}</strong>
          <span class="bar-tag">{{ entry.action === 'skipped' ? 'Skipped' : 'Simulated ' + entry.action }}</span>
        </header>
        <small>Receipt {{ entry.cutoff }} · {{ datetime(entry.crossover.candle_time) }} candle start · {{ entry.crossover.candle_source }} · SMA 5 {{ money(entry.crossover.fast) }} · SMA 20 {{ money(entry.crossover.slow) }}</small>
        <details>
          <summary>Observation timing</summary>
          <small>Latest source {{ entry.source }} at {{ datetime(entry.source_time) }} · Received {{ datetime(entry.receipt_time) }} · Decision receipt {{ datetime(entry.crossover.decision_time) }}</small>
        </details>
        <p v-if="entry.result">{{ entry.result.explanation }}</p>
        <p>{{ entry.reason ?? `1 share at ${money(entry.fill_price)} with a ${money(entry.fee)} fee` }} · Cash {{ money(entry.account.cash) }} · {{ entry.account.shares }} shares · Equity {{ money(entry.account.equity) }}</p>
      </article>
    </div>
    <div v-else-if="tab === 'chat'">
      <p>Ask about recorded prices, moving averages, or what the AI paper bot did at this position.</p>
      <form class="ai-form" @submit.prevent="submit('chat')">
        <label for="ai-question">Question</label>
        <input id="ai-question" v-model="question" maxlength="850" placeholder="Why did the bot hold?" required />
        <button class="primary-button" :disabled="busy || !question.trim()">Ask workstation</button>
      </form>
      <article v-for="(reply, index) in thread" :key="index" class="ai-entry">
        <strong>{{ reply.question }}</strong>
        <p>{{ reply.answer }}</p>
        <small>{{ reply.model }} · Receipt {{ reply.cutoff }}</small>
      </article>
    </div>
    <div v-else-if="tab === 'vision'">
      <p>Send the current chart image to the vision model. Its reply identifies visible patterns and explains what the image cannot establish.</p>
      <button class="primary-button" :disabled="busy || !chartReady" @click="submit('vision')">Interpret chart image</button>
      <article v-if="answer" class="ai-entry">
        <p>{{ answer.answer }}</p>
        <small>{{ answer.model }} · Numeric context at receipt {{ answer.cutoff }}</small>
      </article>
    </div>
    <div v-else>
      <p>Starting voice shares microphone audio and a fixed workstation snapshot with OpenAI. You can end the call at any time.</p>
      <button v-if="!voiceActive" class="primary-button" @click="startAudio">Start live voice</button>
      <button v-else class="primary-button" @click="stopAudio()">End voice session</button>
      <p role="status">{{ audioState }}</p>
      <audio v-show="audioState.startsWith('Connected')" ref="audioEl" controls autoplay aria-label="Live model audio"></audio>
    </div>
  </section>
</template>
