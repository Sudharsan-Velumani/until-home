"""Wraps local PetFinder scripts into a Kaggle notebook: write each file, then run one command.

usage: build_nb.py <slug> <gpu 0|1> "<command>" <file> [<file> ...]
The command runs from /kaggle/working with python; stdout is kept in the notebook log.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("NB_ROOT", os.path.dirname(HERE))          # where the listed files live
OUTDIR = os.environ.get("NB_OUT", HERE)                              # where the notebook folder is written
slug, gpu, command, files = sys.argv[1], sys.argv[2] == "1", sys.argv[3], sys.argv[4:]


def cell(text):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": text.splitlines(keepends=True)}


cells = [cell(f"%%writefile {os.path.basename(f)}\n" + open(os.path.join(ROOT, f), encoding="utf-8").read())
         for f in files]
# Stream the script's output into the notebook log (a plain subprocess.run writes to the kernel's own
# stdout, which the saved notebook log does not capture) and keep a copy in run.log.
cells.append(cell("import subprocess, sys, shlex\n"
                  f"cmd = [sys.executable, '-u'] + shlex.split({command!r})\n"
                  "p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)\n"
                  "with open('run.log', 'w') as log:\n"
                  "    for line in p.stdout:\n"
                  "        print(line, end='', flush=True)\n"
                  "        log.write(line)\n"
                  "if p.wait():\n"
                  "    raise SystemExit(f'script failed with exit code {p.returncode}')\n"))
nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}},
      "nbformat": 4, "nbformat_minor": 5}
out = os.path.join(OUTDIR, slug)
os.makedirs(out, exist_ok=True)
json.dump(nb, open(os.path.join(out, slug + ".ipynb"), "w", encoding="utf-8"))
json.dump({"id": f"sudharsanvelumani/{slug}", "title": slug, "code_file": slug + ".ipynb", "language": "python",
           "kernel_type": "notebook", "is_private": True, "enable_gpu": gpu, "enable_internet": os.environ.get("NB_INTERNET", "1") == "1",
           "dataset_sources": [], "competition_sources": [os.environ.get("NB_COMPETITION", "petfinder-ai-fur-good")],
           "kernel_sources": [k for k in os.environ.get("KERNEL_SOURCES", "").split(",") if k],
           "model_sources": []}, open(os.path.join(out, "kernel-metadata.json"), "w"), indent=2)
print("built", out)
