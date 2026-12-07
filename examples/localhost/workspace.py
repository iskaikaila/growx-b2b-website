"""Versioned merchant edits, HTML rendering and local reporting."""
import hashlib
import json
import re
from datetime import datetime, timezone
from html import escape, unescape
from html.parser import HTMLParser

from social import PLATFORMS, normalize_links, render_social

CONTENT = {"about": "企业资料", "applications": "应用方案", "knowledge_center": "知识中心", "contact": "通用问答"}
SLOT = re.compile(r"<!--gx:([0-9a-f]{32})-->(.*?)<!--/gx-->", re.S)
TITLE = re.compile(r"<title>.*?</title>", re.I | re.S)
DESCRIPTION = re.compile(r'<meta name="description" content="[^"]*">', re.I)
HEADING = re.compile(r"<h1\b[^>]*>.*?</h1>", re.I | re.S)


def slot_id(product, field):
    return hashlib.sha256(json.dumps([product, field], ensure_ascii=False).encode()).hexdigest()[:32]


def spec_slot(product, field, value):
    return f"<!--gx:{slot_id(product, field)}-->{escape(str(value))}<!--/gx-->"


class Conflict(Exception):
    pass


def clean(value, limit):
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError("输入格式或长度不正确")
    return value.strip()


class HeadInfo(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.title = self.description = self.robots = ""
        self.in_title = False
        self.headings = 0
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta" and a.get("name") in ("description", "robots"):
            setattr(self, a["name"], a.get("content", ""))
        if tag == "h1":
            self.headings += 1
        if tag == "title":
            self.in_title = True

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title += data


class Workspace:
    def __init__(self, store, assets):
        self.store = store
        self.id = store.site_id
        bp = store.blueprint
        self.base_social = normalize_links(bp["company"].get("social_links", {}))
        self.products = {p["product_id"]: p for p in bp["products"]}
        self.routes = {p["page_id"]: p["slug"].rstrip("/") + "/" for p in bp["pages"]}
        self.templates = {page: assets[url].read_text(encoding="utf-8") for page, url in self.routes.items() if url in assets}
        self.by_route = {self.routes[k]: k for k in self.templates}
        self.base_info = {k: HeadInfo(html) for k, html in self.templates.items()}
        self.base_heading = ""
        h = HEADING.search(self.templates.get("home", ""))
        if h:
            self.base_heading = unescape(re.sub("<[^>]+>", "", h[0]))
        with store.connection() as c:
            c.executescript("""
                CREATE TABLE IF NOT EXISTS studio(site TEXT PRIMARY KEY, seq INTEGER, version INTEGER,
                  draft TEXT NOT NULL, live TEXT NOT NULL, label TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS studio_history(site TEXT, version INTEGER, snapshot TEXT, saved TEXT,
                  PRIMARY KEY(site,version));
            """)
            c.execute("INSERT OR IGNORE INTO studio VALUES(?,0,1,'{}','{}',?)",(self.id,bp["company"]["name"]))
            c.execute("INSERT OR IGNORE INTO studio_history VALUES(?,1,'{}',?)",(self.id,self.now()))

    @staticmethod
    def now():
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    def snapshot(self, draft):
        with self.store.connection() as c:
            row = c.execute("SELECT draft,live FROM studio WHERE site=?",(self.id,)).fetchone()
        return json.loads(row["draft" if draft else "live"])

    def render(self, page, data):
        html = SLOT.sub(lambda m: escape(data.get("specs", {}).get(m[1], unescape(m[2]))), self.templates[page])
        if page == "home" and data.get("heading"):
            html = HEADING.sub(lambda _: "<h1>"+escape(data["heading"])+"</h1>", html, count=1)
        if data.get("content", {}).get(page):
            entry = data["content"][page]
            block = '<section style="max-width:78rem;margin:2rem auto;padding:1rem 5%"><h2>'+escape(entry["title"])+'</h2><p style="white-space:pre-line">'+escape(entry["body"])+'</p></section>'
            html = html.replace("</main>", block+"</main>", 1)
        seo = data.get("seo", {}).get(page)
        if seo:
            html = TITLE.sub(lambda _: "<title>"+escape(seo["title"])+"</title>", html, count=1)
            tag = '<meta name="description" content="'+escape(seo["description"])+'">'
            html = DESCRIPTION.sub(lambda _: tag, html, count=1) if DESCRIPTION.search(html) else html.replace("</head>", tag+"</head>", 1)
        return render_social(html, page, data.get("social_links", self.base_social))

    def edit(self, action, data):
        with self.store.connection() as c:
            c.execute("BEGIN IMMEDIATE")
            row = c.execute("SELECT * FROM studio WHERE site=?", (self.id,)).fetchone()
            if data.get("seq") != row["seq"]:
                raise Conflict("页面状态已变化，请重新载入后编辑")
            draft = json.loads(row["draft"])
            if action == "save":
                kind = data.get("kind")
                if kind == "product":
                    pid = clean(data.get("product"),200)
                    product = self.products.get(pid)
                    values = data.get("specs")
                    if not product or not isinstance(values,dict) or not values or not set(values) <= set(product["specs"]):
                        raise ValueError("型号或参数不匹配")
                    for key, value in values.items():
                        value = clean(value,1000)
                        if not value:
                            raise ValueError("请填写参数值及单位")
                        token = slot_id(pid,key)
                        if f"<!--gx:{token}-->" not in self.templates.get("product:"+pid, ""):
                            raise ValueError("当前前台模板尚未关联此参数")
                        overrides = draft.setdefault("specs", {})
                        if value == str(product["specs"][key]):
                            overrides.pop(token, None)
                        else:
                            overrides[token] = value
                        if not overrides:
                            draft.pop("specs", None)
                elif kind == "content":
                    page = clean(data.get("page"),200)
                    title, body = clean(data.get("title"),180), clean(data.get("body"),16000)
                    if page not in CONTENT or bool(title) != bool(body):
                        raise ValueError("请同时填写内容标题和正文")
                    if page == "about" and "social_links" in data:
                        links = normalize_links(data["social_links"])
                        if links != self.base_social:
                            draft["social_links"] = links
                        else:
                            draft.pop("social_links", None)
                    draft.setdefault("content",{})[page] = dict(title=title,body=body) if title else None
                elif kind == "heading":
                    draft["heading"] = clean(data.get("heading"),240)
                elif kind == "seo":
                    page = clean(data.get("page"),220)
                    title, desc = clean(data.get("title"),200), clean(data.get("description"),600)
                    if page not in self.templates or not title or not desc:
                        raise ValueError("页面、标题和描述均为必填")
                    draft.setdefault("seo",{})[page] = dict(title=title,description=desc)
                else:
                    raise ValueError("未知编辑操作")
                c.execute("UPDATE studio SET draft=?,seq=seq+1 WHERE site=?",(json.dumps(draft),self.id))
            elif action in ("publish","restore"):
                snapshot = row["draft"]
                if action == "restore":
                    old = c.execute("SELECT snapshot FROM studio_history WHERE site=? AND version=?",(self.id,int(data.get("version",0)))).fetchone()
                    if not old:
                        raise ValueError("找不到此版本")
                    snapshot = old[0]
                if action == "publish" and snapshot == row["live"]:
                    raise ValueError("当前没有待应用的草稿")
                version = row["version"]+1
                c.execute("INSERT INTO studio_history VALUES(?,?,?,?)",(self.id,version,snapshot,self.now()))
                c.execute("UPDATE studio SET seq=seq+1,version=?,live=?,draft=? WHERE site=?",(version,snapshot,snapshot,self.id))
            elif action == "settings":
                label = clean(data.get("label"),120)
                if not label:
                    raise ValueError("请填写后台站点名称")
                c.execute("UPDATE studio SET label=?,seq=seq+1 WHERE site=?",(label,self.id,))
            else:
                raise ValueError("未知操作")
            return {"seq":row["seq"]+1}

    def view(self, days):
        with self.store.connection() as c:
            c.execute("BEGIN")
            row = c.execute("SELECT * FROM studio WHERE site=?", (self.id,)).fetchone()
            history = [dict(r) for r in c.execute("SELECT version,saved FROM studio_history WHERE site=? ORDER BY version DESC",(self.id,))]
            args = (self.id,f"-{days} days")
            groups = [dict(r) for r in c.execute("""SELECT coalesce(product_id,'') AS product,count(*) AS total,
                sum(status='new') AS unread FROM inquiries WHERE site_id=? AND julianday(created_at)>=julianday('now',?)
                GROUP BY product_id ORDER BY total DESC""",args)]
            visits = [dict(r) for r in c.execute("""SELECT page_id,count(*) AS total FROM events
                WHERE site_id=? AND julianday(occurred_at)>=julianday('now',?) AND event_type='page_view'
                GROUP BY page_id ORDER BY total DESC""",args)]
        draft,live = json.loads(row["draft"]),json.loads(row["live"])
        products = []
        for pid,p in self.products.items():
            specs = {k:draft.get("specs",{}).get(slot_id(pid,k),str(v)) for k,v in p["specs"].items() if v is not None}
            products.append(dict(id=pid,name=p["name"],category=p["category"],specs=specs,path=self.routes.get("product:"+pid),sources=p.get("source_refs",[])))
        pages = []
        for key,base in self.base_info.items():
            meta = live.get("seo",{}).get(key,dict(title=base.title,description=base.description))
            pages.append(dict(id=key,path=self.routes[key],**draft.get("seo",{}).get(key,meta),
                checks=dict(title=bool(meta["title"]),description=bool(meta["description"]),heading=base.headings==1,preview="noindex" in base.robots)))
        return dict(seq=row["seq"],version=row["version"],dirty=draft!=live,label=row["label"],site=self.id,
                    products=products,pages=pages,content=draft.get("content",{}),heading=draft.get("heading") or self.base_heading,
                    social_links=draft.get("social_links", self.base_social),
                    social_platforms={k: v[0] for k, v in PLATFORMS.items()},
                    groups=groups,visits=visits,history=history,days=days)
