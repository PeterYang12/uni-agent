"""Kill the E2B sandboxes that earlier training jobs left behind; run it before submitting a new job.

A job that dies without stopping its sandboxes leaves them running until runtime_timeout, after which the lifecycle
in the task config pauses them instead of killing them, so they pile up on the E2B host. While no Ray job is active,
every sandbox tagged with the task config's metadata owner=uni-agent-train is a leftover.

Needs E2B_API_KEY, E2B_API_URL and E2B_SANDBOX_URL exported, and Ray running on this node.
"""

from e2b import Sandbox, SandboxQuery, SandboxState
from ray.job_submission import JobStatus, JobSubmissionClient

active = [
    job.submission_id
    for job in JobSubmissionClient("http://127.0.0.1:8265").list_jobs()
    if job.status in (JobStatus.PENDING, JobStatus.RUNNING)
]
if active:
    print(f"E2B cleanup skipped, Ray jobs still active: {active}")
    raise SystemExit(0)

query = SandboxQuery(metadata={"owner": "uni-agent-train"}, state=[SandboxState.RUNNING, SandboxState.PAUSED])
paginator = Sandbox.list(query=query)
leftovers = list(paginator.next_items())
while paginator.has_next:
    leftovers += paginator.next_items()

for info in leftovers:
    Sandbox.kill(info.sandbox_id)
print(f"E2B cleanup: killed {len(leftovers)} leftover training sandboxes")
