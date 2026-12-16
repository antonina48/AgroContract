"""AgroContract — детерминированная учебная модель, без реальных платежей."""
from datetime import date
from decimal import Decimal, InvalidOperation
from dataclasses import dataclass, field
from copy import deepcopy

OUTCOMES = {"PAY_ADVANCE": "ADVANCE_PAID", "NO_PAY": "REJECTED", "NOT_ENOUGH_DATA": "WAITING_DATA", "MANUAL_REVIEW": "MANUAL_REVIEW"}
TRANSITIONS = {"POLICY_ACTIVE": {"EVENT_REPORTED"}, "EVENT_REPORTED": {"CHECKING"}, "CHECKING": set(OUTCOMES.values()), "WAITING_DATA": {"CHECKING"}, "MANUAL_REVIEW": {"CHECKING"}, "ADVANCE_PAID": set(), "REJECTED": set()}
CONDITIONS = ("U1", "U2", "U3")
TYPES = {"U1": {"legal_act", "official_notice"}, "U2": {"policy_record"}, "U3": {"damage_report", "satellite", "weather"}}

def day(value):
    if not isinstance(value, str):
        raise ValueError("Дата должна быть строкой YYYY-MM-DD")
    return date.fromisoformat(value)

def number(value):
    if isinstance(value, bool):
        raise ValueError("Ожидалось число")
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError("Некорректное число") from None
    if not result.is_finite():
        raise ValueError("Число должно быть конечным")
    return result

def rubles(value):
    n = number(value)
    if n < 0 or n != n.quantize(Decimal("0.01")) or n > Decimal("1000000000000"):
        raise ValueError("Сумма: от 0 до 1 трлн, максимум 2 десятичных знака")
    return int(n * 100)

def text_field(obj, key):
    v = obj.get(key)
    if not isinstance(v, str) or not v.strip():
        raise ValueError(f"Нет корректного поля {key}")
    return v.strip()

def norm(value):
    return " ".join(value.casefold().split())

def matches(territory, policy):
    """Явный охват всех районов — только при districts=['*']."""
    if not isinstance(territory, dict):
        raise ValueError("Нет территории источника")
    region = text_field(territory, "region")
    districts = territory.get("districts")
    lands = territory.get("land_categories")
    if not isinstance(districts, list) or not districts or not all(isinstance(x, str) and x.strip() for x in districts):
        raise ValueError("Не указан перечень районов или явный охват всей области")
    if not isinstance(lands, list) or not lands or not all(isinstance(x, str) and x.strip() for x in lands):
        raise ValueError("Не указана категория земель")
    return (norm(region) == norm(policy["region"]) and
            ("*" in districts or norm(policy["district"]) in {norm(x) for x in districts}) and
            ("*" in lands or norm(policy["land_category"]) in {norm(x) for x in lands}))

def independent_subset(rows):
    """Максимальное множество с различными issuer, method и primary_source_id.
    Не просто число URL. Вход ограничен 24 подтверждениями.
    """
    rows = sorted(rows, key=lambda x: x["evidence_id"])
    best = []
    def visit(i, selected, used):
        nonlocal best
        if len(selected) + len(rows) - i <= len(best):
            return
        if i == len(rows):
            if len(selected) > len(best):
                best = selected[:]
            return
        r = rows[i]
        keys = tuple(norm(r[k]) for k in ("issuer", "method", "primary_source_id"))
        if all(k not in s for k, s in zip(keys, used)):
            visit(i+1, selected+[r], tuple(s|{k} for s,k in zip(used,keys)))
        visit(i+1, selected, used)
    visit(0, [], (set(), set(), set()))
    return [r["evidence_id"] for r in best]

@dataclass
class Wallet:
    insurer: int = 200_000_000  # копейки
    farmer: int = 0
    transactions: dict = field(default_factory=dict)

@dataclass
class Engine:
    wallet: Wallet = field(default_factory=Wallet)
    states: dict = field(default_factory=dict)
    history: dict = field(default_factory=dict)
    decisions: dict = field(default_factory=dict)
    counter: int = 0

    def evaluate(self, payload, mode="demo"):
        if mode not in {"demo", "open"}:
            raise ValueError("Неизвестный режим")
        self.counter += 1
        logs, missing, notes = [], [], []
        checks = {u: {"status": "missing", "verified_ids": [], "negative_ids": []} for u in CONDITIONS}
        eligible, neg = {u: [] for u in CONDITIONS}, {u: [] for u in CONDITIONS}
        key = (mode, f"invalid-{self.counter}", "invalid")
        states = ["POLICY_ACTIVE"]
        before = {"insurer": self.wallet.insurer, "farmer": self.wallet.farmer}
        independent = []
        advance = 0
        p, e = {}, {}

        def log(rule, detail):
            logs.append({"rule": rule, "detail": detail})

        def transition(new):
            if new not in TRANSITIONS[states[-1]]:
                raise RuntimeError(f"Недопустимый переход {states[-1]} -> {new}")
            log("STATE", f"{states[-1]} → {new}")
            states.append(new)

        def finish(outcome, rule, reason, transferred=0):
            transition(OUTCOMES[outcome])
            log(rule, reason)
            log("WALLET", f"Перевод {transferred/100:,.2f} руб.; баланс страховщика {self.wallet.insurer/100:,.2f}, фермера {self.wallet.farmer/100:,.2f}")
            result = {"outcome": outcome, "state": states[-1], "rule": rule, "reason": reason,
                      "mode": mode, "policy_id": p.get("policy_id"), "event_id": e.get("event_id"),
                      "checks": checks, "independent_count": len(independent), "independent_ids": independent,
                      "missing": list(dict.fromkeys(missing)), "advance_calculated_kopecks": advance,
                      "transferred_kopecks": transferred, "wallet_before": before,
                      "wallet_after": {"insurer": self.wallet.insurer, "farmer": self.wallet.farmer},
                      "states": states[:], "log": logs[:], "notes": notes[:], "already_paid": False}
            self.states[key] = states[-1]
            self.history[key] = states[:]
            self.decisions[key] = deepcopy(result)
            return result

        try:
            if not isinstance(payload, dict):
                raise ValueError("Вход должен быть объектом JSON")
            p, e = payload["policy"], payload["event"]
            rows = payload["evidence"]
            if not isinstance(p, dict) or not isinstance(e, dict) or not isinstance(rows, list) or len(rows) > 24:
                raise ValueError("Нужны policy, event и список evidence (до 24 записей)")
            for k in ("policy_id", "region", "district", "crop", "land_category", "program"):
                text_field(p,k)
            for k in ("event_id", "act_id"):
                text_field(e,k)
            start, end, event_date, act_date = day(p["start_date"]), day(p["end_date"]), day(e["event_date"]), day(e["act_date"])
            if start > end or event_date > act_date:
                raise ValueError("Некорректная последовательность дат")
            if event_date == act_date:
                raise ValueError("Дата события и акта должны быть обоснованы отдельно для данного кейса")
            if type(p.get("is_synthetic")) is not bool or type(e.get("is_synthetic")) is not bool or type(p.get("covered_chs")) is not bool:
                raise ValueError("Нужны логические поля is_synthetic и covered_chs")
            amount = rubles(p["insured_sum"])
            if amount <= 0 or not (0 < number(p["area_ha"]) <= Decimal("1000000000")) or number(p["advance_rate"]) != Decimal("0.30"):
                raise ValueError("Площадь и страховая сумма должны быть положительными, доля аванса — 0.30")
            # Округление до копейки: половина копейки вверх.
            advance = (amount*30 + 50)//100
            key = (mode, p["policy_id"], e["event_id"])
            # Идентификатор платежа закреплён за договором и событием в рамках сеанса.
            if key in self.wallet.transactions or self.states.get(key) == "REJECTED":
                old = deepcopy(self.decisions[key])
                old["wallet_before"] = before
                old["wallet_after"] = before.copy()
                old["transferred_kopecks"] = 0
                old["already_paid"] = key in self.wallet.transactions
                old["log"].append({"rule": "TERMINAL_STATE", "detail": "Аванс уже перечислен; повторного перевода нет." if old["already_paid"] else "Решение об отказе уже зафиксировано; новый тест требует отдельного сеанса."})
                return old
            if self.states.get(key) in {"WAITING_DATA", "MANUAL_REVIEW"}:
                states = self.history[key][:]
                transition("CHECKING")
            else:
                transition("EVENT_REPORTED"); transition("CHECKING")
            log("INPUT", f"Событие {event_date}; акт {act_date}; полис {start}—{end}; режим {mode}")
            ids = [r.get("evidence_id") for r in rows if isinstance(r,dict)]
            if len(ids) != len(rows) or any(not isinstance(i,str) or not i.strip() for i in ids) or len(set(ids)) != len(ids):
                raise ValueError("Подтверждения должны иметь уникальные непустые evidence_id")
        except (KeyError, TypeError, ValueError, InvalidOperation, OverflowError) as exc:
            if not isinstance(p,dict): p = {}
            if not isinstance(e,dict): e = {}
            if states[-1] == "POLICY_ACTIVE": transition("EVENT_REPORTED"); transition("CHECKING")
            missing.append(f"Корректные входные данные: {exc}")
            return finish("NOT_ENOUGH_DATA", "INVALID_INPUT", str(exc))

        real_policy_missing = mode == "open" and p["is_synthetic"]
        real_date_missing = mode == "open" and e["is_synthetic"]
        if real_policy_missing: missing.append("U2: действующий реальный полис и подтверждение страховщика")
        if real_date_missing: missing.append("Точная дата события конкретного хозяйства (10.07.2026 — модельная)")
        if not real_policy_missing and not real_date_missing:
            if not start <= event_date <= end:
                checks["U2"]["status"] = "failed"
                return finish("NO_PAY", "POLICY_DATE", "Дата события вне периода страхования")
            if not p["covered_chs"]:
                checks["U2"]["status"] = "failed"
                return finish("NO_PAY", "NO_COVERAGE", "Договор не покрывает ЧС")
        for row in rows:
            rid = row["evidence_id"]
            try:
                for k in ("condition", "issuer", "source_type", "method", "url", "primary_source_id", "event_id", "conclusion"):
                    text_field(row,k)
                u = row["condition"]
                if u not in CONDITIONS or row["source_type"] not in TYPES[u]:
                    raise ValueError("Несовместимый тип источника и условие")
                if row.get("status") not in {"verified","unverified"} or row["conclusion"] not in {"supports","contradicts","context"} or type(row.get("is_synthetic")) is not bool:
                    raise ValueError("Некорректный статус, вывод или признак синтетики")
                observed = day(row["date"])
                if row["event_id"] != e["event_id"]:
                    raise ValueError("Другое событие")
                if mode == "open" and row["is_synthetic"]:
                    raise ValueError("Синтетическое подтверждение исключено")
                if row["status"] != "verified":
                    raise ValueError("Статус unverified")
                if row["conclusion"] == "context":
                    raise ValueError("Контекст, не закрывает условие")
                scope_ok = matches(row.get("territory"),p)
                if u == "U1":
                    if row.get("act_id") != e["act_id"]:
                        raise ValueError("Документ относится к другому акту")
                    if observed < act_date or (row["source_type"] == "legal_act" and observed != act_date):
                        raise ValueError("Дата документа не соответствует акту")
                    if row["source_type"] == "legal_act" and not scope_ok:
                        neg[u].append(row); log("EVIDENCE", f"{rid}: проверенный целевой акт исключает территорию"); continue
                    if not scope_ok:
                        raise ValueError("Территория не совпадает")
                else:
                    if not scope_ok or row.get("policy_id") != p["policy_id"]:
                        raise ValueError("Не подтверждена привязка к договору и территории")
                    if u == "U3":
                        observation = day(row.get("observed_on",row["date"]))
                        if observation.year != event_date.year or observation < event_date or observed < observation:
                            raise ValueError("Наблюдение не относится к рассматриваемому периоду")
                        # NDVI/погода сами по себе не закрывают юридическое U3.
                        if row["source_type"] in {"satellite","weather"} and row["conclusion"] == "supports":
                            raise ValueError("Наблюдение — косвенный признак, нужен акт/подтверждение страховщика")
                (eligible if row["conclusion"] == "supports" else neg)[u].append(row)
                log("EVIDENCE", f"{rid}: принято ({u}, {row['conclusion']})")
            except (KeyError, TypeError, ValueError) as exc:
                log("EVIDENCE_SKIPPED", f"{rid}: {exc}")
        # U1 требует проверенного первичного акта: пересказ не заменяет проверку охвата.
        has_act = any(r["source_type"] == "legal_act" for r in eligible["U1"])
        for u in CONDITIONS:
            checks[u]["verified_ids"] = [r["evidence_id"] for r in eligible[u]]
            checks[u]["negative_ids"] = [r["evidence_id"] for r in neg[u]]
            ok = bool(eligible[u]) and (u != "U1" or has_act) and (u != "U2" or not real_policy_missing)
            checks[u]["status"] = "conflict" if ok and neg[u] else "confirmed" if ok else "failed" if neg[u] else "missing"
        independent = independent_subset([r for u in CONDITIONS for r in eligible[u]])
        log("INDEPENDENCE", f"Независимые подтверждения: {len(independent)}; ID: {', '.join(independent) or 'нет'}")
        for u in CONDITIONS:
            log("CONDITION", f"{u}: {checks[u]['status']}; подтверждения {checks[u]['verified_ids']}; отрицательные {checks[u]['negative_ids']}")
        if checks["U1"]["status"] == "conflict" or checks["U2"]["status"] == "conflict":
            return finish("MANUAL_REVIEW", "CONFLICT", "Противоречивые подтверждения по ЧС или договору")
        if any(r["source_type"] == "legal_act" for r in neg["U1"]) and not has_act:
            return finish("NO_PAY", "OUTSIDE_ZONE", "Проверенный акт не охватывает территорию хозяйства или опровергает ЧС")
        if neg["U2"] and not eligible["U2"] and not real_policy_missing:
            return finish("NO_PAY", "POLICY_NEGATIVE", "Проверенное подтверждение страховщика опровергает действие договора")
        if neg["U3"]:
            return finish("MANUAL_REVIEW", "DAMAGE_CONFLICT", "Есть отрицательные или противоречивые сведения об ущербе; нужна экспертная оценка")
        descriptions = {"U1": "Проверенный акт ЧС и подтверждение его территории", "U2": "Подтверждение действующего полиса", "U3": "Подтверждение ущерба конкретному застрахованному хозяйству"}
        for u in CONDITIONS:
            if checks[u]["status"] != "confirmed": missing.append(f"{u}: {descriptions[u]}")
        if len(independent) < 2: missing.append("Не менее двух подтверждений от разных организаций, с разными методами и первоисточниками")
        if missing:
            return finish("NOT_ENOUGH_DATA", "MISSING_EVIDENCE", "Не все условия подтверждены или нет независимых доказательств")
        if mode == "open":
            # Учебный прототип: даже полный открытый набор не переводит деньги в режиме проверки.
            return finish("MANUAL_REVIEW", "OPEN_MODE", "Проверка открытых данных: требуется подтверждение страховщика; перевод доступен только в учебном режиме")
        if self.wallet.insurer < advance:
            return finish("MANUAL_REVIEW", "INSUFFICIENT_FUNDS", "В симулированном кошельке страховщика недостаточно средств")
        self.wallet.insurer -= advance
        self.wallet.farmer += advance
        self.wallet.transactions[key] = {"amount_kopecks": advance, "transaction_id": f"SIM-{len(self.wallet.transactions)+1:04d}"}
        log("TRANSACTION", f"{self.wallet.transactions[key]['transaction_id']}: учебный перевод")
        return finish("PAY_ADVANCE", "ALL_VERIFIED", "U1, U2, U3 подтверждены; независимость проверена; аванс перечислен в симуляции", advance)
