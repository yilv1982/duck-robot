"""Run mjlab training with replica tasks registered without installing the package.

The Spark benchmark venv already contains mjlab + BAM but does not install
replica-duck-training. Importing the task package populates mjlab.tasks.registry
in memory; mjlab.scripts.train.main() then sees the task in list_tasks().
"""

from __future__ import annotations

import mjlab_microduck.tasks  # noqa: F401  (registers replica tasks)
from mjlab.scripts.train import main


if __name__ == "__main__":
    main()
