from pathlib import Path
import sys
import shutil
import time

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.events import EventBus
from backend.orchestrator import Orchestrator
from backend.providers import ProviderGateway
from backend.sandbox import SandboxManager
from backend.storage import FileStorage


def main() -> None:
    root = ROOT / "runtime" / "smoke"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True, exist_ok=True)

    storage = FileStorage(root / "tasks", root / "runs", root / "intel")
    sandbox = SandboxManager(root / "workspaces")
    providers = ProviderGateway(
        providers=[
            {
                "id": "mock",
                "label": "Test Mock",
                "type": "mock",
                "model": "test-simulator",
                "envKey": None,
                "baseUrl": "",
                "apiKeyRequired": False,
            }
        ]
    )
    events = EventBus()
    orchestrator = Orchestrator(storage, providers, sandbox, events)

    storage.init()
    sandbox.init()

    intel = storage.list_intel_events()
    assert len(intel) >= 2

    task = storage.create_task(
        {
            "title": "Track agent framework updates",
            "goal": "Compare a new framework candidate against the current stack.",
            "riskLevel": "low",
            "preferredProvider": "mock",
        }
    )
    run = orchestrator.start_run(task["id"], "mock", "restricted")

    while True:
        latest = storage.get_run(run["id"])
        if latest and latest["status"] == "completed":
            assert latest["decision"] == "needs_human_review"
            assert len(latest["artifacts"]) == 2
            promoted = storage.create_task(
                {
                    "title": intel[0]["title"],
                    "goal": intel[0]["summary"],
                    "riskLevel": "low",
                    "preferredProvider": "mock",
                }
            )
            assert promoted["title"] == intel[0]["title"]
            print("Python backend smoke test passed.")
            return
        time.sleep(0.05)


if __name__ == "__main__":
    main()
