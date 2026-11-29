import concurrent.futures, hashlib, json, re, time
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urldefrag
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.robotparser import RobotFileParser
from urllib.error import HTTPError

out = Path(__file__).resolve().parent
site = out / "site"
origin = "https://fractaproject.com/"
agent = "WallScopeArchive/1.0"
def save(name, data):
    (out / name).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

source = (site/"index.html").read_text("utf-8")
for variable, filename in [("gradio_config","interface.json"), ("gradio_api_info","api-description.json")]:
    match = re.search(r"window\." + variable + r"\s*=\s*", source)
    if match:
        save(filename, json.JSONDecoder().raw_decode(source[match.end():])[0])
config = json.loads((out/"interface.json").read_bytes())
robots = RobotFileParser()
robots.parse((site/"robots.txt").read_text().splitlines())
class Redirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, new):
        if urlsplit(new).netloc != "fractaproject.com" or not robots.can_fetch(agent,new):
            raise HTTPError(req.full_url,code,"Redirect outside scope",headers,fp)
        return super().redirect_request(req,fp,code,msg,headers,new)
class Markup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = []
        self.text = []
    def handle_starttag(self,tag,attrs):
        attrs = dict(attrs)
        if tag in ("div","p","br","section","li","h1","h2","h3","tr"):
            self.text.append("\n")
        for key in ("href","src","poster"):
            if tag != "base" and attrs.get(key): self.refs.append(attrs[key])
    def handle_data(self,text):
        self.text.append(text)
def strings(value,key=""):
    if isinstance(value,dict):
        for k,v in value.items(): yield from strings(v,k)
    elif isinstance(value,list):
        for v in value: yield from strings(v,key)
    elif isinstance(value,str): yield key,value

parts = {item["id"]:item for item in config["components"]}
tabs = []
body = ["# FRACTA Assessment","Public interface text in layout order. The interface.json file includes defaults, choices, and visibility settings."]
def render(node,parents=()):
    comp = parts.get(node["id"],{})
    p = comp.get("props",{})
    kind = comp.get("type","")
    if kind == "tabitem":
        parents += (p.get("label") or "(untitled)",)
        title = " / ".join(parents)
        tabs.append(title)
        body.append("## "+title)
    elif kind in ("html","markdown"):
        val = p.get("value")
        if isinstance(val,str) and val.strip():
            if kind=="html":
                parser=Markup()
                parser.feed(val)
                val=re.sub(r"\n\s*\n","\n\n","".join(parser.text)).strip()
            if val: body.append(val)
    else:
        label=p.get("label") or (p.get("value") if kind in ("button","downloadbutton") else None)
        if isinstance(label,str) and label.strip():
            body.append("- "+label+" ("+kind+")"+(" — "+p["info"] if p.get("info") else ""))
    for child in node.get("children",[]): render(child,parents)
render(config["layout"])
(out/"content.md").write_text("\n\n".join(body),encoding="utf-8")
(out/"tabs.txt").write_text("\n".join(tabs)+"\n",encoding="utf-8")

pending=set()
seen=set()
external=set()
manifest=[]
prior_log=out/'manifest.json'
unavailable={r['url']:r for r in json.loads(prior_log.read_bytes()) if r['status']==404} if prior_log.exists() else {}
def add(raw,base=origin):
    raw=raw.strip()
    if not raw or raw.startswith(("#","data:","blob:","javascript:","mailto:")): return
    url=urldefrag(urljoin(base,raw))[0]
    parts=urlsplit(url)
    if parts.scheme not in ("http","https"): return
    if parts.netloc != "fractaproject.com": external.add(url)
    elif url not in seen and robots.can_fetch(agent,url): pending.add(url)
def fetch(url):
    if url in unavailable: return unavailable[url],b''
    try:
        parts=urlsplit(url)
        rel=parts.path.lstrip("/") or "index.html"
        if any(x in (".","..") for x in rel.split("/")): raise ValueError("Unsafe local path")
        dest=site/re.sub(r'[<>:"|?*\\]',"_",rel)
        if parts.query:dest=dest.with_name(dest.name+"__"+hashlib.sha256(parts.query.encode()).hexdigest()[:12])
        if not dest.resolve().is_relative_to(site):raise ValueError("Unsafe local path")
        if dest.is_file(): data=dest.read_bytes()
        else:
            for attempt in range(3):
                try:
                    with build_opener(Redirect()).open(Request(url,headers={"User-Agent":agent}), timeout=35) as response:
                        data=response.read()
                    break
                except HTTPError as err:
                    if err.code not in (429,500,502,503,504) or attempt==2:raise
                    time.sleep(int(err.headers.get("Retry-After") or 3))
                except OSError:
                    if attempt==2:raise
                    time.sleep(2)
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(data)
        return dict(url=url,status=200,path=dest.relative_to(out).as_posix(),bytes=len(data),sha256=hashlib.sha256(data).hexdigest()),data
    except Exception as err:
        return dict(url=url,status=getattr(err,"code",None),error=str(err)),b""
def discover(url,data):
    path=urlsplit(url).path
    if path.endswith(".js"):
        pattern=r'''["']((?:\.\.?/|/assets/|assets/)[a-zA-Z0-9_@./%+-]+\.(?:m?js|css|woff2?|ttf|wasm|svg|png|webp|gif|jpe?g|webm|mp3))["']'''
        pattern = pattern.replace(chr(91)+chr(34)+chr(39)+chr(93), chr(91)+chr(34)+chr(39)+chr(96)+chr(93))
        script=data.decode("utf8","replace")
        for ref in re.findall(r'''new URL\(["'`]([\w./%+-]+)["'`],\s*import\.meta\.url''',script):add(ref,url)
        for ref in re.findall(pattern,script):
            if '/node_modules/' in ref and urljoin(url,ref) not in unavailable:continue
            add(ref,origin if ref.startswith("assets/") else url)
    elif path.endswith(".css"):
        for ref in re.findall(r'''url\(\s*["']?([^)"']+)''',data.decode("utf8","replace")):add(ref,url)
    elif path.endswith("/manifest.json"):
        for k,v in strings(json.loads(data)):
            if k in ("src","start_url"):add(v,url)
parser=Markup()
parser.feed(source)
for ref in parser.refs:add(ref)
for k,v in strings(config):
    if k=="url":add(v)
    if k=="value":
        if "<" in v:
            parser=Markup()
            parser.feed(v)
            for ref in parser.refs:add(ref)
        for ref in re.findall(r'!?\[[^\]\n]*\]\((https?://[^ )]+|/[^ )]+)\)',v):add(ref)
for ref in ["/","/robots.txt","/sitemap.xml","/static/js/iframeResizer.contentWindow.min.js","/favicon.ico","/theme.css"]:add(ref)
while pending:
    batch=sorted(pending)
    pending.clear()
    seen.update(batch)
    print("Fetching",len(batch),"references; total seen",len(seen),flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        for rec,data in pool.map(fetch,batch):
            manifest.append(rec)
            if data: discover(rec["url"],data)
    save("manifest.json",sorted(manifest,key=lambda r:r["url"]))
(out/"external-links.txt").write_text("\n".join(sorted(external))+"\n",encoding="utf-8")

