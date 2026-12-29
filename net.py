import ipaddress
import posixpath
import socket
import time
from urllib.parse import urlsplit, urljoin, unquote
import requests
import re

USER_AGENT="BootCrawler/1.0 (educational practice; bounded GET)"
LIMIT=2*1024*1024
SCOPE="/practice/ecommerce/"
PRACTICE="learnwebscraping.dev"
TEST_SITE="crawler-test.com"
WIKI=("wikipedia.org","www.wikipedia.org")

def validate_url(url, *, robots=False, local=False, check_dns=True):
    p=urlsplit(url)
    if p.username is not None or p.password is not None or p.query or p.fragment:
        raise ValueError("Credentials, query parameters and fragments are out of scope")
    if local:
        if p.scheme!="http" or p.hostname!="127.0.0.1" or p.port is None:
            raise ValueError("Only private synthetic loopback is allowed")
        return
    if p.scheme!="https" or p.port not in (None,443):
        raise ValueError("HTTPS on the default port is required")
    path=p.path or "/"
    if unquote(path)!=path or any(x in (".","..") for x in path.split("/")) or "//" in path:
        raise ValueError("Non-canonical path refused")
    if p.hostname in WIKI:
        if path!="/":
            raise ValueError("Only Wikipedia root approved")
    elif p.hostname==PRACTICE:
        if not (robots and path=="/robots.txt") and not path.startswith(SCOPE):
            raise ValueError("Outside approved practice prefix")
    elif p.hostname==TEST_SITE:
        pass  # Root and discovered same-origin educational fixture paths.
    else:
        raise ValueError("Host not approved")
    if check_dns:
        ips={ipaddress.ip_address(x[4][0]) for x in socket.getaddrinfo(p.hostname,443,type=socket.SOCK_STREAM)}
        if not ips or not all(ip.is_global for ip in ips):
            raise ValueError("Public DNS resolution required")

class Fetcher:
    def __init__(self,*,local=False,max_requests=12):
        self.local=local; self.max_requests=max_requests; self.requests=0
        self.last=0.0
    def fetch(self,url,*,robots=False):
        for _ in range(2):
            validate_url(url,robots=robots,local=self.local)
            if self.requests>=self.max_requests:
                raise RuntimeError("Request budget exhausted")
            if not self.local:
                time.sleep(max(0,1.0-(time.monotonic()-self.last)))
            self.last=time.monotonic();self.requests+=1
            with requests.Session() as session:
                session.trust_env=False
                with session.get(url,headers={"User-Agent":USER_AGENT,"Accept":"text/plain" if robots else "text/html"},timeout=(5,10),allow_redirects=False,stream=True) as response:
                    if 300 <= response.status_code < 400:
                        target=urljoin(url,response.headers.get("location",""))
                        if urlsplit(url).hostname=="wikipedia.org" and target=="https://www.wikipedia.org/":
                            url=target
                            continue
                        raise ValueError("Redirect out of scope")
                    response.raise_for_status()
                    expected="text/plain" if robots else "text/html"
                    ctype=response.headers.get("content-type","").lower()
                    missing_approved_robots=(robots and response.status_code==200 and
                        url=="https://crawler-test.com/robots.txt" and not ctype)
                    if expected not in ctype and not missing_approved_robots:
                        raise ValueError("Unexpected response content type")
                    buf=bytearray()
                    for chunk in response.iter_content(16384):
                        buf.extend(chunk)
                        if len(buf)>(16384 if robots else LIMIT): raise ValueError("Response exceeds byte limit")
                    if missing_approved_robots:
                        text=bytes(buf).decode("utf-8",errors="strict")
                        if ("\x00" in text or re.search(r"(?is)<!doctype\s+html|<html(?:\s|>)|<head(?:\s|>)|<body(?:\s|>)",text)
                            or not re.search(r"(?im)^\s*user-agent\s*:\s*\S+",text)):
                            raise ValueError("Unrecognized robots plain text")
                        return text
                    return bytes(buf).decode(response.encoding or "utf-8",errors="replace")
        raise ValueError("Too many redirects")

def get_html(url):
    return Fetcher(max_requests=2).fetch(url)
