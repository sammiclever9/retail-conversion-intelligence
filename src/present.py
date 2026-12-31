"""Render both self-contained HTMLs and the reproducible figure from model output."""
from pathlib import Path
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT, WEB = ROOT / "output", ROOT / "web"
INK, TEAL, AMBER = "#172c42", "#08776e", "#be6c19"


def main():
    WEB.mkdir(exist_ok=True)
    summary = json.loads((OUT / "summary.json").read_text())
    monthly = pd.read_csv(OUT / "monthly.csv")
    slices = pd.read_csv(OUT / "slices.csv")
    curves = pd.read_csv(OUT / "thresholds.csv")
    data = dict(summary=summary, monthly=json.loads(monthly.to_json(orient="records")),
                slices=json.loads(slices.to_json(orient="records")), curves=json.loads(curves.to_json(orient="records")))
    for name in ["index", "studio"]:
        template = (ROOT / "templates" / f"{name}.html").read_text(encoding="utf-8")
        html = template.replace("/*STYLE*/", (ROOT / "templates/theme.css").read_text()).replace(
            "/*DATA*/", json.dumps(data, separators=(",", ":"), allow_nan=False))
        (WEB / f"{name}.html").write_text(html, encoding="utf-8")
    fig, ax = plt.subplots(1, 2, figsize=(12, 5.4), gridspec_kw={"width_ratios": [1.5, 1]})
    fig.patch.set_facecolor("#f9faf7")
    fig.subplots_adjust(top=.73, bottom=.22, wspace=.30, left=.07, right=.975)
    for a in ax:
        a.set_facecolor("#f9faf7"); a.spines[["top", "right", "left"]].set_visible(False)
        a.grid(axis="y", color="#dbe2df"); a.set_axisbelow(True); a.tick_params(axis="both", length=0, colors=INK)
    fig.text(.055,.94,"RETAIL  /  CONVERSION INTELLIGENCE",fontsize=11,color=TEAL,weight="bold")
    fig.text(.055,.84,"One score threshold, two different months", fontsize=24, weight="bold",color=INK)
    ax[0].bar(monthly.month, monthly.purchase_rate*100,
              color=[{"train":"#a8b7ba","calibration":AMBER,"test":TEAL}[v] for v in monthly.partition])
    ax[0].set_title("Purchase rate by observed month", loc="left",fontsize=13,pad=12,color=INK)
    ax[0].set_ylabel("Purchases per 100 sessions"); ax[0].set_ylim(0,30)
    st=slices.loc[slices.dimension.eq("Month")].set_index("category").loc[["Nov","Dec"]]
    vals=st.precision*100
    ax[1].bar(vals.index,vals,color=[TEAL,"#5e878e"],width=.52); ax[1].set_ylim(0,55)
    ax[1].set_title("Purchasers among flagged sessions",loc="left",fontsize=13,pad=12,color=INK)
    ax[1].set_ylabel("Precision (%)")
    for i,v in enumerate(vals):
        ax[1].text(i,v+2,f"{v:.1f}%",ha="center",fontsize=12,color=INK,weight="bold")
    fig.text(.055,.105,"Gray: model fitting    /    Amber: October calibration    /    Teal: held out",fontsize=10,color=INK)
    fig.text(.055,.045,"Source: C. Sakar & Y. Kastro, UCI Online Shoppers Purchasing Intention Dataset (CC BY 4.0). Retrospective session analysis.",fontsize=8,color="#506070")
    (ROOT/"assets").mkdir(exist_ok=True)
    fig.savefig(ROOT/"assets/holdout.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    main()
