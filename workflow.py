"""PJ13: bounded local inference and independent C++ verification."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parent
TASK = """Read this fictional spec. Convert both times to timer ticks.
Return ONLY a JSON object with two integer keys program_ticks and erase_ticks.
""" + (ROOT / "spec.txt").read_text(encoding="utf8")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def propose(mode, model, feedback):
    if mode != "local":
        # Recorded examples: the first retry scenario rounds down.
        valid = mode == "pass" or (mode == "retry" and feedback)
        return json.dumps(dict(program_ticks=63 if valid else 62,
                               erase_ticks=201 if valid else 200))
    prompt = TASK
    if feedback:
        prompt += "\nCorrect your previous proposal using this evidence:\n" + feedback
    body = dict(model=model, temperature=0,
                messages=[dict(role="user", content=prompt)])
    request = urllib.request.Request("http://127.0.0.1:11434/v1/chat/completions",
                                     json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with client.open(request, timeout=60) as response:
        return json.load(response)["choices"][0]["message"]["content"]


def validate(raw):
    values = json.loads(raw)
    if type(values) is not dict or set(values) != {"program_ticks", "erase_ticks"}:
        raise ValueError("Expected exactly program_ticks and erase_ticks")
    if any(type(v) is not int or not 1 <= v <= 65535 for v in values.values()):
        raise ValueError("Expected integers in 1..65535")
    return values


def verify(values, folder):
    header = (f"constexpr unsigned short PROGRAM = {values['program_ticks']};\n"
              f"constexpr unsigned short ERASE = {values['erase_ticks']};\n")
    (folder / "candidate.h").write_text(header, encoding="ascii")
    exe = folder / "timer"
    shutil.copyfile(ROOT / "timer.cpp", folder / "timer.cpp")
    subprocess.run(["g++", "-std=c++17", "timer.cpp", "-o", "timer"],
                   cwd=folder, check=True, timeout=30, capture_output=True)
    result = subprocess.run([str(exe)], cwd=folder, timeout=5,
                            capture_output=True, text=True)
    if result.returncode not in (0, 1):
        result.check_returncode()
    return result.returncode == 0, result.stdout


def run(mode, model="", once=False, dest=None):
    dest = dest or ROOT / "runs"
    dest.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=dest.resolve(), prefix=mode+"-"))
    report = dict(mode=mode, model=model, status="HOLD", attempts=[])
    feedback = ""
    for number in range(1, 2 if once else 4):
        step = dict(attempt=number, stage="proposal")
        report["attempts"].append(step)
        try:
            raw = propose(mode, model, feedback)
            step.update(raw=raw, stage="validation")
            values = validate(raw)
            step.update(values=values, stage="build_and_test")
            with tempfile.TemporaryDirectory() as temp:
                folder = Path(temp)
                passed, log = verify(values, folder)
                step.update(passed=passed, log=log)
                if passed:
                    shutil.copyfile(folder / "candidate.h", out / "candidate.h")
                    report["status"] = "READY_FOR_REVIEW"
                    break
                feedback = raw + "\n" + log
        except (ValueError, OSError, KeyError, TypeError, IndexError,
                subprocess.SubprocessError) as error:
            step["error"] = str(error)
            if isinstance(error, subprocess.CalledProcessError):
                step["stderr"] = str(error.stderr)[:1000]
            break
    (out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    return report, out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["pass", "retry", "fail", "local"], default="retry")
    p.add_argument("--model", default="")
    p.add_argument("--once", action="store_true")
    p.add_argument("--prompt", action="store_true")
    args = p.parse_args()
    if args.prompt:
        print(TASK)
        raise SystemExit(0)
    if args.mode == "local" and not args.model:
        p.error("--mode local requires --model")
    report, path = run(args.mode, args.model, args.once)
    for step in report["attempts"]:
        print("#", step["attempt"], step.get("raw", ""), step.get("log", ""), step.get("error", ""))
    print(report["status"], path)
    raise SystemExit(0 if report["status"] == "READY_FOR_REVIEW" else 1)
