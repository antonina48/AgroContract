"""Интерфейс учебного прототипа AgroContract."""
import json, hashlib
from pathlib import Path
import streamlit as st
import pandas as pd
from contract import Engine
from scenarios import EXPECTED,LABELS,scenario,open_data,our_trap
BASE=Path(__file__).resolve().parent
st.set_page_config(page_title="AgroContract | Страховой аванс",page_icon="🌱",layout="wide")
st.markdown("""<style>.block-container{max-width:1180px;padding-top:2rem} [data-testid='stMetric']{border:1px solid #d5e0d5;border-radius:12px;padding:12px} h1,h2,h3{letter-spacing:-.02em}</style>""",unsafe_allow_html=True)

def fmt(cents): return f"{cents/100:,.2f}".replace(","," ").replace(".",",")+" ₽"
def json_text(obj): return json.dumps(obj,ensure_ascii=False,indent=2)

st.title("🌱 AgroContract")
st.caption("ВЕКТОР 2026 · Кейс 24 · Шербакульский район · Омская область")
st.write("От спутниковых данных к обоснованному решению о страховом авансе")
st.info("Учебный прототип. Все деньги — числовая симуляция. Синтетические договоры и доказательства помечены. Дата события 10.07.2026 — модельное допущение.")
if "engines" not in st.session_state: st.session_state.engines={}
if "results" not in st.session_state: st.session_state.results={}
with st.sidebar:
    st.header("Панель проверки")
    choice=st.radio("Набор данных",["Обязательные сценарии","Открытые данные","Своя ловушка","Загрузить JSON"])
    mode="demo"; payload=None; key=""
    if choice=="Обязательные сценарии":
        n=st.selectbox("Сценарий",list(EXPECTED),format_func=lambda n:f"{n}. {LABELS[n]}")
        payload=scenario(n);key=f"scenario-{n}";st.caption("Ожидается: "+EXPECTED[n])
    elif choice=="Открытые данные":
        mode="open";key="open"
        try: payload=open_data()
        except (OSError,ValueError) as exc: st.error(f"Ошибка open_data.json: {exc}")
    elif choice=="Своя ловушка": payload=our_trap();key="own-trap"
    else:
        mode=st.radio("Режим",["demo","open"],format_func=lambda x:"Учебная симуляция" if x=="demo" else "Только открытые данные")
        key="upload-"+mode
        f=st.file_uploader("Файл с policy, event, evidence",type=["json"])
        if f:
            try:
                if f.size>1_000_000: raise ValueError("Файл больше 1 МБ")
                payload=json.loads(f.getvalue().decode("utf-8-sig"))
                if not isinstance(payload,dict): raise ValueError("Ожидается объект JSON")
            except (UnicodeError,ValueError) as exc: st.error(f"Некорректный JSON: {exc}")
        else: st.caption("Пример формата — data/scenario_1.json")
    if st.button("Сбросить текущую учебную сессию"):
        st.session_state.engines.pop(key,None);st.session_state.results.pop(key,None)
        st.rerun()
    st.caption("Изолированные учебные кошельки для каждого сценария. Повторный запуск в той же сессии не переводит аванс дважды. При сбросе/перезапуске начинается новый эксперимент.")
    st.divider(); st.caption("Чернявская Антонина · Власова Радмила · Морозова Камилла · Ширяева Анна")

main, satellite, about = st.tabs(["Проверка контракта","Спутниковые данные","Методика и ограничения"])
with main:
    if payload is None: st.warning("Выберите набор или загрузите файл JSON.")
    else:
        engine=st.session_state.engines.setdefault(key,Engine())
        with st.expander("Входные данные JSON (можно изменить для повторной проверки)"):
            text=json_text(payload)
            digest=hashlib.sha256(text.encode()).hexdigest()[:12]
            edited=st.text_area("JSON",value=text,height=380,key=f"json-{key}-{digest}")
            st.download_button("Скачать исходный набор JSON",data=text,file_name="input.json",mime="application/json",key=f"download-{key}")
        try:
            current=json.loads(edited)
            if not isinstance(current,dict): raise ValueError("Ожидается объект JSON")
        except ValueError as exc:
            current=None;st.error(f"Исправьте JSON: {exc}")
        p=current.get("policy",{}) if current is not None else {}
        e=current.get("event",{}) if current is not None else {}
        p=p if isinstance(p,dict) else {};e=e if isinstance(e,dict) else {}
        left,right=st.columns([2,1])
        with left:
            st.subheader("Договор и событие")
            st.write(f"**Полис:** {p.get('policy_id','—')} · **Культура:** {p.get('crop','—')}")
            st.write(f"**Территория:** {p.get('region','—')}, {p.get('district','—')} · **Площадь:** {p.get('area_ha','—')} га")
            st.write(f"**Период:** {p.get('start_date','—')} — {p.get('end_date','—')}")
            st.write(f"**Дата события:** {e.get('event_date','—')} · **Дата акта:** {e.get('act_date','—')}")
            if p.get("is_synthetic"): st.caption("Полис синтетический; не реальный страховщик или фермер.")
        with right:
            st.metric("Страховая сумма",str(p.get("insured_sum","—"))+" ₽")
            st.metric("Доля аванса","30%")
        if st.button("Проверить страховой случай",type="primary",disabled=current is None):
            r=engine.evaluate(current,mode=mode)
            st.session_state.results[key]={"result":r,"input_hash":hashlib.sha256(edited.encode()).hexdigest()}
        record=st.session_state.results.get(key)
        st.subheader("Симулированные кошельки")
        a,b=st.columns(2);a.metric("Страховщик",fmt(engine.wallet.insurer));b.metric("Фермер",fmt(engine.wallet.farmer))
        if record:
            r=record["result"]
            if record["input_hash"]!=hashlib.sha256(edited.encode()).hexdigest(): st.warning("JSON изменён после последней проверки. Нажмите кнопку повторно: ниже предыдущий результат.")
            st.subheader("Результат")
            status=r["outcome"]
            if status=="PAY_ADVANCE": st.success(f"{status} · {r['reason']}")
            elif status=="NO_PAY": st.error(f"{status} · {r['reason']}")
            else: st.warning(f"{status} · {r['reason']}")
            if r["already_paid"]: st.info("Аванс уже перечислен. Повторного перевода нет.")
            c1,c2,c3=st.columns(3);c1.metric("Переведено в этом запуске",fmt(r["transferred_kopecks"]));c2.metric("Независимые подтверждения",r["independent_count"]);c3.metric("Состояние",r["state"])
            st.subheader("Условия")
            names={"U1":"ЧС и территория","U2":"Полис и покрытие","U3":"Ущерб полям"}
            statuses={"confirmed":"Подтверждено","missing":"Недостаточно данных","conflict":"Противоречие","failed":"Не подтверждено / нарушено"}
            st.table([{"Условие":f"{u} — {names[u]}","Статус":statuses[v["status"]],"Подтверждения":", ".join(v["verified_ids"]) or "—","Опровергающие":", ".join(v["negative_ids"]) or "—"} for u,v in r["checks"].items()])
            if r["missing"]:
                st.markdown("**Что требуется дополнительно:**")
                for item in r["missing"]: st.write("• "+item)
            st.caption("Независимый набор: "+(", ".join(r["independent_ids"]) or "нет"))
            st.subheader("История состояний")
            st.code(" → ".join(r["states"]),language=None)
            with st.expander("Журнал проверки",expanded=True): st.dataframe(r["log"],use_container_width=True,hide_index=True)
            if engine.wallet.transactions:
                st.subheader("Учебные транзакции")
                st.table([{"Полис":k[1],"Событие":k[2],"ID":v["transaction_id"],"Сумма":fmt(v["amount_kopecks"])} for k,v in engine.wallet.transactions.items()])
            st.download_button("Скачать результат проверки JSON",data=json_text(r),file_name="contract_result.json",mime="application/json",key=f"result-{key}")
        else: st.caption("Нажмите кнопку проверки, чтобы запустить реальный алгоритм, а не заранее заданный ответ.")
        rows=current.get("evidence",[]) if current else []
        if isinstance(rows,list):
            st.subheader("Входные подтверждения")
            st.dataframe([{"ID":r.get("evidence_id"),"Условие":r.get("condition"),"Организация":r.get("issuer"),"Метод":r.get("method"),"Дата":r.get("date"),"Статус":r.get("status"),"Первоисточник":r.get("primary_source_id"),"Синтетическое":r.get("is_synthetic"),"Ссылка":r.get("url")} for r in rows if isinstance(r,dict)],use_container_width=True,hide_index=True)

with satellite:
    st.header("Sentinel-2 L2A · NDVI")
    st.write(
        "Шербакульский район Омской области, "
        "окрестности озера Эбейты. "
        "Площадь исследования — 361 га. Тайл T42UXF."
    )

    st.info(
        "Порог облачности над исследуемым полем — 20%. "
        "Снимки с облаками, тенями или неизвестной облачностью "
        "над полем исключаются из количественного сравнения."
    )

    try:
        df = pd.read_csv(BASE / "data" / "ndvi.csv")

        df["accepted"] = (
            df["cloud_field_percent"].between(0, 20)
            & (df["field_obscured"] == 0)
        )

        df["status"] = df["accepted"].map({
            True: "Пригоден",
            False: "Исключён"
        })

        st.subheader("Сравнение спутниковых снимков")

        table = df[
            [
                "date",
                "cloud_tile_percent",
                "cloud_field_percent",
                "ndvi_peak",
                "status"
            ]
        ].rename(columns={
            "date": "Дата",
            "cloud_tile_percent": "Облачность тайла, %",
            "cloud_field_percent": "Облачность поля, %",
            "ndvi_peak": "Пик NDVI",
            "status": "Результат фильтра"
        })

        st.dataframe(
            table,
            use_container_width=True,
            hide_index=True
        )

        valid = df[
            df["accepted"]
            & df["date"].str.startswith("2026")
        ].sort_values("date")

        if len(valid) >= 2:
            before = valid.iloc[0]["ndvi_peak"]
            after = valid.iloc[-1]["ndvi_peak"]

            col1, col2, col3 = st.columns(3)

            col1.metric("NDVI до", f"{before:.2f}")
            col2.metric("NDVI после", f"{after:.2f}")

            if before > 0:
                decline = (before - after) / before * 100
                col3.metric("Снижение пика NDVI", f"{decline:.1f}%")

            st.bar_chart(
                valid.set_index("date")[["ndvi_peak"]]
            )

        st.warning(
            "Снижение NDVI не доказывает гибель урожая "
            "конкретного страхователя. Необходимы сведения "
            "о культуре, наземное обследование и подтверждение ущерба."
        )

    except (OSError, ValueError, KeyError) as exc:
        st.error(f"Ошибка чтения ndvi.csv: {exc}")

    st.subheader("Спутниковые изображения")

    try:
        metadata = json.loads(
            (BASE / "assets" / "metadata.json").read_text(
                encoding="utf-8-sig"
            )
        )

        cols = st.columns(2)

        for i, row in enumerate(metadata):
            path = BASE / "assets" / Path(row["file"]).name

            with cols[i % 2]:
                st.markdown(f"**{row['date']}**")

                if path.is_file():
                    st.image(str(path), use_container_width=True)
                else:
                    st.caption("Изображение отсутствует")

                st.caption(
                    f"Облачность тайла: {row['cloud_percent']}%. "
                    f"{row['note']}"
                )

    except (OSError, ValueError, KeyError) as exc:
        st.error(f"Ошибка чтения metadata.json: {exc}")

    st.markdown(
        "[Источник: Copernicus Browser]"
        "(https://browser.dataspace.copernicus.eu/)"
    )

