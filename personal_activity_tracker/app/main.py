
import os, io, json, gzip, secrets
from datetime import date, datetime, timedelta, timezone
from typing import Optional
from fastapi import FastAPI, Request, Depends, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from .db import init_db, rows, execute
from .security import verify_login, make_session, current_user

app = FastAPI(title="Personal Activity Tracker", docs_url=None, redoc_url=None)

@app.on_event("startup")
def startup():
    init_db()

class LoginInput(BaseModel):
    username: str
    password: str

class ActivityInput(BaseModel):
    activity_date: date
    title: str = Field(min_length=1, max_length=200)
    category: str = "Work"
    priority: str = "Medium"
    status: str = "Planned"
    planned_minutes: int = Field(default=0, ge=0, le=1440)
    actual_minutes: int = Field(default=0, ge=0, le=1440)
    details: str = ""
    next_action: str = ""

class NoteInput(BaseModel):
    note_date: date
    topic: str = Field(min_length=1, max_length=200)
    category: str = "Technical"
    explored: str = ""
    key_learning: str = ""
    next_action: str = ""
    tags: str = ""

def ensure_choice(value, allowed, field):
    if value not in allowed:
        raise HTTPException(422, f"Invalid {field}.")

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "Personal Activity Tracker"}

@app.post("/api/login")
def login(data: LoginInput):
    if not verify_login(data.username, data.password):
        raise HTTPException(401, "Incorrect username or password.")
    response = JSONResponse({"ok": True, "username": data.username})
    response.set_cookie(
        "pat_session", make_session(data.username), httponly=True,
        secure=(os.environ.get("ENVIRONMENT", "production") != "development"), samesite="strict", max_age=60*60*24*14, path="/"
    )
    return response

@app.post("/api/logout")
def logout(user=Depends(current_user)):
    response = JSONResponse({"ok": True})
    response.delete_cookie("pat_session", path="/", secure=(os.environ.get("ENVIRONMENT", "production") != "development"), httponly=True, samesite="strict")
    return response

@app.get("/api/me")
def me(user=Depends(current_user)):
    return {"username": user}

@app.get("/api/activities")
def list_activities(start: Optional[str]=None, end: Optional[str]=None, q: Optional[str]=None, user=Depends(current_user)):
    sql = "SELECT * FROM daily_activities WHERE 1=1"
    args = []
    if start:
        sql += " AND activity_date >= ?"; args.append(start)
    if end:
        sql += " AND activity_date <= ?"; args.append(end)
    if q:
        sql += " AND (title LIKE ? OR details LIKE ? OR category LIKE ?)"
        args.extend([f"%{q}%"]*3)
    sql += " ORDER BY activity_date DESC, id DESC"
    return rows(sql, args)

@app.post("/api/activities")
def create_activity(data: ActivityInput, user=Depends(current_user)):
    ensure_choice(data.priority, ["Low","Medium","High"], "priority")
    ensure_choice(data.status, ["Planned","In Progress","Completed","Blocked"], "status")
    execute("""INSERT INTO daily_activities
    (activity_date,title,category,priority,status,planned_minutes,actual_minutes,details,next_action)
    VALUES (?,?,?,?,?,?,?,?,?)""",
    [data.activity_date.isoformat(),data.title.strip(),data.category,data.priority,data.status,
     data.planned_minutes,data.actual_minutes,data.details,data.next_action])
    return {"ok": True}

@app.put("/api/activities/{item_id}")
def update_activity(item_id: int, data: ActivityInput, user=Depends(current_user)):
    ensure_choice(data.priority, ["Low","Medium","High"], "priority")
    ensure_choice(data.status, ["Planned","In Progress","Completed","Blocked"], "status")
    result = execute("""UPDATE daily_activities SET activity_date=?,title=?,category=?,priority=?,status=?,
    planned_minutes=?,actual_minutes=?,details=?,next_action=?,updated_at=CURRENT_TIMESTAMP WHERE id=?""",
    [data.activity_date.isoformat(),data.title.strip(),data.category,data.priority,data.status,
     data.planned_minutes,data.actual_minutes,data.details,data.next_action,item_id])
    return {"ok": True}

@app.delete("/api/activities/{item_id}")
def delete_activity(item_id: int, user=Depends(current_user)):
    execute("DELETE FROM daily_activities WHERE id=?", [item_id])
    return {"ok": True}

@app.get("/api/notes")
def list_notes(start: Optional[str]=None, end: Optional[str]=None, q: Optional[str]=None, user=Depends(current_user)):
    sql = "SELECT * FROM exploration_notes WHERE 1=1"; args=[]
    if start: sql += " AND note_date >= ?"; args.append(start)
    if end: sql += " AND note_date <= ?"; args.append(end)
    if q:
        sql += " AND (topic LIKE ? OR explored LIKE ? OR key_learning LIKE ? OR tags LIKE ?)"
        args.extend([f"%{q}%"]*4)
    sql += " ORDER BY note_date DESC, id DESC"
    return rows(sql,args)

@app.post("/api/notes")
def create_note(data: NoteInput, user=Depends(current_user)):
    execute("""INSERT INTO exploration_notes
    (note_date,topic,category,explored,key_learning,next_action,tags) VALUES (?,?,?,?,?,?,?)""",
    [data.note_date.isoformat(),data.topic.strip(),data.category,data.explored,data.key_learning,data.next_action,data.tags])
    return {"ok": True}

@app.put("/api/notes/{item_id}")
def update_note(item_id: int, data: NoteInput, user=Depends(current_user)):
    execute("""UPDATE exploration_notes SET note_date=?,topic=?,category=?,explored=?,key_learning=?,
    next_action=?,tags=?,updated_at=CURRENT_TIMESTAMP WHERE id=?""",
    [data.note_date.isoformat(),data.topic.strip(),data.category,data.explored,data.key_learning,data.next_action,data.tags,item_id])
    return {"ok": True}

@app.delete("/api/notes/{item_id}")
def delete_note(item_id: int, user=Depends(current_user)):
    execute("DELETE FROM exploration_notes WHERE id=?", [item_id])
    return {"ok": True}

@app.get("/api/report")
def report(start: Optional[str]=None, end: Optional[str]=None, user=Depends(current_user)):
    today = date.today()
    start = start or (today - timedelta(days=6)).isoformat()
    end = end or today.isoformat()
    activities = rows("SELECT * FROM daily_activities WHERE activity_date BETWEEN ? AND ?", [start,end])
    notes = rows("SELECT * FROM exploration_notes WHERE note_date BETWEEN ? AND ?", [start,end])
    total = len(activities)
    completed = sum(1 for a in activities if a["status"] == "Completed")
    return {
        "start":start,"end":end,"total_activities":total,"completed":completed,
        "in_progress":sum(1 for a in activities if a["status"]=="In Progress"),
        "planned":sum(1 for a in activities if a["status"]=="Planned"),
        "blocked":sum(1 for a in activities if a["status"]=="Blocked"),
        "completion_rate": round((completed/total)*100,1) if total else 0,
        "planned_minutes":sum(a["planned_minutes"] or 0 for a in activities),
        "actual_minutes":sum(a["actual_minutes"] or 0 for a in activities),
        "notes_count":len(notes),"activities":activities,"notes":notes
    }

def all_data():
    return {
        "format":"personal-activity-tracker-backup",
        "version":1,
        "exported_at":datetime.now(timezone.utc).isoformat(),
        "daily_activities":rows("SELECT * FROM daily_activities ORDER BY id"),
        "exploration_notes":rows("SELECT * FROM exploration_notes ORDER BY id")
    }

@app.get("/api/export/json")
def export_json(user=Depends(current_user)):
    payload=json.dumps(all_data(), ensure_ascii=False, indent=2).encode("utf-8")
    return StreamingResponse(io.BytesIO(payload), media_type="application/json",
        headers={"Content-Disposition":'attachment; filename="personal-activity-backup.json"'})

@app.get("/api/export/excel")
def export_excel(user=Depends(current_user)):
    data=all_data()
    wb=Workbook()
    ws=wb.active; ws.title="Daily Activity"
    note_ws=wb.create_sheet("Exploration Notes")
    for sheet, key in [(ws,"daily_activities"),(note_ws,"exploration_notes")]:
        records=data[key]
        headers=list(records[0].keys()) if records else (
            ["id","activity_date","title","category","priority","status","planned_minutes","actual_minutes","details","next_action","created_at","updated_at"]
            if key=="daily_activities" else
            ["id","note_date","topic","category","explored","key_learning","next_action","tags","created_at","updated_at"])
        sheet.append(headers)
        for record in records: sheet.append([record.get(h) for h in headers])
        for cell in sheet[1]:
            cell.font=Font(bold=True,color="FFFFFF")
            cell.fill=PatternFill("solid",fgColor="247A52")
        sheet.freeze_panes="A2"; sheet.auto_filter.ref=sheet.dimensions
        for col in sheet.columns:
            max_len=max(len(str(c.value or "")) for c in col)
            sheet.column_dimensions[get_column_letter(col[0].column)].width=min(max(max_len+2,12),48)
    out=io.BytesIO(); wb.save(out); out.seek(0)
    return StreamingResponse(out, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition":'attachment; filename="personal-activity-tracker.xlsx"'})

@app.get("/api/backup")
def scheduled_backup(request: Request):
    # Vercel Cron sends Authorization: Bearer <CRON_SECRET>.
    cron_secret=os.environ.get("CRON_SECRET","")
    auth=request.headers.get("authorization","")
    if not cron_secret or not secrets.compare_digest(auth, f"Bearer {cron_secret}"):
        raise HTTPException(401,"Unauthorized backup request.")
    required=["R2_ACCOUNT_ID","R2_ACCESS_KEY_ID","R2_SECRET_ACCESS_KEY","R2_BUCKET_NAME"]
    missing=[k for k in required if not os.environ.get(k)]
    if missing:
        raise HTTPException(503,"Automatic backup storage is not configured: "+", ".join(missing))
    import boto3
    payload=json.dumps(all_data(),ensure_ascii=False).encode("utf-8")
    compressed=gzip.compress(payload)
    s3=boto3.client("s3",
        endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
        region_name="auto")
    stamp=datetime.now(timezone.utc).strftime("%Y/%m/%d")
    key=f"personal-activity-tracker/{stamp}/backup-{datetime.now(timezone.utc).strftime('%H%M%S')}.json.gz"
    s3.put_object(Bucket=os.environ["R2_BUCKET_NAME"],Key=key,Body=compressed,
                  ContentType="application/gzip")
    return {"ok":True,"backup_key":key,"bytes":len(compressed)}

app.mount("/", StaticFiles(directory="public", html=True), name="public")
