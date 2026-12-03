import base64
import json
import math

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.ai_provider import OpenAIProvider, Unavailable
from backend.main import create_app
from backend.store import Store
from backend.strategy import simulate


class MockProvider:
    key = 'test-only'
    model = 'mock-text-vision'
    audio_model = 'mock-audio'

    def __init__(self, result):
        self.result = result
        self.requests = []

    async def decision(self, context):
        self.requests.append(context)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result

    async def response(self, instructions, context, question, image=None):
        self.requests.append((context, question, image))
        return 'Mock explanation grounded in the captured context.'

    async def audio(self, sdp, context):
        self.requests.append((sdp, context))
        raise Unavailable('Mock audio session failure.')


@pytest.fixture
def fixture(tmp_path):
    db = tmp_path / 'ai.sqlite3'
    store = Store(db)
    start = 1793716200
    for index in range(125):
        ts = start + index * 60
        price = 120 + math.sin(index / 9) * 5
        store.ingest('AAPL', 'fixture-synthetic', 'bar', ts, {
            'open': price, 'high': price, 'low': price, 'close': price,
            'volume': 1000, 'complete': True,
        }, ts + 60)
    orders = simulate(store.events('AAPL'), 'AAPL')['orders']
    buy_index = next(index for index, order in enumerate(orders) if order['side'] == 'buy')
    buy, sell = orders[buy_index:buy_index + 2]
    store.close()
    return db, buy, sell


def test_replay_model_decision_and_account(fixture):
    db, buy, sell = fixture
    mock = MockProvider({'decision': 'buy', 'explanation': 'The fast average crossed up.'})
    with TestClient(create_app(db, live=False, ai_provider=mock)) as client:
        seq = buy['decision_seq']
        preview = client.post('/api/ai/decision/AAPL', json={'as_of': seq}).json()
        assert preview['action'] == 'preview only'
        assert preview['context']['crossover']['side'] == 'buy'
        assert client.get(f'/api/ai/bot/AAPL?as_of={seq}').json()['account']['shares'] == 0

        result = client.post('/api/ai/bot/AAPL/evaluate', json={'as_of': seq}).json()
        entry = result['entries'][0]
        assert entry['action'] == 'buy'
        assert entry['fee'] == 1
        assert result['account']['cash'] == pytest.approx(10000 - entry['fill_price'] - 1)
        assert result['account']['shares'] == 1
        assert mock.requests[-1]['source'] == 'fixture-synthetic'
        assert mock.requests[-1]['receipt_cutoff'] == seq
        assert max(bar['time'] for bar in mock.requests[-1]['bars']) <= buy['candle_time']
        assert client.get(f'/api/ai/bot/AAPL?as_of={seq - 1}').json()['account']['shares'] == 0
        assert client.get('/api/ai/bot/AAPL').json()['account']['shares'] == 0
        assert client.post('/api/ai/bot/AAPL/evaluate', json={'as_of': seq}).status_code == 409

        mock.result = {'decision': 'sell', 'explanation': 'The fast average crossed down.'}
        result = client.post('/api/ai/bot/AAPL/evaluate', json={'as_of': sell['decision_seq']}).json()
        exit_entry = result['entries'][-1]
        assert exit_entry['action'] == 'sell'
        assert result['account']['shares'] == 0
        assert result['account']['realized'] == pytest.approx(exit_entry['fill_price'] - entry['fill_price'] - 2)


@pytest.mark.parametrize(('result', 'reason', 'status'), [
    ({'decision': 'buy', 'explanation': '', 'quantity': 100}, 'failed local validation', 502),
    ({'decision': 'sell', 'explanation': 'Mismatch'}, 'disagrees', 200),
    ({'decision': 'hold', 'explanation': 'Uncertain'}, 'chose to hold', 200),
    (Unavailable('Mock service unavailable'), 'Mock service unavailable', 503),
])
def test_decision_failures_never_trade(fixture, result, reason, status):
    db, buy, _ = fixture
    with TestClient(create_app(db, live=False, ai_provider=MockProvider(result))) as client:
        body = {'as_of': buy['decision_seq']}
        assert client.post('/api/ai/decision/AAPL', json=body).status_code == status
        state = client.post('/api/ai/bot/AAPL/evaluate', json=body).json()
        assert reason in state['entries'][0]['reason']
        assert state['entries'][0]['action'] == 'skipped'
        assert state['account']['cash'] == 10000


def test_interaction_context_and_audio_unavailability(fixture):
    db, buy, _ = fixture
    mock = MockProvider({'decision': 'hold', 'explanation': 'Wait.'})
    with TestClient(create_app(db, live=False, ai_provider=mock)) as client:
        seq = buy['decision_seq']
        client.post('/api/ai/bot/AAPL/evaluate', json={'as_of': seq})
        body = {'as_of': seq, 'question': 'Why was there no fill?'}
        assert client.post('/api/ai/chat/AAPL', json=body).json()['cutoff'] == seq
        context, question, _ = mock.requests[-1]
        assert context['recent_ai_activity'][0]['reason'] == 'The model chose to hold.'
        assert question == body['question']
        image = 'data:image/png;base64,' + base64.b64encode(b'\x89PNG\r\n\x1a\nmock').decode()
        assert client.post('/api/ai/vision/AAPL', json=body | {'image': image, 'interval': 300}).status_code == 200
        assert mock.requests[-1][0]['image_interval_seconds'] == 300
        assert mock.requests[-1][2] == image
        assert client.post('/api/ai/vision/AAPL', json=body | {'image': 'invalid', 'interval': 60}).status_code == 422
        result = client.post('/api/ai/audio/AAPL', json={'as_of': seq, 'sdp': 'v=0\r\nm=audio 9 UDP/TLS/RTP/SAVPF 111\r\n'})
        assert result.status_code == 503
        assert 'Mock audio session failure' in result.json()['detail']
        assert client.post('/api/ai/bot/AAPL/start', json={}, headers={'Origin': 'https://example.org'}).status_code == 403


def test_provider_http_contract_and_missing_key(fixture, monkeypatch):
    db, buy, _ = fixture
    provider = OpenAIProvider()
    monkeypatch.setattr(provider, 'key', '')
    body = {'as_of': buy['decision_seq']}
    with TestClient(create_app(db, live=False, ai_provider=provider)) as client:
        assert client.post('/api/ai/decision/AAPL', json=body).status_code == 503
    monkeypatch.setattr(provider, 'key', 'test-only')
    real_client = httpx.AsyncClient
    def handler(request):
        assert request.headers['Authorization'] == 'Bearer test-only'
        if request.url.path == '/v1/responses':
            payload = json.loads(request.content)
            assert payload['store'] is False
            assert payload['text']['format']['strict'] is True
            return httpx.Response(200, json={'status': 'completed', 'output': [
                {'type': 'message', 'content': [{'type': 'output_text', 'text': '{"decision":"hold","explanation":"Mock HTTP response."}'}]},
            ]})
        assert request.url.path == '/v1/realtime/calls'
        assert 'multipart/form-data' in request.headers['Content-Type']
        assert b'"server_vad"' in request.content and b'm=audio' in request.content
        return httpx.Response(201, text='v=0\r\nm=audio 9 UDP/TLS/RTP/SAVPF 111\r\n')
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs))
    with TestClient(create_app(db, live=False, ai_provider=provider)) as client:
        assert client.post('/api/ai/decision/AAPL', json=body).json()['result']['decision'] == 'hold'
        result = client.post('/api/ai/audio/AAPL', json={'as_of': buy['decision_seq'], 'sdp': 'v=0\r\nm=audio 9 UDP/TLS/RTP/SAVPF 111\r\n'})
        assert result.json()['sdp'].startswith('v=0')


@pytest.mark.parametrize('age', [1, 180])
def test_armed_live_bot_requires_a_fresh_crossover(tmp_path, monkeypatch, age):
    import time
    from types import SimpleNamespace

    db = tmp_path / 'live-bot.sqlite3'
    start = 1793716200
    monkeypatch.setattr('backend.ai_bot.time', SimpleNamespace(time=lambda: start + 52 * 60 + age))

    def tick(store, index):
        ts = start + index * 60
        store.ingest('AAPL', 'yahoo-stream', 'tick', ts + 1,
                     {'price': 120 + math.sin(index / 9) * 5}, ts + 60)

    # The timestamps and source string below exercise the live gate with mocked inputs.
    store = Store(db)
    for index in range(51):
        tick(store, index)
    store.close()
    mock = MockProvider({'decision': 'buy', 'explanation': 'Confirmed upward cross.'})
    with TestClient(create_app(db, live=False, ai_provider=mock)) as client:
        assert client.post('/api/ai/bot/AAPL/start', json={}).json()['armed']
        assert client.post('/api/ai/bot/MSFT/start', json={}).status_code == 409
        store = Store(db)
        tick(store, 51)
        store.close()
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline:
            state = client.get('/api/ai/bot/AAPL').json()
            if state['entries']:
                break
            time.sleep(.05)
        assert state['entries']
        if age == 1:
            assert state['entries'][0]['action'] == 'buy'
            assert state['account']['shares'] == 1
            assert len(mock.requests) == 1
        else:
            assert state['entries'][0]['action'] == 'skipped'
            assert 'requires a recent Yahoo' in state['entries'][0]['reason']
            assert state['account']['shares'] == 0
            assert mock.requests == []
        assert not client.post('/api/ai/bot/AAPL/stop', json={}).json()['armed']
