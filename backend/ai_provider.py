"""OpenAI transport. Provider credentials stay on the server."""
import json
import os

import httpx


class Unavailable(Exception):
    pass


class InvalidReply(Exception):
    pass


DECISION_SCHEMA = {
    'type': 'object',
    'properties': {
        'decision': {'type': 'string', 'enum': ['buy', 'sell', 'hold']},
        'explanation': {'type': 'string'},
    },
    'required': ['decision', 'explanation'],
    'additionalProperties': False,
}


class OpenAIProvider:
    def __init__(self):
        self.key = os.getenv('OPENAI_API_KEY', '').strip()
        self.model = os.getenv('MARKET_AI_MODEL', 'gpt-4.1-mini')
        self.audio_model = os.getenv('MARKET_AUDIO_MODEL', 'gpt-realtime')

    async def post(self, path, **body):
        if not self.key:
            raise Unavailable('Set OPENAI_API_KEY on the server to enable AI.')
        try:
            async with httpx.AsyncClient(timeout=18) as client:
                result = await client.post(
                    f'https://api.openai.com/v1/{path}',
                    headers={'Authorization': f'Bearer {self.key}'}, **body)
                result.raise_for_status()
                return result
        except httpx.HTTPStatusError as exc:
            raise Unavailable(f'OpenAI returned HTTP {exc.response.status_code}.') from exc
        except httpx.HTTPError as exc:
            raise Unavailable('Could not reach OpenAI or the request timed out.') from exc

    async def response(self, instructions, context, question='', image=None, schema=None):
        content = [{'type': 'input_text', 'text': json.dumps(
            {'workstation': context, 'question': question}, allow_nan=False)}]
        if image:
            content.append({'type': 'input_image', 'image_url': image, 'detail': 'high'})
        body = dict(model=self.model, store=False, instructions=instructions,
                    input=[{'role': 'user', 'content': content}], max_output_tokens=500)
        if schema:
            body['text'] = {'format': {'type': 'json_schema', 'name': 'paper_decision',
                                       'strict': True, 'schema': schema}}
        result = await self.post('responses', json=body)
        try:
            payload = result.json()
            if payload['status'] != 'completed':
                raise ValueError
            answer = '\n'.join(part['text'] for item in payload['output']
                               if item['type'] == 'message' for part in item['content']
                               if part['type'] == 'output_text').strip()
            if not answer:
                raise ValueError
            return json.loads(answer) if schema else answer
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise InvalidReply('OpenAI did not return a complete, usable response.') from exc

    async def decision(self, context):
        return await self.response(
            'Evaluate only this educational simulation. Return buy, sell, or hold and a short '
            'evidence-based explanation. A crossover sets the allowed direction. Choose hold '
            'if evidence is weak or the account cannot take the action. Do not invent data.',
            context, schema=DECISION_SCHEMA)

    async def audio(self, sdp, context):
        session = {
            'type': 'realtime', 'model': self.audio_model,
            'output_modalities': ['audio'],
            'instructions': ('Explain this fixed workstation snapshot aloud. State the limits '
                             'of the evidence. You have no trade controls. Snapshot: '
                             + json.dumps(context, allow_nan=False)),
            'audio': {'input': {'turn_detection': {'type': 'server_vad'}},
                      'output': {'voice': 'marin'}},
        }
        result = await self.post('realtime/calls', files={
            'sdp': (None, sdp, 'application/sdp'),
            'session': (None, json.dumps(session), 'application/json'),
        })
        if not result.text.startswith('v=0'):
            raise InvalidReply('OpenAI returned an invalid audio session answer.')
        return result.text
