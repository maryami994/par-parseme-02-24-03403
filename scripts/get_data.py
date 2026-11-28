"""Download ONLY the par-parseme folder of the organizers' repo. Works on Windows, Mac and Linux.
Usage (from the repo root):  python scripts/get_data.py
Run it again on 10 Jan 2027 to get the blind test files."""
import os
import subprocess
import sys

URL = "https://gitlab.com/parseme/sharedtask-data.git"
DEST = os.path.join("data", "sharedtask-data")


def run(*cmd):
    print("$", " ".join(cmd))
    subprocess.run(cmd, check=True)


os.makedirs("data", exist_ok=True)
os.makedirs("results", exist_ok=True)
if not os.path.isdir(DEST):
    run("git", "clone", "--depth", "1", "--filter=blob:none", "--sparse", URL, DEST)
    run("git", "-C", DEST, "sparse-checkout", "set", "par-parseme")
else:
    run("git", "-C", DEST, "pull")

commit = subprocess.run(["git", "-C", DEST, "rev-parse", "HEAD"], capture_output=True,
                        text=True, check=True).stdout.strip()
with open(os.path.join("results", "data_commit.txt"), "w") as f:   # exact data version
    f.write(commit + "\n")
print("data commit:", commit)

folder = os.path.join(DEST, "par-parseme")
if not os.path.isdir(folder):
    sys.exit("Folder par-parseme not found. Open the GitLab link in a browser and check the real folder name.")
print(sorted(os.listdir(folder)))
