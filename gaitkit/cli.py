"""gaitkit command line.

  gaitkit sheet VIDEO                 timestamped contact sheet, to choose segments for the session file
  gaitkit run SESSION.toml [--plot]   pose (cached) + analysis -> out/<session>/{summary,curves,timing}.json
  gaitkit frames SESSION.toml         clinic report PDFs -> label montages + CSV template to fill in
  gaitkit check-frames CSV            validate a filled-in report-frame CSV
  gaitkit device                      show which compute device pose tracking will use
"""
from __future__ import annotations
import argparse, json, sys, time
from pathlib import Path
from . import METHOD_VERSION


def main(argv=None):
    p = argparse.ArgumentParser(prog="gaitkit", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version=f"gaitkit method {METHOD_VERSION}")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sheet"); s.add_argument("video", type=Path); s.add_argument("--every", type=float, default=0.5)
    r = sub.add_parser("run"); r.add_argument("session", type=Path, nargs="+"); r.add_argument("--plot", action="store_true")
    r.add_argument("--device"); r.add_argument("--model", default=None); r.add_argument("--out", type=Path, default=Path("out"))
    r.add_argument("--cache", type=Path, default=Path("cache"))
    f = sub.add_parser("frames"); f.add_argument("session", type=Path); f.add_argument("--out", type=Path, default=Path("out"))
    c = sub.add_parser("check-frames"); c.add_argument("csv", type=Path)
    sub.add_parser("device")
    a = p.parse_args(argv)

    if a.cmd == "device":
        from .pose import pick_device
        print(pick_device())
    elif a.cmd == "sheet":
        from .sheet import contact_sheet
        out = a.video.with_name(a.video.stem + "_sheet.jpg")
        print(contact_sheet(a.video, out, every=a.every))
    elif a.cmd == "run":
        from .config import load_session
        from .session import analyse_session, rows
        from .pose import DEFAULT_MODEL
        from . import export
        for sf in a.session:
            t0 = time.time()
            sess = load_session(sf)
            print(f"{sess.name}  (method {METHOD_VERSION})")
            res = analyse_session(sess, a.cache, model=a.model or DEFAULT_MODEL, device=a.device)
            data = rows(sess, res)
            od = a.out / sf.stem
            export.write(od, sf, data)
            if a.plot:
                export.plot(od, data)
            for r_ in data["summary"]:
                if r_["view"].endswith("only") and "Corrected" not in r_["view"] and "no opposite" not in r_["view"] and "hidden" not in r_["view"]:
                    continue
                if r_["left"] is None:
                    print(f"  {r_['speed']:9s} {r_['metric'][:44]:44s} {r_['diff']:+5.1f}   ({r_['note']})")
                else:
                    print(f"  {r_['speed']:9s} {r_['metric'][:44]:44s} L {r_['left']:+6.1f}  R {r_['right']:+6.1f}  L-R {r_['diff']:+5.1f}")
            for t in data["timing"]:
                print(f"  {t['speed']:9s} stride {t['stride_ms']} ms, cadence {t['cadence']}, steps L/R {t['step_L_ms']}/{t['step_R_ms']} ms ({t['step_diff_pct']:+.1f}%)")
            print(f"  -> {od}/  ({time.time() - t0:.0f} s)")
    elif a.cmd == "frames":
        from .config import load_session
        from .report_frames import extract_frames, label_sheets, template
        sess = load_session(a.session)
        if not sess.report_pdfs:
            sys.exit("no [report_pdf] entries in the session file")
        for speed, pdf in sess.report_pdfs.items():
            od = a.out / a.session.stem / ("frames_" + speed.replace(" ", "").replace("/", ""))
            fr = extract_frames(pdf, od)
            sheets = label_sheets(fr, od, speed)
            csvp = od / "report_frames.csv"
            if not csvp.exists():
                template(csvp, sess.date, speed, pdf.name)
            print(f"{speed}: {len(sheets)} label sheets and template in {od}")
    elif a.cmd == "check-frames":
        from .report_frames import check
        probs = check(a.csv)
        print("OK" if not probs else "\n".join(probs))
        sys.exit(1 if probs else 0)


if __name__ == "__main__":
    main()
