import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from . import workshop
from .main import app


class PlanCancelTests(unittest.IsolatedAsyncioTestCase):
    async def test_disconnect_cancels_model(self):
        started, cancelled = asyncio.Event(), asyncio.Event()

        async def model(*args):
            started.set()
            try:
                await asyncio.Future()
            except asyncio.CancelledError:
                cancelled.set()
                raise

        events = asyncio.Queue()
        await events.put({"type": "http.request", "body": b'{"key":1,"version":0,"action":"plan"}'})
        scope = dict(type="http", method="POST", path="/api/workshop/task", scheme="http",
                     query_string=b"", headers=[(b"host", b"localhost"), (b"content-type", b"application/json")])
        with patch.object(workshop, "database", MagicMock()), \
             patch.object(workshop, "get", return_value={"title": "阅读训练"}), \
             patch.object(workshop, "load", return_value=workshop.Workspace()), \
             patch.object(workshop, "ask", side_effect=model):
            async with asyncio.timeout(3):
                request = asyncio.create_task(app(scope, events.get, AsyncMock()))
                await started.wait()
                await events.put({"type": "http.disconnect"})
                await request
                self.assertTrue(cancelled.is_set())

    async def test_stream_disconnect_cancels_model(self):
        started, cancelled = asyncio.Event(), asyncio.Event()
        async def model(*args):
            started.set()
            try:
                await asyncio.Future()
            finally:
                cancelled.set()
        events = asyncio.Queue()
        await events.put({'type':'http.request','body':b'{"key":1,"version":0,"action":"plan","stream":true}'})
        scope = dict(type='http', method='POST', path='/api/workshop/task', scheme='http',
                     query_string=b'', headers=[(b'host', b'localhost'), (b'content-type', b'application/json')])
        with patch.object(workshop, 'database', MagicMock()), \
             patch.object(workshop, 'get', return_value={'title':'阅读训练'}), \
             patch.object(workshop, 'load', return_value=workshop.Workspace()), \
             patch.object(workshop, 'ask', side_effect=model), self.assertLogs(workshop.log) as logs:
            async with asyncio.timeout(3):
                request = asyncio.create_task(app(scope, events.get, AsyncMock()))
                await started.wait()
                await events.put({'type':'http.disconnect'})
                await request
                await cancelled.wait()
        self.assertIn('status=499', '\n'.join(logs.output))

    async def test_plan_deadline(self):
        async def slow(*args):
            await asyncio.sleep(5)
        with patch.object(workshop, 'PLAN_TOTAL', .02), patch.object(workshop,'ask',side_effect=slow) as ask, \
             self.assertLogs(workshop.log) as logs, self.assertRaises(workshop.HTTPException) as result:
            await workshop.run_plan(7, {'商品':'阅读','策划要求':{}})
        self.assertEqual(result.exception.status_code,504)
        self.assertEqual(ask.await_count,1)
        self.assertIn('total_timeout',logs.output[-1])
