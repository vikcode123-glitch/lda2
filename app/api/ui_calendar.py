"""Calendar series and exceptions layered over the existing events/history tables."""
import calendar
import json
import re
from datetime import date, datetime, time, timedelta, timezone
from typing import Literal
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.api.ui_records import database, now

router = APIRouter(prefix="/api/ui/calendar", tags=["UI calendar"])
UTC = timezone.utc


def zone(name):
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        raise HTTPException(422, "Unknown IANA time zone")


def wall(value, tz):
    """Earlier fold; nonexistent local clock time advances by the DST gap."""
    d = datetime.fromisoformat(value) if isinstance(value, str) else value
    if d.tzinfo is not None:
        raise HTTPException(422, "Use local wall time without an offset")
    instant = d.replace(tzinfo=zone(tz), fold=0).astimezone(UTC)
    shifted = instant.astimezone(zone(tz)).replace(tzinfo=None) != d
    return instant, shifted


def utc(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)


class EventData(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    start_local: datetime
    end_local: datetime
    timezone: str = "Asia/Kolkata"
    all_day: bool = False
    repeat: Literal["once", "daily", "weekly", "monthly"] = "once"
    until: date | None = None

    @field_validator("start_local", "end_local")
    @classmethod
    def local_only(cls, v):
        if v.tzinfo is not None:
            raise ValueError("Expected local date/time")
        return v.replace(microsecond=0)


class CalendarCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    action: Literal["create", "edit", "skip", "undo"]
    event_id: str | None = None
    version: int | None = Field(None, ge=1)
    occurrence: int = Field(0, ge=0, le=1000000)
    scope: Literal["one", "following", "all"] = "all"
    data: EventData | None = None
    undo_id: str | None = None


def schema(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS ui_event_series(event_id TEXT PRIMARY KEY, spec TEXT NOT NULL, exceptions TEXT NOT NULL DEFAULT '{}')")
    conn.execute("CREATE TABLE IF NOT EXISTS ui_calendar_undo(id TEXT PRIMARY KEY, before_json TEXT NOT NULL, after_json TEXT NOT NULL, undone INTEGER NOT NULL DEFAULT 0)")
    conn.execute("CREATE TABLE IF NOT EXISTS ui_calendar_requests(id TEXT PRIMARY KEY, payload TEXT NOT NULL, result TEXT NOT NULL)")


def spec_dict(data):
    s = data.model_dump(mode="json")
    if data.end_local <= data.start_local:
        raise HTTPException(422, "End must be after start (use the next date for overnight events)")
    if data.end_local-data.start_local > timedelta(days=366):
        raise HTTPException(422, "Event duration must be at most 366 days")
    if data.until and data.until < data.start_local.date():
        raise HTTPException(422, "Repeat end date cannot precede the start date")
    if data.all_day and (data.start_local.time()!=time.min or data.end_local.time()!=time.min):
        raise HTTPException(422, "All-day events must start and end at midnight; end date is exclusive")
    start,_=wall(data.start_local,data.timezone);end,_=wall(data.end_local,data.timezone)
    if end<=start:
        raise HTTPException(422,"Time-zone conversion gives an invalid end; choose a later end time")
    return s


def load(conn, rid):
    row=conn.execute("SELECT * FROM events WHERE id=?",(rid,)).fetchone()
    if not row:
        raise HTTPException(404,"Event not found")
    record=dict(row)
    meta=conn.execute("SELECT spec,exceptions FROM ui_event_series WHERE event_id=?",(rid,)).fetchone()
    if meta:
        s=json.loads(meta["spec"]);ex=json.loads(meta["exceptions"])
        # A legacy event update (agent or generic REST) takes precedence for the anchor.
        first=occurrence(s,0)
        if first and (utc(record["start_time"])!=utc(first["start_time"]) or utc(record["end_time"])!=utc(first["end_time"])):
            s["start_local"]=utc(record["start_time"]).astimezone(zone(s["timezone"])).replace(tzinfo=None).isoformat()
            s["end_local"]=utc(record["end_time"]).astimezone(zone(s["timezone"])).replace(tzinfo=None).isoformat()
        s["title"]=record["title"];s["description"]=record["description"]
    else:
        tz="UTC"  # old records have no original IANA zone
        s={"title":record["title"],"description":record["description"],"start_local":utc(record["start_time"]).replace(tzinfo=None).isoformat(),"end_local":utc(record["end_time"]).replace(tzinfo=None).isoformat(),"timezone":tz,"all_day":False,"repeat":"once","until":None}
        ex={}
    return {"record":record,"spec":s,"exceptions":ex}


def shift(d, rule, n):
    if rule=="daily": return d+timedelta(days=n)
    if rule=="weekly": return d+timedelta(weeks=n)
    if rule=="monthly":
        y,m=divmod(d.year*12+d.month-1+n,12)
        return d.replace(year=y,month=m+1,day=min(d.day,calendar.monthrange(y,m+1)[1]))
    return d


def occurrence(spec,n):
    rule=spec["repeat"]
    if rule=="once" and n: return None
    a=datetime.fromisoformat(spec["start_local"]);b=datetime.fromisoformat(spec["end_local"])
    start=shift(a,rule,n)
    if spec.get("until") and start.date()>date.fromisoformat(spec["until"]):return None
    end=start+(b-a)
    si,changed=wall(start,spec["timezone"]);ei,changed2=wall(end,spec["timezone"])
    if ei<=si:
        ei=si+(b-a);changed2=True
    return {**spec,"start_local":start.isoformat(),"end_local":end.isoformat(),"start_time":si.isoformat(),"end_time":ei.isoformat(),"dst_shifted":changed or changed2}


def expand(series, begin, end):
    spec=series["spec"];r=series["record"];exceptions=series["exceptions"]
    a=datetime.fromisoformat(spec["start_local"]);b=datetime.fromisoformat(spec["end_local"])
    local=(begin-timedelta(days=min(367,(b-a).days+2))).astimezone(zone(spec["timezone"])).replace(tzinfo=None)
    diff=(local-a).days
    rule=spec["repeat"]
    guess={"once":0,"daily":max(0,diff),"weekly":max(0,diff//7),"monthly":max(0,(local.year-a.year)*12+local.month-a.month-1)}[rule]
    out=[];seen=set()
    def add(n,o,exception=False):
        if not o:return
        if utc(o["start_time"])<end and utc(o["end_time"])>begin:
            out.append({**o,"id":r["id"],"version":r["version"],"occurrence":n,"series_repeat":spec["repeat"],"exception":exception,"series_timezone":spec["timezone"]})
    for i in range(guess,guess+500):
        o=occurrence(spec,i)
        if not o:break
        if utc(o["start_time"])>=end:break
        seen.add(str(i))
        if str(i) in exceptions:
            e=exceptions[str(i)]
            if e is not None:add(i,occurrence(e,0),True)
        else:add(i,o)
    # Moved exceptions can fall inside the range while their original date does not.
    for k,e in exceptions.items():
        if k not in seen and e is not None and occurrence(spec,int(k)) is not None:
            add(int(k),occurrence(e,0),True)
    return out


@router.get("/events")
def list_events(start: datetime,end: datetime):
    if start.tzinfo is None or end.tzinfo is None or not timedelta(0)<end-start<=timedelta(days=62):
        raise HTTPException(422,"Use an aware date range of at most 62 days")
    result=[];exception_summary=[]
    with database() as conn:
        schema(conn)
        for row in conn.execute("SELECT id FROM events WHERE deleted_at IS NULL"):
            s=load(conn,row["id"])
            result.extend(expand(s,start,end))
            for n,e in s["exceptions"].items():
                original=occurrence(s["spec"],int(n))
                if original and utc(original["start_time"])<end and utc(original["end_time"])>start:
                    exception_summary.append({"id":row["id"],"title":s["spec"]["title"],"occurrence":int(n),"original_start":original["start_time"],"kind":"skipped" if e is None else "edited"})
    result.sort(key=lambda x:x["start_time"])
    active=[]
    for o in result:
        active=[p for p in active if p["end_time"]>o["start_time"]]
        o["clash"]=bool(active)
        for p in active:p["clash"]=True
        active.append(o)
    return {"items":result,"exceptions":exception_summary}


@router.get("/series/{event_id}")
def get_series(event_id:str):
    with database() as conn:
        schema(conn)
        return load(conn,event_id)


def write(conn,rid,s,ex,record=None,deleted=None,action="update"):
    first=occurrence(s,0)
    if not first:raise HTTPException(422,"Series must contain its first event")
    stamp=now()
    if record is None:
        conn.execute("INSERT INTO events(id,title,start_time,end_time,description,created_at,updated_at,version,deleted_at) VALUES(?,?,?,?,?,?,?,?,?)",
                     (rid,s["title"],first["start_time"],first["end_time"],s["description"],stamp,stamp,1,deleted))
    else:
        conn.execute("UPDATE events SET title=?,start_time=?,end_time=?,description=?,updated_at=?,version=?,deleted_at=? WHERE id=?",
                     (s["title"],first["start_time"],first["end_time"],s["description"],stamp,record["version"]+1,deleted,rid))
    conn.execute("INSERT INTO ui_event_series VALUES(?,?,?) ON CONFLICT(event_id) DO UPDATE SET spec=excluded.spec,exceptions=excluded.exceptions",(rid,json.dumps(s),json.dumps(ex)))
    updated=dict(conn.execute("SELECT * FROM events WHERE id=?",(rid,)).fetchone())
    conn.execute("INSERT INTO change_history(id,entity_type,entity_id,version,action,snapshot,source,created_at) VALUES(?,?,?,?,?,?,?,?)",
                 (str(uuid4()),"events",rid,updated["version"],action,json.dumps(updated),"user",stamp))
    return updated


@router.post("/commands")
def command(c:CalendarCommand):
    payload=json.dumps(c.model_dump(mode="json"),sort_keys=True);key=str(c.request_id)
    with database(write=True) as conn:
        schema(conn)
        prev=conn.execute("SELECT payload,result FROM ui_calendar_requests WHERE id=?",(key,)).fetchone()
        if prev:
            if prev["payload"]!=payload:raise HTTPException(409,"Request ID already used")
            return json.loads(prev["result"])
        before={};after={}
        if c.action=="undo":
            row=conn.execute("SELECT * FROM ui_calendar_undo WHERE id=? AND undone=0",(c.undo_id,)).fetchone()
            if not row:raise HTTPException(404,"Undo unavailable")
            old=json.loads(row["before_json"]);expected=json.loads(row["after_json"])
            for rid,v in expected.items():
                current=load(conn,rid)
                if current["record"]["version"]!=v:raise HTTPException(409,"Event changed; cannot undo safely")
            for rid,v in expected.items():
                current=load(conn,rid)
                snapshot=old.get(rid)
                if snapshot:
                    write(conn,rid,snapshot["spec"],snapshot["exceptions"],current["record"],snapshot["record"]["deleted_at"],"restore")
                else:write(conn,rid,current["spec"],current["exceptions"],current["record"],now(),"delete")
            conn.execute("UPDATE ui_calendar_undo SET undone=1 WHERE id=?",(c.undo_id,))
            result={"status":"undone","undo_id":None}
        elif c.action=="create":
            if c.data is None:raise HTTPException(422,"Event fields required")
            s=spec_dict(c.data);rid=str(uuid4());r=write(conn,rid,s,{},action="create")
            after[rid]=r["version"];result={"status":"saved","event_id":rid,"undo_id":key}
        else:
            s0=load(conn,c.event_id)
            r=s0["record"]
            if r["deleted_at"] or c.version!=r["version"]:raise HTTPException(409,"Event changed; refresh calendar")
            current=s0["spec"];ex=dict(s0["exceptions"]);before[r["id"]]=s0
            old_occ=occurrence(current,c.occurrence)
            if old_occ is None:raise HTTPException(422,"Occurrence does not exist")
            if c.action=="skip":
                if current["repeat"]=="once":
                    updated=write(conn,r["id"],current,ex,r,now(),"delete")
                else:
                    ex[str(c.occurrence)]=None;updated=write(conn,r["id"],current,ex,r)
            else:
                if c.data is None:raise HTTPException(422,"Event fields required")
                new=spec_dict(c.data)
                if c.scope=="one" and current["repeat"]!="once":
                    new["repeat"]="once";new["until"]=None;ex[str(c.occurrence)]=new
                    updated=write(conn,r["id"],current,ex,r)
                elif c.scope=="following" and c.occurrence>0 and current["repeat"]!="once":
                    old={**current,"until":(datetime.fromisoformat(old_occ["start_local"]).date()-timedelta(days=1)).isoformat()}
                    past={k:v for k,v in ex.items() if int(k)<c.occurrence}
                    future={str(int(k)-c.occurrence):v for k,v in ex.items() if int(k)>=c.occurrence}
                    updated=write(conn,r["id"],old,past,r)
                    rid=str(uuid4());new_r=write(conn,rid,new,future,action="create");after[rid]=new_r["version"]
                else:
                    # Editor shows the selected occurrence. Shift the original anchor by the same wall-time delta.
                    if current["repeat"]!="once" and c.occurrence:
                        delta=datetime.fromisoformat(new["start_local"])-datetime.fromisoformat(old_occ["start_local"])
                        duration=datetime.fromisoformat(new["end_local"])-datetime.fromisoformat(new["start_local"])
                        a=datetime.fromisoformat(current["start_local"])+delta
                        new["start_local"]=a.isoformat();new["end_local"]=(a+duration).isoformat()
                    updated=write(conn,r["id"],new,ex,r)
            after[r["id"]]=updated["version"];result={"status":"saved","event_id":r["id"],"undo_id":key}
        if c.action!="undo":
            conn.execute("INSERT INTO ui_calendar_undo VALUES(?,?,?,0)",(key,json.dumps(before),json.dumps(after)))
        conn.execute("INSERT INTO ui_calendar_requests VALUES(?,?,?)",(key,payload,json.dumps(result)))
    return result


class Phrase(BaseModel):
    phrase: str=Field(min_length=1,max_length=120)
    timezone: str="Asia/Kolkata"


@router.post("/interpret")
def interpret(body:Phrase):
    tz=zone(body.timezone);today=datetime.now(tz).date()
    value=body.phrase.strip().lower()
    try:
        target=datetime.fromisoformat(value)
        if target.tzinfo:target=target.astimezone(tz).replace(tzinfo=None)
    except ValueError:
        m=re.fullmatch(r"(today|tomorrow|next (?:monday|tuesday|wednesday|thursday|friday|saturday|sunday))\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?",value)
        if not m:raise HTTPException(422,"Try tomorrow 9am, next Friday 5pm, or YYYY-MM-DDTHH:MM")
        day,h,minute,meridiem=m.groups();h=int(h);minute=int(minute or 0)
        if meridiem:
            if not 1<=h<=12:raise HTTPException(422,"Invalid hour")
            h=h%12+(12 if meridiem=="pm" else 0)
        if not 0<=h<=23 or not 0<=minute<=59:raise HTTPException(422,"Invalid time")
        if day=="tomorrow":d=today+timedelta(days=1)
        elif day=="today":d=today
        else:
            weekday=["monday","tuesday","wednesday","thursday","friday","saturday","sunday"].index(day[5:])
            d=today+timedelta(days=(weekday-today.weekday())%7 or 7)
        target=datetime.combine(d,time(h,minute))
    instant,shifted=wall(target,body.timezone)
    return {"local":instant.astimezone(tz).replace(tzinfo=None).isoformat(timespec="minutes"),"utc":instant.isoformat(),"timezone":body.timezone,"dst_shifted":shifted}
