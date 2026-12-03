"""Local HTTP entry points for decisions, paper automation, and interaction."""
import asyncio
import base64
import binascii
import re
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from backend.ai_bot import CROSSOVER_FIELDS
from backend.ai_provider import InvalidReply, Unavailable
from backend.market import SYMBOLS


def local_request(request: Request):
    origin = request.headers.get('origin')
    if origin and urlparse(origin).hostname not in ('localhost', '127.0.0.1', '::1'):
        raise HTTPException(403, 'AI requests must originate from the local workstation.')


router = APIRouter(prefix='/api/ai', dependencies=[Depends(local_request)])


class Selection(BaseModel):
    as_of: int | None = Field(default=None, ge=0)


class Chat(Selection):
    question: str = Field(min_length=1, max_length=1500)


class Vision(Chat):
    image: str = Field(max_length=2_800_000)
    interval: int = Field(ge=60, le=900)


class Audio(Selection):
    sdp: str = Field(min_length=10, max_length=140000)


def assistant(request, symbol):
    if symbol not in SYMBOLS:
        raise HTTPException(404, 'Symbol is not in the watchlist.')
    return request.app.state.assistant


async def provider_call(operation):
    try:
        return await operation
    except InvalidReply as exc:
        raise HTTPException(502, str(exc)) from exc
    except Unavailable as exc:
        raise HTTPException(503, str(exc)) from exc


@router.get('/config')
async def config(request: Request):
    provider = request.app.state.assistant.provider
    return dict(configured=bool(provider.key), model=provider.model, audio_model=provider.audio_model)


@router.post('/decision/{symbol}')
async def decision(request: Request, symbol: str, selection: Selection):
    ai = assistant(request, symbol)
    cutoff = ai.cutoff(selection.as_of)
    context = ai.context(symbol, cutoff, selection.as_of is not None)
    rows = ai.market.store.events_until(symbol, cutoff, 1)
    signal = ai.signal(symbol, rows[0]['seq'] - 1, cutoff) if rows else None
    if signal:
        context['crossover'] = {key: signal[key] for key in CROSSOVER_FIELDS}
    if not context['bars']:
        raise HTTPException(409, 'No market observations at this receipt.')
    result = await provider_call(ai.ask(context))
    return {'result': result, 'context': context, 'action': 'preview only', 'model': ai.provider.model}


@router.get('/bot/{symbol}')
async def status(request: Request, symbol: str, as_of: int | None = None):
    ai = assistant(request, symbol)
    return ai.status(symbol, as_of is not None, as_of)


@router.post('/bot/{symbol}/{operation}')
async def bot(request: Request, symbol: str, operation: str, selection: Selection):
    ai = assistant(request, symbol)
    replay = selection.as_of is not None
    run = ai.run(symbol, replay)
    cutoff = ai.cutoff(selection.as_of)
    if operation == 'start' and not replay:
        if not ai.provider.key:
            raise HTTPException(503, 'Set OPENAI_API_KEY on the server to enable the bot.')
        armed = ai.status(symbol)['armed_symbols']
        if armed and symbol not in armed:
            raise HTTPException(409, f'Stop the live paper bot for {armed[0]} before starting this symbol.')
        if not run.armed:
            run.cursor = cutoff
            run.generation += 1
            run.armed = True
    elif operation == 'stop' and not replay:
        run.armed = False
        run.generation += 1
    elif operation == 'evaluate' and replay:
        if run.busy or cutoff <= run.cursor:
            raise HTTPException(409, 'Advance Replay beyond the last evaluation or reset its simulation.')
        await ai.advance(symbol, cutoff, replay=True)
    elif operation == 'reset' and replay:
        if run.busy:
            raise HTTPException(409, 'Wait for the current evaluation to finish.')
        ai.runs.pop((symbol, True), None)
    else:
        raise HTTPException(422, 'This control is unavailable in the selected mode.')
    return ai.status(symbol, replay, cutoff if replay else None)


def interaction_context(ai, symbol, selection):
    return ai.context(symbol, ai.cutoff(selection.as_of), selection.as_of is not None)


@router.post('/chat/{symbol}')
async def chat(request: Request, symbol: str, body: Chat):
    ai = assistant(request, symbol)
    context = interaction_context(ai, symbol, body)
    answer = await provider_call(ai.provider.response(
        'Explain the workstation using only the attached observations and simulated activity. '
        'Describe missing data and uncertainty. Do not promise returns or claim to place orders.',
        context, body.question))
    return dict(answer=answer, cutoff=context['receipt_cutoff'], model=ai.provider.model)


@router.post('/vision/{symbol}')
async def vision(request: Request, symbol: str, body: Vision):
    ai = assistant(request, symbol)
    try:
        prefix, encoded = body.image.split(',', 1)
        image = base64.b64decode(encoded, validate=True)
        if (prefix != 'data:image/png;base64' or not image.startswith(b'\x89PNG\r\n\x1a\n')
                or body.interval not in (60, 300, 900)):
            raise ValueError
    except (ValueError, binascii.Error) as exc:
        raise HTTPException(422, 'A PNG screenshot of the chart is required.') from exc
    context = interaction_context(ai, symbol, body)
    context['image_interval_seconds'] = body.interval
    answer = await provider_call(ai.provider.response(
        'Interpret the chart image first. Identify visual patterns and uncertainty. The supplied '
        'numeric context uses one-minute data and may differ from the displayed chart interval or '
        'capture time. Distinguish image observations from the numeric context; never place orders.',
        context, body.question, image=body.image))
    return dict(answer=answer, cutoff=context['receipt_cutoff'], model=ai.provider.model)


@router.post('/audio/{symbol}')
async def audio(request: Request, symbol: str, body: Audio):
    ai = assistant(request, symbol)
    if not re.match(r'^v=0\r?\n', body.sdp) or not re.search(r'^m=audio ', body.sdp, re.M):
        raise HTTPException(422, 'A WebRTC audio offer is required.')
    context = interaction_context(ai, symbol, body)
    answer = await provider_call(ai.provider.audio(body.sdp, context))
    return dict(sdp=answer, cutoff=context['receipt_cutoff'], model=ai.provider.audio_model)


async def run_live_bot(ai):
    while True:
        cutoff = ai.cutoff(None)
        await asyncio.gather(*(ai.advance(symbol, cutoff) for (symbol, replay), run
                               in list(ai.runs.items()) if not replay and run.armed))
        await asyncio.sleep(1)
