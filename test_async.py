import asyncio
import contextlib
import io
import unittest
from aiohttp import web
from crawl import AsyncCrawler,crawl_site_async,normalize_url

class TestAsync(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.active=0;self.peak=0;self.calls=[]
        async def page(req):
            self.calls.append(req.path)
            self.active+=1;self.peak=max(self.peak,self.active)
            try:
                await asyncio.sleep(.035)
                if req.path=="/":
                    body='<h1>Root</h1>'+''.join(f'<a href="/page/{i}">{i}</a><a href="/page/{i}#dup">D</a>' for i in range(10))+'<a href="https://outside.invalid">Outside</a>'
                else:
                    body='<h1>Child</h1><a href="/">Cycle</a>'
                return web.Response(text=body,content_type="text/html")
            finally:self.active-=1
        app=web.Application();app.router.add_get("/{path:.*}",page)
        self.runner=web.AppRunner(app);await self.runner.setup()
        site=web.TCPSite(self.runner,"127.0.0.1",0);await site.start()
        self.base=f"http://127.0.0.1:{site._server.sockets[0].getsockname()[1]}/"
    async def asyncTearDown(self):await self.runner.cleanup()
    async def test_actual_one_and_three_concurrent(self):
        for concurrency in (1,3):
            self.peak=0;self.calls=[]
            with contextlib.redirect_stdout(io.StringIO()):
                result=await crawl_site_async(self.base,concurrency,12,local=True)
            self.assertEqual(len(result),11)
            self.assertEqual(len(self.calls),11)
            self.assertEqual(self.peak,concurrency)
            print(f"Actual local HTTP concurrency {concurrency}: peak {self.peak}, 11 unique pages")
    async def test_exact_page_cap_and_cleanup(self):
        async with AsyncCrawler(self.base,3,5,local=True) as c:
            with contextlib.redirect_stdout(io.StringIO()):
                res=await c.crawl()
            self.assertEqual(len(res),5);self.assertEqual(len(c.visited),5)
            self.assertTrue(c.should_stop);self.assertFalse(c.all_tasks)
        self.assertTrue(c.session.closed)
        self.assertEqual(len(self.calls),5)
    async def test_lock_duplicate_reservation(self):
        async with AsyncCrawler(self.base,3,5,local=True) as c:
            r=await asyncio.gather(*(c.add_page_visit("same") for _ in range(20)))
            self.assertEqual(sum(r),1)

class TestDenied(unittest.IsolatedAsyncioTestCase):
    async def test_denial_stops_pending_rate_waiters(self):
        calls=[]
        async def page(req):
            calls.append(req.path)
            if req.path=="/":
                return web.Response(text='<a href="/denied">D</a><a href="/next">N</a>',content_type="text/html")
            if req.path=="/denied":
                return web.Response(status=429,text="rate limited")
            return web.Response(text="<h1>Unexpected</h1>",content_type="text/html")
        app=web.Application();app.router.add_get("/{path:.*}",page)
        runner=web.AppRunner(app);await runner.setup()
        site=web.TCPSite(runner,"127.0.0.1",0);await site.start()
        base=f"http://127.0.0.1:{site._server.sockets[0].getsockname()[1]}/"
        try:
            async with AsyncCrawler(base,3,12,local=True) as c:
                c.delay=.15
                with contextlib.redirect_stdout(io.StringIO()):
                    with self.assertRaises(Exception):
                        await c.crawl()
                self.assertTrue(c.stop_network)
                self.assertFalse(c.all_tasks)
            self.assertTrue(c.session.closed)
            self.assertEqual(calls,["/","/denied"])
        finally:await runner.cleanup()
