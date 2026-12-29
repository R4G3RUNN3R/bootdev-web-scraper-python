from urllib.parse import urlsplit

def normalize_url(url):
    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Expected an absolute HTTP(S) URL")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("URLs containing credentials are not supported")
    return parsed.netloc.lower() + parsed.path.rstrip("/")

from bs4 import BeautifulSoup, Tag

def get_heading_from_html(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    tag = soup.find("h1") or soup.find("h2")
    return tag.get_text(strip=True) if isinstance(tag,Tag) else ""

def get_first_paragraph_from_html(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    main = soup.find("main")
    tag = main.find("p") if isinstance(main,Tag) else None
    if tag is None:
        tag = soup.find("p")
    return tag.get_text(strip=True) if isinstance(tag,Tag) else ""

from urllib.parse import urljoin

def _extract_urls(html, base_url, tag, attr):
    soup = BeautifulSoup(html, "html.parser")
    result = []
    for element in soup.find_all(tag):
        value = element.get(attr)
        if not isinstance(value,str) or not value.strip():
            continue
        try:
            full = urljoin(base_url,value)
            parsed = urlsplit(full)
            if parsed.scheme in ("http","https") and parsed.netloc and parsed.username is None and parsed.password is None:
                result.append(full)
        except ValueError:
            continue
    return result

def get_urls_from_html(html,base_url):
    return _extract_urls(html,base_url,"a","href")

def get_images_from_html(html,base_url):
    return _extract_urls(html,base_url,"img","src")

from typing import TypedDict
class PageData(TypedDict):
    url: str
    heading: str
    first_paragraph: str
    outgoing_links: list[str]
    image_urls: list[str]

def extract_page_data(html: str,page_url: str) -> PageData:
    return {
        "url":page_url,
        "heading":get_heading_from_html(html),
        "first_paragraph":get_first_paragraph_from_html(html),
        "outgoing_links":get_urls_from_html(html,page_url),
        "image_urls":get_images_from_html(html,page_url),
    }

from net import get_html

from urllib.parse import urldefrag
from urllib.robotparser import RobotFileParser
from net import Fetcher,validate_url,USER_AGENT,PRACTICE,SCOPE

def crawl_page(base_url,current_url=None,page_data=None,*,_visited=None,_fetcher=None,_robots=None,local=False):
    if page_data is None:
        page_data={}
    if current_url is None:
        current_url=base_url
    if _visited is None:
        _visited=set()
    if _fetcher is None:
        _fetcher=Fetcher(local=local,max_requests=12)
    if _robots is None and not local:
        if urlsplit(base_url).hostname!=PRACTICE or not urlsplit(base_url).path.startswith(SCOPE):
            raise ValueError("Not an authorized practice crawl")
        _robots=RobotFileParser()
        _robots.parse(Fetcher(max_requests=1).fetch("https://"+PRACTICE+"/robots.txt",robots=True).splitlines())
        if not _robots.can_fetch(USER_AGENT,base_url):raise ValueError("robots disallows practice path")
    url=urldefrag(current_url).url
    try:
        if urlsplit(url).netloc.lower()!=urlsplit(base_url).netloc.lower():
            return page_data
        validate_url(url,local=local)
        if _robots is not None and not _robots.can_fetch(USER_AGENT,url):
            return page_data
        key=normalize_url(url)
    except ValueError:
        return page_data
    if key in _visited or len(_visited)>=_fetcher.max_requests:
        return page_data
    _visited.add(key)
    print(f"Crawling {url}")
    html=_fetcher.fetch(url)
    data=extract_page_data(html,url)
    page_data[key]=data
    for link in data["outgoing_links"]:
        crawl_page(base_url,link,page_data,_visited=_visited,_fetcher=_fetcher,_robots=_robots,local=local)
    return page_data

import asyncio
import aiohttp
import ipaddress
import time
from net import LIMIT,TEST_SITE

class PublicResolver(aiohttp.resolver.ThreadedResolver):
    async def resolve(self,host,port=0,family=0):
        if host not in (PRACTICE,TEST_SITE):
            raise ValueError("Unapproved resolver host")
        results=await super().resolve(host,port,family)
        if not results or any(not ipaddress.ip_address(r["host"]).is_global for r in results):
            raise ValueError("Private or reserved DNS result")
        return results

class AsyncCrawler:
    def __init__(self,base_url,max_concurrency=3,max_pages=12,*,local=False):
        self.base_url=base_url
        self.base_domain=urlsplit(base_url).netloc.lower()
        self.local=local
        validate_url(base_url,local=local,check_dns=False)
        host=urlsplit(base_url).hostname
        cap=25 if host==TEST_SITE else 20 if host==PRACTICE else 12
        if not 1<=max_concurrency<=10 or not 1<=max_pages<=cap:
            raise ValueError("Concurrency or page limit outside approved range")
        self.page_data={}
        self.visited=set()
        self.lock=asyncio.Lock()
        self.rate_lock=asyncio.Lock()
        self.max_concurrency=max_concurrency
        self.max_pages=max_pages
        self.semaphore=asyncio.Semaphore(max_concurrency)
        self.session=None
        self.robots=None
        self.should_stop=False
        self.stop_network=False
        self.all_tasks=set()
        self.last_request=0.0
        self.delay=0.0 if local else 1.0

    async def __aenter__(self):
        if not self.local:
            host=urlsplit(self.base_url).hostname
            if host not in (PRACTICE,TEST_SITE):raise ValueError("Not an approved crawler target")
            raw=await asyncio.to_thread(Fetcher(max_requests=1).fetch,"https://"+host+"/robots.txt",robots=True)
            self.robots=RobotFileParser()
            self.robots.parse(raw.splitlines())
            if not self.robots.can_fetch(USER_AGENT,self.base_url):
                raise ValueError("robots disallows crawler base")
            self.delay=max(1.0,float(self.robots.crawl_delay(USER_AGENT) or 0))
            self.last_request=time.monotonic()
        resolver=None if self.local else PublicResolver()
        connector=aiohttp.TCPConnector(limit=self.max_concurrency,resolver=resolver)
        self.session=aiohttp.ClientSession(connector=connector,cookie_jar=aiohttp.DummyCookieJar(),
            trust_env=False, timeout=aiohttp.ClientTimeout(total=15,connect=5,sock_read=10),
            headers={"User-Agent":USER_AGENT,"Accept":"text/html"})
        return self

    async def __aexit__(self,exc_type,exc_val,exc_tb):
        if exc_type is not None:
            self.stop_network=True
        tasks=list(self.all_tasks)
        if tasks:
            for task in tasks: task.cancel()
            await asyncio.gather(*tasks,return_exceptions=True)
        if self.session is not None:
            await self.session.close()

    async def add_page_visit(self,normalized_url):
        async with self.lock:
            if self.should_stop or normalized_url in self.visited:return False
            if len(self.visited)>=self.max_pages:
                self.should_stop=True
                print("Reached maximum number of pages to crawl.")
                return False
            self.visited.add(normalized_url)
            return True

    async def get_html(self,url):
        validate_url(url,local=self.local,check_dns=False)
        async with self.rate_lock:
            if self.stop_network:raise RuntimeError("Network halted after error")
            await asyncio.sleep(max(0,self.delay-(time.monotonic()-self.last_request)))
            if self.stop_network:raise RuntimeError("Network halted after error")
            self.last_request=time.monotonic()
        try:
            async with self.session.get(url,allow_redirects=False) as response:
                if 300<=response.status<400:raise ValueError("Redirect refused")
                response.raise_for_status()
                if "text/html" not in response.headers.get("content-type","").lower():
                    raise ValueError("Unexpected content type")
                data=bytearray()
                async for block in response.content.iter_chunked(16384):
                    data.extend(block)
                    if len(data)>LIMIT:raise ValueError("Response exceeds byte limit")
                return bytes(data).decode(response.charset or "utf-8",errors="replace")
        except Exception:
            self.stop_network=True
            raise

    async def crawl_page(self,current_url):
        if self.should_stop or self.stop_network:return
        url=urldefrag(current_url).url
        try:
            if urlsplit(url).netloc.lower()!=self.base_domain:return
            validate_url(url,local=self.local,check_dns=False)
            if self.robots is not None and not self.robots.can_fetch(USER_AGENT,url):return
            key=normalize_url(url)
        except ValueError:return
        if not await self.add_page_visit(key):return
        async with self.semaphore:
            print(f"Crawling {url}")
            html=await self.get_html(url)
        page=extract_page_data(html,url)
        async with self.lock:
            self.page_data[key]=page
        tasks=[]
        for link in page["outgoing_links"]:
            if self.should_stop or self.stop_network:break
            if len(self.all_tasks)>=self.max_pages*4:break
            task=asyncio.create_task(self.crawl_page(link))
            self.all_tasks.add(task); tasks.append(task)
        try:
            if tasks:await asyncio.gather(*tasks)
        except BaseException:
            self.stop_network=True
            for task in tasks:
                if not task.done():task.cancel()
            await asyncio.gather(*tasks,return_exceptions=True)
            raise
        finally:
            self.all_tasks.difference_update(tasks)

    async def crawl(self):
        await self.crawl_page(self.base_url)
        return self.page_data

async def crawl_site_async(base_url,max_concurrency=3,max_pages=12,*,local=False):
    async with AsyncCrawler(base_url,max_concurrency,max_pages,local=local) as crawler:
        return await crawler.crawl()
