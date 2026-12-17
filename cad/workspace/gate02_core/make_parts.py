"""Rebuild from equations, validate STEP checksums, optionally import single solids into SW."""
import argparse
import hashlib
import json
import math
import site
import subprocess
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parent
MASTER = ROOT.parent / "cinnamoroll_sw_equations.txt"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(directory):
    data = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if sha(MASTER) != data["input_sha256"] or sha(ROOT / "build.cjs") != data["generator_sha256"]:
        raise ValueError("Stale STEP set, use --rebuild with a NEW directory")
    if data["units"] != "mm" or data["neutral_clashes_mm3"]:
        raise ValueError("Invalid units or neutral collision")
    records = data["records"]
    names = [item["file"] for item in records]
    if len(set(names)) != 27 or len(names) != 27 or names[-1] != "00_NEUTRAL.step":
        raise ValueError("Incomplete R1 output")
    for rec in records:
        filename = rec["file"]
        file = directory / filename
        if file.name != filename or file.suffix != ".step" or sha(file) != rec["sha256"]:
            raise ValueError("Bad path or checksum: " + filename)
        count = 26 if rec["role"] == "layout" else 1
        after = rec["readback"]
        if rec["solids"] != count or after["solids"] != count:
            raise ValueError("Body count: " + filename)
        if not (0 < rec["volume_mm3"] and abs(after["volume_mm3"]/rec["volume_mm3"]-1) < .001):
            raise ValueError("Volume: " + filename)
        if not file.read_bytes().rstrip().endswith(b"END-ISO-10303-21;"):
            raise ValueError("Truncated exchange file: " + filename)
    print("Verified hashes and recorded kernel readback:", len(records), "STEP")
    return records[:-1]


def load_com():
    site.addsitedir(str(ROOT / "com_runtime"))
    import pythoncom
    import win32com.client as client
    return pythoncom, client


def save_parts(directory, records, out):
    pc, client = load_com()
    pc.CoInitialize()
    try:
        # Use late binding to preserve explicit VT_BYREF status arguments.
        active = pc.GetActiveObject("SldWorks.Application").QueryInterface(pc.IID_IDispatch)
        app = client.dynamic.Dispatch(active)
        app._FlagAsMethod("RevisionNumber", "GetDocumentCount")
        version = app.RevisionNumber()
        if not str(version).startswith("34."):
            raise RuntimeError("Expected SOLIDWORKS 2026, got "+str(version))
        if app.GetDocumentCount() != 0:
            raise RuntimeError("Use an empty session so no existing documents are affected.")
        out.mkdir(exist_ok=False)
        def status():
            return client.VARIANT(pc.VT_BYREF | pc.VT_I4, 0)
        null = client.VARIANT(pc.VT_DISPATCH, None)
        with (out/"import.jsonl").open("x", encoding="utf-8") as log:
            for rec in records:
                src = directory / rec["file"]
                dst = out / (src.stem + ".SLDPRT")
                if dst.exists() or app.GetDocumentCount() != 0:
                    raise RuntimeError("Output/session changed, stopping before "+src.name)
                opts = app.GetImportFileData(str(src))
                if opts is None:
                    raise RuntimeError("No STEP import data. Check the STEP translator.")
                opts.MapConfigurationData = False
                err, warn = status(), status()
                doc = app.LoadFile4(str(src), "r", opts, err)
                if doc is None or err.value:
                    raise RuntimeError(f"LoadFile4 {src}: {err.value}")
                doc._FlagAsMethod("GetType", "GetTitle")
                if doc.GetType() != 1:
                    raise RuntimeError("Expected a part: "+src.name)
                if not doc.ForceRebuild3(False):
                    raise RuntimeError("Rebuild failed: "+src.name)
                solids = doc.GetBodies2(0, False) or ()
                if len(solids) != 1 or doc.GetBodies2(1, False):
                    raise RuntimeError("Expected one solid and no sheet bodies: "+src.name)
                # IBody2.GetMassProperties: index 3 is volume in cubic metres.
                vol = abs(float(solids[0].GetMassProperties(1.0)[3])) * 1e9
                if not math.isclose(vol, rec["volume_mm3"], rel_tol=.002):
                    raise RuntimeError(f"Unit or geometry mismatch {src.name}: {vol} mm3")
                doc.ClearSelection2(True)
                ok = doc.Extension.SaveAs(str(dst), 0, 1, null, err, warn)
                if not ok or err.value or not dst.exists() or not dst.stat().st_size:
                    raise RuntimeError(f"SaveAs {dst}: {err.value}, warnings={warn.value}")
                row = dict(file=dst.name, sha256=sha(dst), source=rec["sha256"],
                           volume_mm3=vol, revision=version, warnings=warn.value)
                print(json.dumps(row), file=log, flush=True)
                print(dst.name, "warnings:", warn.value)
                app.CloseDoc(doc.GetTitle())
    finally:
        pc.CoUninitialize()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--step", type=Path, default=ROOT/"step")
    parser.add_argument("--rebuild", action="store_true", help="create a fresh STEP set from the master")
    parser.add_argument("--check-com", action="store_true", help="check imports only, no desktop interaction")
    parser.add_argument("--sw", action="store_true", help="use an empty running SOLIDWORKS 2026 session")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    directory = args.step.resolve()
    if args.rebuild:
        if directory.exists():
            parser.error("--rebuild needs --step NEW_FOLDER")
        subprocess.run(["node", str(ROOT/"build.cjs"), str(directory)], check=True, cwd=ROOT)
    records = check(directory)
    if args.check_com:
        load_com()
        print("pywin32 import OK, desktop not tested")
    if args.sw:
        out = args.output or ROOT / ("SW_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
        save_parts(directory, records, out.resolve())


if __name__ == "__main__":
    main()
