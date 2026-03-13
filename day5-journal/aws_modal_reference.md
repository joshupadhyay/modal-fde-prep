# AWS ↔ Modal Reference Table

One sentence each: what it is, when to use it, how Modal replaces or complements it.

---

## Compute

**EC2 → Modal Functions**


**Lambda → Modal Functions**


**ECS/Fargate → Modal**


**EKS → Modal**


---

## Storage

**S3 → Modal Volumes (hot data) + S3 (cold storage)**


**EBS → Modal Volumes**


---

## ML

**SageMaker → Modal**


---

## Common Migration Paths

| From | To | Pain Point Solved |
|------|----|--------------------|
| K8s + GPU nodes → Modal | | Over-provisioning, cluster ops, GPU scheduling |
| SageMaker + Airflow → Modal | | Notebook latency, deployment friction |
| Custom orchestration → Modal Sandboxes | | Code complexity, scaling limits |
| Hosted LLM APIs → Modal + custom models | | Cost at scale, data privacy |
