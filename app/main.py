import os, io, json, datetime
from pathlib import Path
import bcrypt
from fastapi import FastAPI, Request, Depends, Form, HTTPException, UploadFile, File
from fastapi.responses import RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Text
from sqlalchemy.orm import sessionmaker, declarative_base

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
DB_URL = os.getenv("DATABASE_URL", f"sqlite:///{ROOT}/sharma.db")
PRODUCTION = os.getenv("ENVIRONMENT", "").lower() == "production"
if PRODUCTION:
    missing = [key for key in ("SECRET_KEY", "ADMIN_PASSWORD", "EMPLOYEE_PASSWORD")
               if not os.getenv(key)]
    if missing:
        raise RuntimeError(f"Missing required production environment variables: {', '.join(missing)}")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")
EMPLOYEE_PASSWORD = os.getenv("EMPLOYEE_PASSWORD", "staff123")
engine = create_engine(DB_URL, pool_pre_ping=True,
                       connect_args={"check_same_thread": False} if DB_URL.startswith("sqlite") else {})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()
PHONE = os.getenv("BUSINESS_PHONE", "9955744336")
if PHONE == "9508777145":
    PHONE = "9955744336"

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True); username = Column(String(50), unique=True)
    pw = Column(String(100)); role = Column(String(20))
class Setting(Base):
    __tablename__ = "settings"
    key = Column(String(50), primary_key=True); value = Column(String(300))
class Rate(Base):  # EDITABLE BY ADMIN: price per sq ft
    __tablename__ = "rates"
    id = Column(Integer, primary_key=True); product = Column(String(60)); material = Column(String(40)); rate = Column(Float)
class Glass(Base):  # extra price per sq ft for glass type
    __tablename__ = "glass"
    id = Column(Integer, primary_key=True); name = Column(String(60)); extra = Column(Float)
class Project(Base):
    __tablename__ = "projects"
    id = Column(Integer, primary_key=True); title = Column(String(120)); service = Column(String(60))
    description = Column(String(300)); image = Column(String(200)); after = Column(String(200), default="")
class Enquiry(Base):
    __tablename__ = "enquiries"
    id = Column(Integer, primary_key=True); name = Column(String(80)); phone = Column(String(20))
    message = Column(Text); created = Column(DateTime, default=datetime.datetime.now)
class Doc(Base):  # quotation or GST bill
    __tablename__ = "docs"
    id = Column(Integer, primary_key=True); number = Column(String(30), unique=True); doc_type = Column(String(10))
    customer = Column(String(120)); phone = Column(String(20)); address = Column(String(250)); gstin = Column(String(20))
    inter = Column(Integer, default=0); items = Column(Text); subtotal = Column(Float); disc_pct = Column(Float)
    disc_amt = Column(Float); gst_pct = Column(Float); cgst = Column(Float); sgst = Column(Float); igst = Column(Float)
    total = Column(Float); created_by = Column(String(50)); created = Column(DateTime, default=datetime.datetime.now)

DEFAULTS = {"business_name": "Sharma Fabricators", "gst_no": "YOUR-GST-NUMBER",
            "address": "RC89+W49, Jharudih, Baromuri, Dhanbad, Jharkhand 826013",
            "gst_percent": "18", "discount_percent": "0", "hours": "Mon-Sat, 9 AM - 7 PM"}
RATES = [("Window","uPVC",450),("Window","Aluminium",350),("Door","uPVC",520),("Door","Aluminium",400),
         ("Partition","uPVC",400),("Partition","Aluminium",300),("Fixed Panel","uPVC",320),("Fixed Panel","Aluminium",250),
         ("Structural Glazing","Aluminium",650),("ACP Cladding","ACP",220),("Louvers","Aluminium",380),("Glass Work","Glass",280)]
GLASS = [("Clear 5mm",0),("Clear 8mm",60),("Frosted",20),("Tinted / Reflective",40),("Toughened 12mm",120),("No glass",0)]
SERVICES = [
 ("uPVC","Windows, doors, partitions and fixed panels. Weatherproof, sound-reducing and low maintenance."),
 ("Aluminium","Windows, doors and partitions in strong, slim aluminium sections. Sliding and openable designs."),
 ("Structural Glazing & ACP","Shopfront makeovers and cladding with structural glazing and ACP boards."),
 ("Louvers","Fixed and adjustable louvers for ventilation, privacy and a modern facade."),
 ("Glass Work","Toughened, frosted and tinted glass for doors, railings, cabins and shopfronts.")]
SERVICE_IMAGES = {
    "uPVC": "/static/img/UPVC.webp",
    "Aluminium": "/static/img/Aluminium.webp",
    "Structural Glazing & ACP": "/static/img/Structural Glazing & ACP.jpeg",
    "Louvers": "/static/img/Louvers.jpeg",
    "Glass Work": "/static/img/Glass Work 1.webp",
}
PROJECT_IMAGES = {
    "Shopfront Glazing": "/static/img/Shopfront Glazing.jpeg",
    "uPVC Home Windows": "/static/img/uPVC Home Windows.jpeg",
    "Office Aluminium Partition": "/static/img/Office Aluminium Partition.webp",
    "ACP Facade": "/static/img/Structural Glazing & ACP.jpeg",
    "Louver Wall": "/static/img/Louvers.jpeg",
    "Glass Cabin": "/static/img/Glass Work 1.webp",
}
FILTERS = ["uPVC","Aluminium","Structural Glazing","Louvers","Glass Work"]

def hash_pw(p): return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()
def check_pw(p, h): return bcrypt.checkpw(p.encode(), h.encode())

def seed():
    Base.metadata.create_all(engine); db = SessionLocal()
    for k, v in DEFAULTS.items():
        if not db.get(Setting, k): db.add(Setting(key=k, value=v))
    address_setting = db.get(Setting, "address")
    if address_setting and address_setting.value == "Near Teachers Colony, Baramuri, Dhanbad, Jharkhand":
        address_setting.value = DEFAULTS["address"]
    if not db.query(User).count():
        db.add(User(username="admin", pw=hash_pw(ADMIN_PASSWORD), role="admin"))
        db.add(User(username="staff", pw=hash_pw(EMPLOYEE_PASSWORD), role="employee"))
    if not db.query(Rate).count():
        for p, m, r in RATES: db.add(Rate(product=p, material=m, rate=r))
        for n, e in GLASS: db.add(Glass(name=n, extra=e))
    if not db.query(Project).count():
        for t, s in [("Shopfront Glazing","Structural Glazing"),("uPVC Home Windows","uPVC"),
                ("Office Aluminium Partition","Aluminium"),("ACP Facade","Structural Glazing"),
                ("Louver Wall","Louvers"),("Glass Cabin","Glass Work")]:
            img = PROJECT_IMAGES[t]
            db.add(Project(title=t, service=s, description="Sample project - replace from Admin panel.",
                           image=img, after=img))
    for rate in db.query(Rate):
        if rate.product:
            rate.product = rate.product.replace("UPVC", "uPVC")
        if rate.material:
            rate.material = rate.material.replace("UPVC", "uPVC")
    for project in db.query(Project):
        if project.title:
            project.title = project.title.replace("UPVC", "uPVC")
        if project.service:
            project.service = project.service.replace("UPVC", "uPVC")
        if project.description:
            project.description = project.description.replace("UPVC", "uPVC")
        default_image = PROJECT_IMAGES.get(project.title)
        if default_image:
            if project.image == "/static/img/demo.jpg":
                project.image = default_image
            if project.after == "/static/img/demo.jpg":
                project.after = default_image
    for doc in db.query(Doc).filter(Doc.items.like("%UPVC%")):
        doc.items = doc.items.replace("UPVC", "uPVC")
    db.commit(); db.close()

app = FastAPI(title="Sharma Fabricators")
app.add_middleware(SessionMiddleware, secret_key=os.getenv("SECRET_KEY", "dev-secret-change-me"), max_age=60*60*12)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
templates = Jinja2Templates(directory=BASE / "templates")
seed()

def get_db():
    db = SessionLocal()
    try: yield db
    finally: db.close()

def settings(db): return {s.key: s.value for s in db.query(Setting)}
def page(request, name, db, **ctx):
    ctx.update(s=settings(db), phone=PHONE, services=SERVICES, service_images=SERVICE_IMAGES)
    return templates.TemplateResponse(request, name, ctx)
def need_user(request: Request, db=Depends(get_db)):
    u = db.get(User, request.session.get("uid") or 0)
    if not u: raise HTTPException(303, headers={"Location": "/login"})
    return u
def need_admin(u=Depends(need_user)):
    if u.role != "admin": raise HTTPException(403, "Admin only")
    return u
def go(url): return RedirectResponse(url, status_code=303)

# ---------- public ----------
@app.get("/")
def home(request: Request, db=Depends(get_db)):
    return page(request, "index.html", db, projects=db.query(Project).limit(3).all())
@app.get("/services")
def services_page(request: Request, db=Depends(get_db)): return page(request, "services.html", db)
@app.get("/projects")
def projects_page(request: Request, db=Depends(get_db)):
    return page(request, "projects.html", db, projects=db.query(Project).all(), filters=FILTERS)
@app.get("/about")
def about(request: Request, db=Depends(get_db)): return page(request, "about.html", db)
@app.get("/quote")
def quote(request: Request, db=Depends(get_db)):
    return page(request, "quote.html", db, rates=[[r.product, r.material, r.rate] for r in db.query(Rate)],
                glass=[[g.name, g.extra] for g in db.query(Glass)])
@app.get("/contact")
def contact(request: Request, sent: int = 0, msg: str = "", db=Depends(get_db)):
    return page(request, "contact.html", db, sent=sent, msg=msg)
@app.post("/contact")
def contact_post(name: str = Form(...), phone: str = Form(...), message: str = Form(""), db=Depends(get_db)):
    db.add(Enquiry(name=name[:80], phone=phone[:20], message=message[:2000])); db.commit()
    return go("/contact?sent=1")

# ---------- auth ----------
@app.get("/login")
def login_page(request: Request, err: int = 0, db=Depends(get_db)): return page(request, "login.html", db, err=err)
@app.post("/login")
def login(request: Request, username: str = Form(...), password: str = Form(...), db=Depends(get_db)):
    u = db.query(User).filter_by(username=username).first()
    if not u or not check_pw(password, u.pw): return go("/login?err=1")
    request.session["uid"] = u.id; return go("/panel")
@app.get("/logout")
def logout(request: Request): request.session.clear(); return go("/")

# ---------- billing helpers ----------
ONES = "Zero One Two Three Four Five Six Seven Eight Nine Ten Eleven Twelve Thirteen Fourteen Fifteen Sixteen Seventeen Eighteen Nineteen".split()
TENS = "_ _ Twenty Thirty Forty Fifty Sixty Seventy Eighty Ninety".split()
def words(n):
    if n < 20: return ONES[n]
    if n < 100: return TENS[n//10] + (" " + ONES[n%10] if n % 10 else "")
    if n < 1000: return ONES[n//100] + " Hundred" + (" " + words(n%100) if n % 100 else "")
    for d, nm in ((10**7,"Crore"),(10**5,"Lakh"),(1000,"Thousand")):
        if n >= d: return words(n//d) + " " + nm + (" " + words(n%d) if n % d else "")
def rupees_words(x):
    r, p = int(x), round((x - int(x)) * 100)
    return "Rupees " + words(r) + (f" and {words(p)} Paise" if p else "") + " Only"

def price(db, lines):
    out, sub = [], 0.0
    for l in lines:
        r = db.query(Rate).filter_by(product=l["product"], material=l["material"]).first()
        g = db.query(Glass).filter_by(name=l.get("glass", "")).first()
        w, h, q = max(float(l["w"]), 0), max(float(l["h"]), 0), max(int(l["qty"]), 1)
        area = round(w*h*q, 2); rate = (r.rate if r else 0) + (g.extra if g else 0); amt = round(area*rate, 2)
        desc = f'{l["product"]} - {l["material"]}' + (f' ({g.name})' if g and g.name != "No glass" else "")
        out.append(dict(desc=desc, w=w, h=h, qty=q, area=area, rate=rate, amount=amt)); sub += amt
    return out, round(sub, 2)

def next_number(db, t):
    n = db.query(Doc).filter_by(doc_type=t).count() + 1; d = datetime.date.today()
    fy = d.year if d.month >= 4 else d.year - 1
    return f"SFQ/{fy%100}-{fy%100+1}/{n:04d}" if t == "QUOTE" else f"SF/{fy%100}-{fy%100+1}/{n:04d}"

# ---------- panel ----------
@app.get("/panel")
def panel(request: Request, db=Depends(get_db), u=Depends(need_user)):
    q = db.query(Doc).order_by(Doc.id.desc())
    if u.role != "admin": q = q.filter_by(created_by=u.username)
    stats = None
    if u.role == "admin":
        bills = db.query(Doc).filter_by(doc_type="BILL").all(); quotes = db.query(Doc).filter_by(doc_type="QUOTE").count()
        stats = dict(bills=len(bills), quotes=quotes, revenue=sum(b.total for b in bills),
                     gst=sum(b.cgst + b.sgst + b.igst for b in bills), enquiries=db.query(Enquiry).count())
    return page(request, "panel.html", db, user=u, docs=q.limit(100).all(), stats=stats)

@app.get("/panel/new")
def new_doc(request: Request, db=Depends(get_db), u=Depends(need_user)):
    return page(request, "newdoc.html", db, user=u, rates=[[r.product, r.material, r.rate] for r in db.query(Rate)],
                glass=[[g.name, g.extra] for g in db.query(Glass)])

@app.post("/panel/new")
def create_doc(doc_type: str = Form(...), customer: str = Form(...), phone: str = Form(""), address: str = Form(""),
               gstin: str = Form(""), inter: str = Form(""), discount: str = Form(""), lines: str = Form(...),
               db=Depends(get_db), u=Depends(need_user)):
    s = settings(db); items, sub = price(db, json.loads(lines))
    if not items: raise HTTPException(400, "No items")
    dp = float(discount or 0) if u.role == "admin" and discount != "" else float(s["discount_percent"])
    da = round(sub*dp/100, 2); taxable = sub - da; gp = float(s["gst_percent"]); tax = round(taxable*gp/100, 2)
    isinter = 1 if inter else 0
    d = Doc(number=next_number(db, doc_type if doc_type in ("QUOTE","BILL") else "QUOTE"),
            doc_type="BILL" if doc_type == "BILL" else "QUOTE", customer=customer, phone=phone, address=address,
            gstin=gstin, inter=isinter, items=json.dumps(items), subtotal=sub, disc_pct=dp, disc_amt=da, gst_pct=gp,
            cgst=0 if isinter else round(tax/2, 2), sgst=0 if isinter else round(tax/2, 2), igst=tax if isinter else 0,
            total=round(taxable + tax, 2), created_by=u.username)
    db.add(d); db.commit(); return go(f"/panel/doc/{d.id}")

def own_doc(db, u, id):
    d = db.get(Doc, id)
    if not d or (u.role != "admin" and d.created_by != u.username): raise HTTPException(404)
    return d
@app.get("/panel/doc/{id}")
def view_doc(id: int, request: Request, db=Depends(get_db), u=Depends(need_user)):
    d = own_doc(db, u, id)
    return page(request, "doc.html", db, user=u, d=d, items=json.loads(d.items), inwords=rupees_words(d.total))
@app.post("/panel/doc/{id}/delete")
def del_doc(id: int, db=Depends(get_db), u=Depends(need_admin)):
    d = db.get(Doc, id)
    if d: db.delete(d); db.commit()
    return go("/panel")

@app.get("/panel/doc/{id}/pdf")
def pdf(id: int, db=Depends(get_db), u=Depends(need_user)):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer
    d = own_doc(db, u, id); s = settings(db); st = getSampleStyleSheet(); buf = io.BytesIO()
    title = "TAX INVOICE" if d.doc_type == "BILL" else "QUOTATION"
    el = [Paragraph(f"<b>{s['business_name']}</b>", st["Title"]),
          Paragraph(f"{s['address']}<br/>Phone: {PHONE} | GSTIN: {s['gst_no']}", st["Normal"]), Spacer(1, 10),
          Paragraph(f"<b>{title}</b> &nbsp; No: {d.number} &nbsp; Date: {d.created:%d-%m-%Y}", st["Heading3"]),
          Paragraph(f"<b>Bill To:</b> {d.customer}<br/>{d.address}<br/>Phone: {d.phone} {('| GSTIN: ' + d.gstin) if d.gstin else ''}", st["Normal"]),
          Spacer(1, 10)]
    rows = [["#", "Description", "W (ft)", "H (ft)", "Qty", "Area sqft", "Rate", "Amount"]]
    for i, x in enumerate(json.loads(d.items), 1):
        rows.append([i, x["desc"], x["w"], x["h"], x["qty"], x["area"], f'{x["rate"]:.2f}', f'{x["amount"]:.2f}'])
    t = Table(rows, colWidths=[22, 190, 40, 40, 30, 55, 50, 65], repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#0B2545")),("TEXTCOLOR",(0,0),(-1,0),colors.white),
                           ("GRID",(0,0),(-1,-1),.4,colors.grey),("FONTSIZE",(0,0),(-1,-1),8)])); el += [t, Spacer(1, 10)]
    tot = [["Subtotal", f"{d.subtotal:.2f}"], [f"Discount ({d.disc_pct}%)", f"-{d.disc_amt:.2f}"]]
    tot += [["IGST", f"{d.igst:.2f}"]] if d.inter else [[f"CGST ({d.gst_pct/2}%)", f"{d.cgst:.2f}"], [f"SGST ({d.gst_pct/2}%)", f"{d.sgst:.2f}"]]
    tot.append(["TOTAL (Rs.)", f"{d.total:.2f}"])
    tt = Table(tot, colWidths=[120, 80], hAlign="RIGHT"); tt.setStyle(TableStyle([("FONTNAME",(0,-1),(-1,-1),"Helvetica-Bold"),("GRID",(0,0),(-1,-1),.3,colors.grey)]))
    el += [tt, Spacer(1, 8), Paragraph(f"<b>Amount in words:</b> {rupees_words(d.total)}", st["Normal"]), Spacer(1, 20),
           Paragraph("Authorised Signatory" if d.doc_type == "BILL" else "This is an estimate and valid for 15 days.", st["Normal"])]
    SimpleDocTemplate(buf, pagesize=A4).build(el); buf.seek(0)
    return StreamingResponse(buf, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{d.number.replace("/","-")}.pdf"'})

# ---------- admin ----------
@app.get("/panel/admin/{tab}")
def admin(tab: str, request: Request, db=Depends(get_db), u=Depends(need_admin)):
    return page(request, "admin.html", db, user=u, tab=tab, rates=db.query(Rate).all(), glass=db.query(Glass).all(),
                users=db.query(User).all(), projects=db.query(Project).all(), enquiries=db.query(Enquiry).order_by(Enquiry.id.desc()).all(),
                filters=FILTERS)
@app.post("/panel/admin/rates")
async def save_rates(request: Request, db=Depends(get_db), u=Depends(need_admin)):
    f = await request.form()
    for r in db.query(Rate).all():
        if f.get(f"del_{r.id}"): db.delete(r)
        elif f.get(f"rate_{r.id}") not in (None, ""): r.rate = float(f[f"rate_{r.id}"])
    for g in db.query(Glass).all():
        if f.get(f"gdel_{g.id}"): db.delete(g)
        elif f.get(f"glass_{g.id}") not in (None, ""): g.extra = float(f[f"glass_{g.id}"])
    if f.get("new_product") and f.get("new_material"):
        db.add(Rate(product=f["new_product"], material=f["new_material"], rate=float(f.get("new_rate") or 0)))
    if f.get("new_glass"): db.add(Glass(name=f["new_glass"], extra=float(f.get("new_extra") or 0)))
    db.commit(); return go("/panel/admin/rates")
@app.post("/panel/admin/settings")
async def save_settings(request: Request, db=Depends(get_db), u=Depends(need_admin)):
    f = await request.form()
    for k in DEFAULTS:
        if k in f:
            row = db.get(Setting, k); row.value = str(f[k])[:300]
    db.commit(); return go("/panel/admin/settings")
@app.post("/panel/admin/users")
def users(action: str = Form(...), username: str = Form(""), password: str = Form(""), role: str = Form("employee"),
          uid: int = Form(0), db=Depends(get_db), me=Depends(need_admin)):
    if action == "add" and username and len(password) >= 6 and not db.query(User).filter_by(username=username).first():
        db.add(User(username=username, pw=hash_pw(password), role="admin" if role == "admin" else "employee"))
    elif action == "delete" and uid != me.id:
        x = db.get(User, uid)
        if x: db.delete(x)
    db.commit(); return go("/panel/admin/users")
@app.post("/panel/admin/projects")
async def projects_admin(action: str = Form(...), title: str = Form(""), service: str = Form(""), description: str = Form(""),
                         pid: int = Form(0), photo: UploadFile = File(None), db=Depends(get_db), u=Depends(need_admin)):
    if action == "add" and title:
        img = "/static/img/demo.jpg"
        if photo and photo.filename and photo.filename.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
            name = f"{datetime.datetime.now():%Y%m%d%H%M%S}_{Path(photo.filename).name.replace(' ', '_')}"
            (ROOT / "static/uploads" / name).write_bytes(await photo.read()); img = f"/static/uploads/{name}"
        db.add(Project(title=title, service=service, description=description[:300], image=img, after=img))
    elif action == "delete":
        p = db.get(Project, pid)
        if p: db.delete(p)
    db.commit(); return go("/panel/admin/projects")
