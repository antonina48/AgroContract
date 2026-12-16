"""Проверка из терминала без Streamlit. Сохраняет фактические результаты."""
import argparse, csv, json
from pathlib import Path
from contract import Engine
from scenarios import scenario, EXPECTED, LABELS, our_trap, open_data
BASE = Path(__file__).resolve().parent

def save_json(path, obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf-8")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="JSON другого участника")
    parser.add_argument("--mode", choices=["demo","open"],default="demo")
    parser.add_argument("--output", type=Path, default=BASE/"results"/"external_result.json")
    args=parser.parse_args()
    if args.input:
        obj=json.loads(args.input.read_text(encoding="utf-8-sig"))
        r=Engine().evaluate(obj, mode=args.mode)
        save_json(args.output,r)
        print(f"{r['outcome']} | {r['reason']} | перевод {r['transferred_kopecks']/100:,.2f} руб.")
        print(f"Результат: {args.output}")
        return
    results=[]
    for n,expected in EXPECTED.items():
        r=Engine().evaluate(scenario(n)); results.append({"scenario":n,"description":LABELS[n],"expected":expected,"actual":r["outcome"],"passed":r["outcome"]==expected,"transfer_rub":r["transferred_kopecks"]/100,"independent_count":r["independent_count"],"state":r["state"],"reason":r["reason"]})
        save_json(BASE/"results"/f"scenario_{n}_result.json",r)
        print(f"{n}: {r['outcome']} | {r['transferred_kopecks']/100:,.2f} руб. | {'PASS' if r['outcome']==expected else 'FAIL'}")
    with (BASE/"results"/"scenario_results.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=results[0].keys());w.writeheader();w.writerows(results)
    own=Engine().evaluate(our_trap()); save_json(BASE/"results"/"own_trap_local_result.json",own)
    real=Engine().evaluate(open_data(),mode="open"); save_json(BASE/"results"/"open_data_result.json",real)
    print(f"Своя ловушка (локальный прогон): {own['outcome']}")
    print(f"Открытые данные (неполный набор): {real['outcome']}")
    print(f"Итог: {sum(x['passed'] for x in results)}/5. Чужая ловушка проверяется отдельно после получения.")
    if not all(x["passed"] for x in results): raise SystemExit(1)

if __name__=="__main__": main()
