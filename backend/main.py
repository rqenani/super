
import os, io, csv
from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Request, Header
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from pydantic import BaseModel
from sqlmodel import SQLModel, Field, Session, create_engine, select
from passlib.hash import bcrypt
import jwt
from openpyxl import load_workbook

APP_NAME = "Pa Merak"
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./pa_merak.db")
JWT_SECRET = os.getenv("JWT_SECRET", "change-me-please")
JWT_ALG = "HS256"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {})

class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    password_hash: str

class Article(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    title: str
    summary: Optional[str] = ""
    content: str
    category: str = "General"
    image_url: Optional[str] = ""
    status: str = "draft"
    pinned: bool = False
    tags: Optional[str] = ""
    created_at: datetime = Field(default_factory=datetime.utcnow)

class Contact(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    email: str
    message: str
    created_at: datetime = Field(default_factory=datetime.utcnow)

class AdBanner(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    position: str
    image_url: str
    target_url: str
    active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)

class Category(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(unique=True)

class LoginBody(BaseModel):
    username: str
    password: str

class ArticleIn(BaseModel):
    title: str
    summary: Optional[str] = ""
    content: str
    category: str = "General"
    image_url: Optional[str] = ""
    status: str = "draft"
    pinned: bool = False
    tags: Optional[str] = ""

class ArticleOut(ArticleIn):
    id: int
    created_at: datetime

class BulkAction(BaseModel):
    ids: List[int]
    action: str

class ContactIn(BaseModel):
    name: str
    email: str
    message: str

class AdIn(BaseModel):
    position: str
    image_url: str
    target_url: str
    active: bool = True

class CategoryIn(BaseModel):
    name: str

app = FastAPI(title=f"{APP_NAME} API", version="1.0.3")

app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)

BASE_DIR = os.path.dirname(__file__)
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))

def create_db_and_seed():
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        admin = s.exec(select(User).where(User.username == "rubin")).first()
        if not admin:
            s.add(User(username="rubin", password_hash=bcrypt.hash(os.getenv("ADMIN_PASSWORD","rubin123"))))
        for c in ["New","Teknologji","Shqipëri","Botë","Lifestyle","Opinion"]:
            if not s.exec(select(Category).where(Category.name==c)).first():
                s.add(Category(name=c))
        s.commit()
create_db_and_seed()

def make_token(username: str) -> str:
    payload = {"sub": username, "exp": datetime.utcnow() + timedelta(hours=10)}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)

def get_user_from_token(token: str) -> User:
    try:
        username = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG]).get("sub")
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid token")
    with Session(engine) as s:
        u = s.exec(select(User).where(User.username==username)).first()
        if not u: raise HTTPException(status_code=401, detail="User not found")
        return u

def require_auth(token: Optional[str]): 
    if not token: raise HTTPException(status_code=401, detail="Missing token")
    return get_user_from_token(token)

@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request, "app_name": APP_NAME})

@app.get("/admin", response_class=HTMLResponse)
def admin_page(request: Request):
    return templates.TemplateResponse("admin.html", {"request": request, "app_name": APP_NAME})

@app.get("/article/{article_id}", response_class=HTMLResponse)
def article_page(article_id: int, request: Request):
    with Session(engine) as s:
        art = s.get(Article, article_id)
        if not art or art.status != "published":
            raise HTTPException(status_code=404, detail="Article not found")
        return templates.TemplateResponse("article.html", {"request": request, "article": art, "app_name": APP_NAME})

@app.get("/api/health")
def health(): return {"status":"ok","app":APP_NAME}

@app.post("/api/auth/login")
def login(body: LoginBody):
    with Session(engine) as s:
        u = s.exec(select(User).where(User.username==body.username)).first()
        if not u or not bcrypt.verify(body.password, u.password_hash):
            raise HTTPException(status_code=401, detail="Invalid credentials")
        return {"access_token": make_token(u.username)}

@app.get("/api/categories", response_model=List[CategoryIn])
def list_categories():
    with Session(engine) as s:
        return [{"name": c.name} for c in s.exec(select(Category)).all()]

@app.post("/api/categories")
def add_category(cat: CategoryIn, token: Optional[str] = Header(None)):
    require_auth(token)
    with Session(engine) as s:
        if s.exec(select(Category).where(Category.name==cat.name)).first():
            raise HTTPException(status_code=400, detail="Category exists")
        s.add(Category(name=cat.name)); s.commit(); return {"ok":True}

@app.get("/api/articles", response_model=List[ArticleOut])
def list_articles(status: Optional[str] = None, category: Optional[str] = None, q: Optional[str] = None, limit: int = 50):
    with Session(engine) as s:
        st = select(Article).order_by(Article.created_at.desc())
        if status: st = st.where(Article.status==status)
        if category: st = st.where(Article.category==category)
        if q:
            like = f"%{q}%"
            st = st.where((Article.title.ilike(like)) | (Article.content.ilike(like)) | (Article.summary.ilike(like)))
        return s.exec(st.limit(limit)).all()

@app.post("/api/articles")
def create_article(a: ArticleIn, token: Optional[str] = Header(None)):
    require_auth(token)
    with Session(engine) as s:
        art = Article(**a.dict()); s.add(art); s.commit(); s.refresh(art); return art

@app.get("/api/articles/{article_id}", response_model=ArticleOut)
def get_article(article_id: int):
    with Session(engine) as s:
        art = s.get(Article, article_id); 
        if not art: raise HTTPException(status_code=404, detail="Not found")
        return art

@app.patch("/api/articles/{article_id}")
def update_article(article_id: int, a: ArticleIn, token: Optional[str] = Header(None)):
    require_auth(token)
    with Session(engine) as s:
        art = s.get(Article, article_id)
        if not art: raise HTTPException(status_code=404, detail="Not found")
        for k,v in a.dict().items(): setattr(art,k,v)
        s.add(art); s.commit(); s.refresh(art); return art

@app.delete("/api/articles/{article_id}")
def delete_article(article_id: int, token: Optional[str] = Header(None)):
    require_auth(token)
    with Session(engine) as s:
        art = s.get(Article, article_id)
        if not art: raise HTTPException(status_code=404, detail="Not found")
        s.delete(art); s.commit(); return {"ok":True}

@app.post("/api/articles/bulk_action")
def bulk_action(body: BulkAction, token: Optional[str] = Header(None)):
    require_auth(token)
    with Session(engine) as s:
        arts = s.exec(select(Article).where(Article.id.in_(body.ids))).all()
        if body.action=="delete":
            for a in arts: s.delete(a)
        elif body.action in ("publish","draft"):
            for a in arts: a.status = "published" if body.action=="publish" else "draft"; s.add(a)
        else:
            raise HTTPException(status_code=400, detail="Unknown action")
        s.commit(); return {"ok":True,"count":len(arts)}

def _first(row, keys, default=""):
    for k in keys:
        if k in row and row[k] is not None and str(row[k]).strip():
            return str(row[k]).strip()
    return default

def _row_to_article(row):
    return Article(
        title=_first(row,["Title","title"]),
        summary=_first(row,["Summary","summary"],""),
        content=_first(row,["Content","content"]),
        category=_first(row,["Category","category"],"General"),
        image_url=_first(row,["Image","Image URL","image_url"],""),
        status=_first(row,["Status","status"],"draft").lower(),
        pinned=str(_first(row,["Pinned","pinned"],"0")).lower() in ("1","true","po","yes"),
        tags=_first(row,["Tags","tags"],""),
    )

def parse_text_block(text: str):
    items=[]; blocks=[b.strip() for b in text.split("\n---") if b.strip()]
    for b in blocks:
        data={"Title":"", "Summary":"", "Content":"", "Category":"General", "Image":"","Status":"draft","Pinned":"0","Tags":""}
        for line in b.splitlines():
            if ":" in line:
                k,v=line.split(":",1); k=k.strip().capitalize(); v=v.strip()
                if k in data: data[k]=v
                else: data["Content"]+=("\n"+line)
            else: data["Content"]+=("\n"+line)
        items.append(_row_to_article(data))
    return items

def _read_csv_bytes(content: bytes):
    text = content.decode("utf-8", errors="ignore")
    rdr = csv.DictReader(io.StringIO(text))
    return [{k:(v if v is not None else "") for k,v in row.items()} for row in rdr]

def _read_xlsx_bytes(content: bytes):
    from openpyxl import load_workbook
    wb=load_workbook(filename=io.BytesIO(content), read_only=True, data_only=True); ws=wb.active
    rows=list(ws.iter_rows(values_only=True))
    if not rows: return []
    header=[("" if h is None else str(h).strip()) for h in rows[0]]
    out=[]
    for r in rows[1:]:
        d={}
        for i,val in enumerate(r):
            key = header[i] if i < len(header) else f"col{i+1}"
            d[key] = "" if val is None else val
        out.append(d)
    return out

@app.post("/api/articles/bulk_upload")
async def bulk_upload(mode: str = Form(...), file: Optional[UploadFile] = File(None), text: Optional[str] = Form(None), token: Optional[str] = Header(None)):
    require_auth(token)
    rows=[]
    if mode in ("csv","excel"):
        if not file: raise HTTPException(status_code=400, detail="File is required")
        content = await file.read()
        try:
            dict_rows = _read_csv_bytes(content) if mode=="csv" else _read_xlsx_bytes(content)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Failed to parse file: {e}")
        for r in dict_rows:
            art=_row_to_article(r)
            if art.title and art.content: rows.append(art)
    elif mode=="text":
        if not text: raise HTTPException(status_code=400, detail="Text is required")
        rows = parse_text_block(text)
    else:
        raise HTTPException(status_code=400, detail="Unknown mode")
    with Session(engine) as s:
        for art in rows: s.add(art)
        s.commit()
    return {"ok":True, "imported": len(rows)}

@app.post("/api/contacts")
def create_contact(c: ContactIn):
    with Session(engine) as s: s.add(Contact(**c.dict())); s.commit(); return {"ok":True}

@app.get("/api/contacts")
def list_contacts(token: Optional[str] = Header(None)):
    require_auth(token)
    with Session(engine) as s: return s.exec(select(Contact).order_by(Contact.created_at.desc())).all()

@app.get("/api/ads")
def public_ads(position: Optional[str] = None):
    with Session(engine) as s:
        st=select(AdBanner).where(AdBanner.active==True)
        if position: st=st.where(AdBanner.position==position)
        return s.exec(st).all()

@app.post("/api/ads")
def create_ad(a: AdIn, token: Optional[str] = Header(None)):
    require_auth(token)
    with Session(engine) as s: ad=AdBanner(**a.dict()); s.add(ad); s.commit(); s.refresh(ad); return ad

if __name__=="__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT","8080")), reload=True)
