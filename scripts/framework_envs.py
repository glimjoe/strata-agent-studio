"""Install optional SDKs with their own dependency sets."""

import argparse
import subprocess
import venv
from pathlib import Path

PACKAGES = {
    "agentscope": ["agentscope==1.0.10", "mcp>=1.12,<2", "tqdm>=4,<5"],
    "camel": ["camel-ai==0.2.90", "mcp>=1.12,<2"],
}
if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("frameworks", choices=list(PACKAGES) + ["all"], nargs="+")
    args = p.parse_args()
    for name in PACKAGES if "all" in args.frameworks else args.frameworks:
        dest = Path(__file__).resolve().parents[1] / ".strata-envs" / name
        venv.EnvBuilder(with_pip=True).create(dest)
        subprocess.run(
            [str(dest / "bin/python"), "-m", "pip", "install", *PACKAGES[name]],
            check=True,
        )
