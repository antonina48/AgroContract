"""Фикстуры тестов. Все утверждения о полисе и ущербе синтетические."""
from copy import deepcopy
from pathlib import Path
import json
BASE = Path(__file__).resolve().parent
ACT_URL = "https://publication.pravo.gov.ru/document/5500202608040002"
MCHS_URL = "https://55.mchs.gov.ru/deyatelnost/press-centr/operativnaya-informaciya/5805841"
LAND = "земли сельскохозяйственного назначения"
REGION = "Омская область"
DISTRICT = "Шербакульский"
EVENT = "DROUGHT-OMSK-2026"
ACT = "ACT-108R-2026"

def territory(districts=None, region=REGION):
    return {"region":region,"districts":districts if districts is not None else [DISTRICT],"land_categories":[LAND]}

def base_policy(pid="AG-2026-001"):
    return {"policy_id":pid,"region":REGION,"district":DISTRICT,"crop":"Яровая пшеница","area_ha":100,
            "land_category":LAND,"program":"Страхование на случай ЧС","covered_chs":True,"start_date":"2026-05-01","end_date":"2026-09-30",
            "insured_sum":1000000,"advance_rate":"0.30","is_synthetic":True}

def base_event():
    return {"event_id":EVENT,"act_id":ACT,"event_date":"2026-07-10","act_date":"2026-08-04","is_synthetic":True,"description":"Засуха; 10.07 — модельное допущение, не установленная дата гибели урожая"}

def evidence(eid,u,issuer,stype,method,primary,dt,scope,**kw):
    row = {"evidence_id":eid,"condition":u,"issuer":issuer,"source_type":stype,"method":method,"primary_source_id":primary,
           "date":dt,"territory":scope,"event_id":EVENT,"status":"verified","conclusion":"supports","is_synthetic":True,"url":"local:test-fixture","description":"СИНТЕТИЧЕСКОЕ тестовое подтверждение"}
    row.update(kw)
    return row

def base_case(pid="AG-2026-001"):
    return {"policy":base_policy(pid),"event":base_event(),"evidence":[
        evidence("E-001","U1","Губернатор Омской области","legal_act","правовой акт",ACT,"2026-08-04",territory(["*"]),act_id=ACT,url=ACT_URL,description="Реальная ссылка по материалам команды; территория и verified — допущения теста до проверки оригинала"),
        evidence("E-002","U1","ГУ МЧС по Омской области","official_notice","публикация акта",ACT,"2026-08-05",territory(["*"]),act_id=ACT,url=MCHS_URL,description="Тестовое подтверждение по ссылке команды; общий первоисточник с актом"),
        evidence("E-004","U2","Учебный страховщик","policy_record","реестр полисов","TEST-POLICY-"+pid,"2026-05-01",territory(),policy_id=pid),
        evidence("E-005","U3","Учебная комиссия","damage_report","обследование полей","TEST-DAMAGE-"+pid,"2026-08-10",territory(),policy_id=pid,observed_on="2026-08-09"),
        evidence("E-003","U3","Copernicus","satellite","дистанционное зондирование","SENTINEL2-STUDY-AREA","2026-08-09",territory(),policy_id=pid,status="unverified",conclusion="context",is_synthetic=False,url="https://browser.dataspace.copernicus.eu/",description="Реальные снимки территории, не доказана связь с конкретным полисом")
    ]}

EXPECTED = {"1":"PAY_ADVANCE","2":"NO_PAY","3":"NO_PAY","4":"NOT_ENOUGH_DATA","5":"MANUAL_REVIEW"}
LABELS = {"1":"Все условия выполнены", "2":"Полис закончился 30.06.2026", "3":"Район вне зоны ЧС (тестовый акт)","4":"Ущерб unverified", "5":"Противоречивые сведения об ущербе"}

def scenario(n):
    n=str(n)
    c=base_case("AG-2026-00"+n)
    if n=="2": c["policy"]["end_date"]="2026-06-30"
    elif n=="3":
        c["event"]["act_id"]="TEST-LIMITED-ACT"
        for r in c["evidence"][:2]:
            r.update(act_id="TEST-LIMITED-ACT",primary_source_id="TEST-LIMITED-ACT",territory=territory(["Тестовый район Б"]),url="local:test-fixture",issuer="Учебный орган власти" if r["source_type"]=="legal_act" else "Учебная служба",description="СИНТЕТИЧЕСКИЙ акт с ограниченной территорией; не изменение реального акта №108-р")
    elif n=="4":
        c["evidence"]=[r for r in c["evidence"] if r["evidence_id"]!="E-003"]
        c["evidence"][3]["status"]="unverified"
    elif n=="5":
        c["evidence"][-1].update(status="verified",conclusion="contradicts",is_synthetic=True,description="СИНТЕТИЧЕСКАЯ интерпретация снимка для теста противоречия; не результат реального анализа Анны")
    elif n!="1": raise ValueError("Нет такого сценария")
    return c

def our_trap():
    c=base_case("AG-TRAP-001")
    c["policy"]["start_date"]="2026-08-05"
    c["evidence"][2]["date"]="2026-08-05"
    return c

def open_data():
    return json.loads((BASE/"data"/"open_data.json").read_text(encoding="utf-8-sig"))

def initial_open_data():
    c=base_case("AG-OPEN-PLACEHOLDER")
    c["evidence"]=[r for r in c["evidence"] if r["condition"]!="U2" and r["source_type"]!="damage_report"]
    for r in c["evidence"]:
        r["status"]="unverified";r["is_synthetic"]=False
        if r["condition"]=="U1": r["description"]="Ссылка найдена командой; реквизиты, дата сообщения и охват подлежат сверке Радмилой"
    return c
