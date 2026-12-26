"""Turn saved AEGIS reports into one readable web page.

python3 demo/report_page.py before.json after.json > report.html
"""
import html
import json
import sys

STYLE = """body{font:17px system-ui,sans-serif;background:#f4f5f7;color:#1c2330;max-width:760px;margin:40px auto;padding:0 16px}
.f{background:#fff;border-radius:10px;padding:14px 18px;margin:12px 0;border-left:8px solid #d92d20}
.resolved{border-color:#12805c}.inconclusive{border-color:#b7791f}b.s{text-transform:uppercase}"""


def page(reports):
    out = [f"<!doctype html><meta charset='utf-8'><title>AEGIS report</title><style>{STYLE}</style><h1>AEGIS security report</h1>"]
    e = lambda value: html.escape(str(value))
    for report in reports:
        out.append(f"<h2>{e(report['project_name'])}: {e(report['gate_decision'])}</h2>")
        out += [f"<p>Blocked: {e(reason)}</p>" for reason in report["blocked_reasons"]]
        for f in report["findings"]:
            status = f["verification_status"]
            out.append(f"<div class='f {e(status)}'><b class='s'>{e(status.replace('_', ' '))}</b>"
                       f"<h3>{e(f['title'])}</h3><p>{e(f['evidence'])}</p><p>Fix: {e(f['recommended_fix'])}</p></div>")
        if report.get("ai"):
            out.append(f"<div class='f inconclusive'><b>AI summary</b><p>{e(report['ai']['summary'])}</p></div>")
        out.append("<p><small>" + " ".join(map(e, report["limitations"])) + "</small></p>")
    return "".join(out)


if __name__ == "__main__":
    reports = []
    for name in sys.argv[1:]:
        with open(name, encoding="utf-8-sig") as file:
            reports.append(json.load(file))
    print(page(reports))
