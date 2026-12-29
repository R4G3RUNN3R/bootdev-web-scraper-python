import json
import os
import tempfile
from pathlib import Path

def write_json_report(page_data,filename="report.json"):
    destination=Path(filename)
    pages=sorted(page_data.values(),key=lambda p:p["url"])
    fd,temp=tempfile.mkstemp(prefix=".report-",dir=destination.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(pages,f,indent=2,ensure_ascii=False)
            f.write("\n")
        os.replace(temp,destination)
    finally:
        if os.path.exists(temp):os.unlink(temp)
