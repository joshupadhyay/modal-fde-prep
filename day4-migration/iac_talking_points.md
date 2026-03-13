# IaC Talking Points

Based on microvm-exploration Pulumi project + general knowledge.

## Pulumi
- **Approach:** Imperative — real code (TypeScript, Python, Go)
- **State:** Pulumi Cloud or self-managed (S3)
- **DX:** Great for developers — familiar languages, IDE support, testing
- **Your experience:** Built SQS queue + EC2 instance (microvm-exploration repo)
- **Best for:**

## Terraform
- **Approach:** Declarative — HCL
- **State:** S3/Terraform Cloud
- **DX:** Largest ecosystem, industry standard, every provider has a Terraform provider
- **Best for:**

## CloudFormation
- **Approach:** Declarative — JSON/YAML
- **State:** AWS-managed (no state file needed)
- **DX:** Tightly coupled to AWS, verbose, but no external state management
- **Best for:**

## Trade-off Summary

| Dimension | Pulumi | Terraform | CloudFormation |
|-----------|--------|-----------|---------------|
| Language | Real code (TS/Py/Go) | HCL | JSON/YAML |
| State | Pulumi Cloud/S3 | S3/TF Cloud | AWS-managed |
| Multi-cloud | Yes | Yes (strongest) | No (AWS only) |
| Ecosystem | Growing | Largest | AWS only |
| DX for developers | Best | Good | Verbose |
| DX for ops teams | Learning curve | Industry standard | AWS-native |
| Drift detection | Yes | Yes | Yes (stack drift) |

## When asked in interview:
- "I've used Pulumi for infra-as-code — built AWS resources with TypeScript. Pulumi is great DX for developers because you use real programming languages. Terraform is the industry standard with the largest provider ecosystem. CloudFormation is AWS-native with no state management overhead. The choice depends on team composition — developer-heavy teams prefer Pulumi, ops-heavy teams prefer Terraform."
