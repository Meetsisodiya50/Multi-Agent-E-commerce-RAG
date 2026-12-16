# Deployment and Validation Evidence

This directory documents the completed NovaMart multi-agent customer support system built with Amazon Bedrock AgentCore. It contains historical assessment output, deployment screenshots, knowledge base configuration and end-to-end traces.

## Validation summary

| Metric | Result at submission |
|---|---|
| Submission date | 24 October 2026 |
| Assessment | Passed on first attempt |
| Assessment score | 120/120 points (Tasks 2–6) |
| AgentCore Runtime | Ready |
| Knowledge bases | Three configured and synced |
| End-to-end scenarios | Three documented |
| Observability | CloudWatch logging and X-Ray traces |

The assessment reviewer confirmed the worker tools, parallel policy retrieval, versioned workflow state, final response delegation to CommunicationAgent, guardrails, runtime deployment, memory, knowledge bases and distributed tracing.

## Evidence index

| Evidence | Description |
|---|---|
| [Assessment screenshot](all/all.png) · [Assessment log](all/all_tests.txt) | Full assessment output with the original 120/120 score. |
| [Runtime deployment](deploy/agentcore_deployment.png) | AgentCore Runtime deployment status at submission. |
| [Guardrail configuration](deploy/guardrail.png) · [Version 1](deploy/guardrail_version_1.png) | Bedrock Guardrail and its numbered version. |
| [Deployment configuration log](deploy/config.txt) | Historical output of `python config.py`, with account-specific identifiers redacted. |
| [Knowledge base overview](kb/kb_overview.png) | Overview of the three policy knowledge bases. |
| [Returns KB](kb/returns_policy_kb.png) · [Vector store](kb/returns_kb.png) | Returns policy knowledge base and vector store configuration. |
| [Shipping KB](kb/shipping_policy_kb.png) · [Vector store](kb/shipping_kb.png) | Shipping policy knowledge base and vector store configuration. |
| [Warranty KB](kb/warranty_policy_kb.png) · [Vector store](kb/warranty_kb.png) | Warranty policy knowledge base and vector store configuration. |
| [End-to-end scenario log](test/running_test.txt) | Historical scenario execution output. |
| [X-Ray service list](aws-xray/aws-xray-service-list.png) · [Service map](aws-xray/aws-xray-service-map.png) | Distributed tracing evidence across agents and knowledge base calls. |

## End-to-end scenarios

| Scenario | Routing | Evidence |
|---|---|---|
| Order return request | Orchestrator → Inventory → Refund → Communication | [Output](test/test1.png) · [Trace](test/test1_trace.png) |
| Policy question | Orchestrator → Policy (parallel retrievers) → Communication | [Output](test/test2.png) · [Trace](test/test2_trace.png) |
| Price calculation | Orchestrator → Communication | [Output](test/test3.png) · [Trace](test/test3_trace.png) |

## Reproducing validation

Follow the [main project README](../README.md) to provision AWS resources and configure the local environment using [`.env.example`](../.env.example). Use your own AWS account and resource identifiers.

```bash
python config.py
python tests/test_agent.py all
python src/agent_orchestrator.py test
```

The cloud-dependent checks require a configured AWS environment, deployed runtime and synced knowledge bases. Running them may incur AWS charges.

## Evidence integrity and security

- The 120/120 score and deployment evidence refer to the original reviewed submission, not a fresh validation of the current GitHub revision.
- Text logs have been redacted to remove unnecessary deployment-specific identifiers while retaining the historical results. Redaction does not constitute a new test run.
- Screenshots are historical evidence, not a claim that the resources are currently running.
- Populated environment files are not distributed here. Use the environment template and keep local credentials and deployment settings private.
- Future validation runs should be archived with the commit SHA and workflow run ID so the evidence can be traced to the exact code version.

For implementation, attribution and licensing information, see the [project README](../README.md) and [LICENSE](../LICENSE).
