import sys
import asyncio
from crawl import crawl_site_async
from json_report import write_json_report

async def main(argv=None):
    args=sys.argv if argv is None else argv
    if len(args) not in (2,4):
        print("usage: main.py URL [max_concurrency max_pages]")
        return 1
    try:
        concurrency,pages=(int(args[2]),int(args[3])) if len(args)==4 else (3,12)
        print(f"starting crawl of: {args[1]}")
        data=await crawl_site_async(args[1],concurrency,pages)
    except Exception as exc:
        print(f"crawl error: {exc}");return 1
    print(f"Found {len(data)} pages")
    write_json_report(data)
    print("Wrote report.json")
    return 0 if data else 1

if __name__=="__main__":
    raise SystemExit(asyncio.run(main()))
