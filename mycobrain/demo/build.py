"""Assemble the website: python3 mycobrain/demo/build.py OUT_DIR [--film film.mp4] [--stills DIR]

Needs room.js, built once from src/live.js with esbuild (see README)."""
import base64
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT.parent))
from mycobrain.recipes import RECIPES, SEASON, UNSEEN      # noqa: E402
from mycobrain.twin import PARAMS                          # noqa: E402

read = lambda p: json.loads((ROOT/p).read_text())


def copy(exam, learn, fault):
    from statistics import mean
    t, u = exam["trained_crops"], exam["unseen_crops"]
    s, usual = learn["strange"], learn["usual"]
    drop = lambda x: round(100*(1-mean(x["error_live"][7:])/mean(x["error_factory"][7:])))
    lo, hi = min(x["gain"]["rules"]["points"] for x in t.values()), max(x["gain"]["rules"]["points"] for x in t.values())
    return {
        "examTitle": f"On crops it trained for, the AI held the full climate band {lo:.0f} to {hi:.0f} points more of the time than sensor rules, in real Patna weather",
        "newTitle": f"New crops from a recipe alone: {', '.join(f'{k} {v['mean']['brain']['ok']:.0f}%' for k, v in u.items())} of the time in band",
        "learnKind": "usual",
        "learnTitle": f"Learning on the job added {usual['live_minus_frozen']:.1f} points of time in band",
        "learnText": f"Each room gets its own model, corrected every five minutes. Over 14 days in {usual['rooms']} new rooms with real Patna weather, the learning controller beat the same network with learning switched off by {usual['live_minus_frozen']:.1f} points (95% interval {usual['ci'][0]:.1f} to {usual['ci'][1]:.1f}) and used {100*(1-usual['kwh_day']['live']/usual['kwh_day']['frozen']):.0f}% less power. "
                     f"In an earlier test, in rooms unlike its training rooms, prediction error fell {drop(s)}%, but time in band did not clearly change ({s['live_minus_frozen']:+.1f} points, {s['ci'][0]:+.1f} to {s['ci'][1]:+.1f}), because the machines were already at their limit.",
        "faultText": f"{fault['rooms']:,} simulated rooms, each with one random failure or none. When the failed machine was needed, the alarm network named it this often. It blamed the wrong machine in {fault['wrong_machine_percent']}% of failures and raised {fault['false_alarms_per_room_per_30_days']} false alarms per room per 30 days. A failure in a machine that is not needed often shows no sign, so it stays silent.",
        "truth": [
            "<b>Real:</b> the networks, their training, the live learning, and every test number here. The scores belong to the version trained on real weather. The rooms on this page run our first trained version.",
            "<b>Real:</b> the weather in the tests, measured in Patna from 2023 to 2025. Live learning was also tested on 46 days of readings from a real oyster mushroom house in Thailand.",
            "<b>Real:</b> our hand-grown milky and oyster trials, shown here.",
            "<b>Simulated:</b> every room and its sensor readings, using heat, moisture and CO₂ balances. On this page the weather is simulated too.",
            "<b>Not shown yet:</b> any gain in yield, savings or crop loss. Only a real grow cycle can measure those.",
            "<b>Next:</b> run beside the real sensors in advice-only mode, compare with the grower’s own choices, then take supervised control of one machine at a time.",
        ],
    }


def payload():
    exam = {"trained_crops": read("results/exam_real.json"), "unseen_crops": read("results/exam_real_unseen.json")}
    learn = {"usual": read("results/selflearn_real.json")["real"], "strange": read("results/selflearn.json")["strange"]}
    fault = read("results/faults_real.json")
    net = read("weights/controller.json")
    return dict(net=net["layers"], params=net["parameters"], prior=read("weights/room_model.json"), faults=read("weights/faults.json"),
                tuned=read("baselines.json"), recipes=RECIPES, unseen=UNSEEN, season=SEASON, exam=exam, learn=learn,
                faultExam=fault, copy=copy(exam, learn, fault)) | {"params_range": list(PARAMS.values())}


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    img = lambda p: "data:image/jpeg;base64,"+base64.b64encode(Path(p).read_bytes()).decode()
    page = (HERE/"page.html").read_text()
    data = json.dumps(payload(), separators=(",", ":")).replace("</", "<\\/")
    for k, v in {"@@STILL@@": img(HERE/"img/still.jpg"), "@@POSTER@@": img(HERE/"img/poster.jpg"), "@@PHOTO1@@": img(HERE/"img/milky.jpg"),
                 "@@PHOTO2@@": img(HERE/"img/harvest.jpg"), "@@ENGINE@@": (HERE/"engine.js").read_text(), "@@DATA@@": data}.items():
        assert k in page, k
        page = page.replace(k, v)
    (out/"index.html").write_text(page)
    d = payload()
    small = json.dumps({k: d[k] for k in ("net", "prior", "faults", "recipes", "unseen", "season", "params_range")}, separators=(",", ":"))
    lab = (HERE/"lab.html").read_text()
    for k, v in {"@@STILL@@": img(HERE/"img/still.jpg"), "@@ENGINE@@": (HERE/"engine.js").read_text(), "@@LAB@@": (HERE/"lab.js").read_text(), "@@DATA@@": small}.items():
        assert k in lab, k
        lab = lab.replace(k, v)
    (out/"lab.html").write_text(lab)
    dash = (HERE/"dashboard.html").read_text()
    for k, v in {"@@ENGINE@@": (HERE/"engine.js").read_text(), "@@LAB@@": (HERE/"lab.js").read_text(), "@@DATA@@": small}.items():
        assert k in dash, k
        dash = dash.replace(k, v)
    (out/"dashboard.html").write_text(dash)
    (out/"room.js").write_bytes((HERE/"room.js").read_bytes())
    print("built", out/"index.html", len(page)//1024, "KB")


if __name__ == "__main__":
    main()
