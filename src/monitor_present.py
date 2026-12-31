"""Render the capacity monitor and its static README figure using aggregate evidence only."""
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .monitor import BUDGETS, ROOT, run


def render(tables):
    template = (ROOT/"templates/monitor.html").read_text()
    options = ''.join(f'<option value="{k}"{" selected" if k==100 else ""}>{k} sessions</option>' for k in BUDGETS)
    page = template.replace("/*STYLE*/", (ROOT/"templates/theme.css").read_text()).replace(
        "/*OPTIONS*/", options).replace("/*DATA*/", json.dumps(tables, allow_nan=False, separators=(",", ":")))
    (ROOT/"web/monitor.html").write_text(page, encoding="utf-8")
    budgets = [r for r in tables["capacity"] if r["budget"]==100]
    perf = [r for r in tables["monthly"] if r["month"]!="Oct"]
    fig, ax = plt.subplots(1,2,figsize=(11.4,5.2), layout=None)
    ink, teal, amber, bg = "#193046", "#08776d", "#9b6324", "#f6f7f3"
    fig.patch.set_facecolor(bg)
    fig.subplots_adjust(left=.07,right=.97,bottom=.23,top=.72,wspace=.29)
    fig.text(.06,.92,"RETAIL CONVERSION INTELLIGENCE  /  MONITOR 01",color=teal,fontsize=11,weight="bold")
    fig.text(.06,.815,"The same review budget, two different months",color=ink,fontsize=22,weight="bold")
    for a in ax:
        a.set_facecolor(bg); a.spines[["top","right","left"]].set_visible(False)
        a.grid(axis="y",color="#dbe2df"); a.set_axisbelow(True); a.tick_params(axis="both",length=0,colors=ink)
        a.set_xticks([0,1],["November","December"])
    for a,title,limit,fields,rows in [
        (ax[0],"Buyers found per 100 reviews",61,[("captured","Ranked",teal),("random_expected","Random (expected)",amber)],budgets),
        (ax[1],"Purchases per 100 completed sessions",32,[("prevalence","Observed",teal),("mean_score","Model forecast",amber)],perf)]:
        for j,(field,label,color) in enumerate(fields):
            vals=[float(r[field])*(100 if a is ax[1] else 1) for r in rows]
            x=[i+(j-.5)*.33 for i in range(2)]
            bars=a.bar(x,vals,.30,color=color,label=label)
            a.bar_label(bars,labels=[f"{v:.1f}" if field!="captured" else str(int(v)) for v in vals],padding=3,color=ink)
        a.set_title(title,loc="left",fontsize=13,pad=13,color=ink,weight="bold"); a.set_ylim(0,limit)
        a.legend(ncols=2,loc="upper center",bbox_to_anchor=(.5,-.10),frameon=False,fontsize=9)
    fig.text(.06,.038,"Source: UCI Online Shoppers Purchasing Intention Dataset (CC BY 4.0). Completed sessions; no sales uplift is estimated.",fontsize=9,color=ink)
    fig.savefig(ROOT/"assets/capacity-monitor.png",dpi=140,facecolor=bg); plt.close(fig)


def main():
    render(run())


if __name__ == "__main__":
    main()
