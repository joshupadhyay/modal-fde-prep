# K8s vs Modal — Side-by-Side DX Comparison

Deploying the-crunch API to both platforms, from real experience.

## Deployment Comparison

| Dimension | Kubernetes (minikube) | Modal |
|-----------|----------------------|-------|
| **Time to first deploy** | | |
| **Files needed** | deployment.yaml, service.yaml, Dockerfile (3+) | 1 Python file |
| **Concepts required** | Pods, Services, Deployments, Selectors, Labels, Namespaces | `@modal.function`, `@modal.web_endpoint` |
| **Lines of config** | | |
| **Cold start time** | | |
| **Debugging experience** | | |
| **Scaling** | Edit replicas in YAML, apply, wait | `concurrency_limit` in decorator |
| **GPU support** | NVIDIA device plugin, node selectors, resource quotas | `gpu="A100"` |

## Friction Points (K8s)

Log every issue you hit during the K8s deploy:

1.
2.
3.
4.
5.

## What K8s Does Better

Be honest — this makes the comparison credible in interviews:

-
-

## K8s GPU Scheduling Pain Points

Research: "kubernetes GPU scheduling challenges"

1. **NVIDIA device plugin:**
2. **Node selectors / resource quotas:**
3. **GPU sharing / fractional GPUs:**
4. **Scheduling fragmentation:**
5. **How Modal handles each:**
