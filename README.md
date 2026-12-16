# Multi-Agent E-commerce RAG

A cloud-deployed customer support prototype for NovaMart that coordinates specialist AI agents, retrieves policy knowledge in parallel, and maintains shared workflow state using Amazon Bedrock AgentCore and the Strands Agents SDK.

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![AWS Bedrock AgentCore](https://img.shields.io/badge/AWS-Bedrock%20AgentCore-232F3E)
![Strands Agents](https://img.shields.io/badge/Framework-Strands%20Agents-475569)
![Historical assessment](https://img.shields.io/badge/Assessment-120%2F120-238636)

**Developer:** [Meet Kamlesh Sisodiya](https://github.com/Meetsisodiya50)  
**Project status:** Completed and reviewed on 24 October 2026 (first submission).

![Architecture overview](diagrams/architecture-overview.png)

## Overview

E-commerce support requests often require multiple sources of information: order history, customer eligibility, return policies, shipping rules and warranty coverage. This project separates those responsibilities into specialist agents while retaining a single customer-facing response.

The orchestrator routes requests, coordinates shared state and delegates response generation to the CommunicationAgent. Three policy retrievers run concurrently to gather context from separate Bedrock Knowledge Bases.

## Key features

- Multi-agent orchestration using Strands Agents and Amazon Bedrock.
- Parallel retrieval across returns, shipping and warranty policies using `ThreadPoolExecutor`.
- DynamoDB-backed workflow state with version-based conditional writes.
- Order lookup, customer-tier lookup and a simulated return/refund workflow.
- Versioned Bedrock Guardrails and centralized foundation model configuration.
- AgentCore Runtime deployment and session-summary memory.
- CloudWatch logging and distributed X-Ray tracing.
- CloudFormation and CDK-backed deployment, test scripts and resource cleanup.

## Architecture

```mermaid
flowchart TD
    U[Customer request] --> O[OrchestratorAgent]
    O --> I[InventoryAgent]
    O --> P[PolicyAgent]
    O --> R[RefundAgent]
    O --> C[CommunicationAgent]
    P --> K1[Returns retriever]
    P --> K2[Shipping retriever]
    P --> K3[Warranty retriever]
    K1 --> B1[Returns Knowledge Base]
    K2 --> B2[Shipping Knowledge Base]
    K3 --> B3[Warranty Knowledge Base]
    O <--> D[(DynamoDB workflow state)]
    I <--> D
    P <--> D
    R <--> D
    C <--> D
    C --> A[Customer-facing response]
```

| Agent | Responsibility |
| --- | --- |
| OrchestratorAgent | Route requests and coordinate workflow state |
| InventoryAgent | Look up orders and customer information |
| PolicyAgent | Coordinate three concurrent policy retrievers and synthesize retrieved context |
| RefundAgent | Evaluate return eligibility and update simulated order records |
| CommunicationAgent | Compose the final customer-facing response |

### Agent configuration and tools

| Agent | Model | Temperature | Principal tools |
| --- | --- | ---: | --- |
| OrchestratorAgent | Claude Haiku 4.5 | 0.0 | `initialize_session`, `route_to_inventory_agent`, `route_to_policy_agent`, `route_to_refund_agent`, `route_to_communication_agent` |
| InventoryAgent | Claude Sonnet 4.5 | 0.1 | `check_order_status`, `get_customer_tier`, `list_customer_orders` |
| PolicyAgent | Claude Sonnet 4.5 | 0.2 | `search_all_policies` |
| RefundAgent | Claude Sonnet 4.5 | 0.1 | `get_inventory_context`, `initiate_refund` |
| CommunicationAgent | Claude Sonnet 4.5 | 0.3 | `get_full_workflow_context` |
| Three policy retrievers | Claude Sonnet 4.5 | 0.0 | Domain-specific Bedrock retrieval tools |

Policy knowledge bases use Amazon Titan Text Embeddings v2 and Amazon S3 Vectors. Model IDs are centralized in `config.py`.

![Agent roles and tools](diagrams/agents-and-tools-reference.png)

### Design and implementation

- **Orchestration:** each request initializes a session, invokes the relevant workers, and delegates the customer-facing reply to the CommunicationAgent. Routing behavior is defined through the orchestrator's tools and instructions.
- **Parallel RAG:** three domain-specific agents run concurrently in a `ThreadPoolExecutor(max_workers=3)`. The coordinator combines returned passages by policy domain and is instructed to ground answers in that context. A failed retriever produces an unavailable-policy message rather than silently inventing results.
- **Shared state:** DynamoDB stores a versioned workflow record per session. Conditional writes and up to three retries handle version conflicts. The order table uses a composite `customer_id` / `order_id` key.
- **Return flow:** the refund agent uses order facts and tier-based return-window instructions (30 days for Standard, 60 days for Premium). Its tool updates a mock order record and produces a return reference; it does not transfer funds.
- **Safety:** numbered Bedrock Guardrail versions provide configured content filters, PII handling and denied topics. The main agent graph attaches guardrails to its model configurations when the guardrail ID and version are available. Coverage of the nested retrievers is a separate hardening item.
- **Memory:** deployment provisions an AgentCore Memory resource with a session-summary strategy and seven-day event expiry; this is distinct from the DynamoDB workflow state.
- **Observability:** the tracing layer publishes request, worker and knowledge-base spans to X-Ray and writes logs to CloudWatch. The original assessment used full sampling for development.

## Technology stack

| Layer | Technology |
| --- | --- |
| Language | Python 3.12 |
| Agent framework | Strands Agents SDK |
| Model inference and safety | Amazon Bedrock, Bedrock Guardrails |
| Runtime and memory | Amazon Bedrock AgentCore |
| Retrieval | Bedrock Knowledge Bases, Amazon S3 Vectors, Titan Embeddings v2 |
| Application state | Amazon DynamoDB |
| Infrastructure | AWS CloudFormation, AWS CDK, AgentCore CLI |
| Observability | Amazon CloudWatch, AWS X-Ray |
| AWS integration | Boto3 |

## Example workflows

| Request | Expected route |
| --- | --- |
| `I want to return my order ORD-27176` | Orchestrator → Inventory → Refund → Communication |
| `What is the return policy for premium customers?` | Orchestrator → Policy → Parallel knowledge retrieval → Communication |
| `How much are 5 items at $29.99 with 10% off?` | Orchestrator → Communication |

![Example request flows](diagrams/request-flow-scenarios.png)

## Repository structure

```text
.
├── agentcore/                 # AgentCore runtime configuration and CDK infrastructure
├── diagrams/                  # Architecture and workflow illustrations
├── infrastructure/
│   ├── starter_stack.yaml     # Foundational AWS resources
│   ├── seed_data.py           # Mock customers, orders and policy documents
│   └── cleanup.py             # Resource cleanup
├── src/
│   ├── agent_orchestrator.py  # Agent graph, tools, state, deployment and runtime entry point
│   ├── agent_observability.py  # Logging and tracing helpers
│   ├── agent_utils.py         # Terminal output helpers
│   ├── agentcore_cli.py       # Deployment wrapper
│   ├── bedrock_kb_retrieval.py # Knowledge base retrieval helper
│   └── demo.py                # Demonstration script
├── tests/test_agent.py        # AWS-backed assessment suite
├── submission_files/         # Historical deployment and test evidence
├── config.py                 # Central configuration
├── .env.example              # Environment template
├── requirements.txt          # Python dependencies
├── uv.lock                   # Dependency lock artifact
├── .gitignore                # Local and generated file exclusions
└── LICENSE                   # License notice (see scope below)
```

## Setup and deployment

### Prerequisites

- Python 3.12, Node.js 20+, npm and uv.
- Configured AWS credentials with access to the required Bedrock, AgentCore, DynamoDB, S3, S3 Vectors, CloudFormation, IAM, CloudWatch and X-Ray services.
- Model access in the configured AWS region (original deployment: `us-east-1`).
- AWS CLI and permissions to create the foundation stack and bootstrap CDK.

Run all commands from the repository root. Use a dedicated AWS account or sandbox and verify your active AWS identity and region before provisioning resources. The dependency list uses minimum versions; the presence of `uv.lock` alone does not establish a fully pinned deployment.

Install dependencies in an isolated Python environment and install the original tested AgentCore CLI version:

```bash
python -m venv .venv
# Activate .venv using the command appropriate to your shell.
python -m pip install -r requirements.txt
npm install -g @aws/agentcore@0.30.0
agentcore --version
```

Create a local `.env` from `.env.example` (`Copy-Item .env.example .env` in PowerShell, or `cp .env.example .env` in a Unix shell). Do not commit the populated file or reuse historical cloud identifiers. The original resource prefix is retained for compatibility with the supplied configuration.

Deploy the foundation infrastructure if it is not already provisioned. The following example assumes the default project name and region; adjust these consistently for your environment.

```bash
aws cloudformation deploy --template-file infrastructure/starter_stack.yaml --stack-name udacity-agentcore --parameter-overrides ProjectName=udacity-agentcore --capabilities CAPABILITY_NAMED_IAM --region us-east-1
python config.py
python infrastructure/seed_data.py
```

Create three self-managed Bedrock Knowledge Bases using the provisioned policy document bucket and S3 Vectors bucket. Configure the following data prefixes and existing vector indexes, and synchronize each data source.

| Knowledge base | S3 prefix | Vector index |
| --- | --- | --- |
| Returns | `policies/returns/` | `returns-policy-index` |
| Shipping | `policies/shipping/` | `shipping-policy-index` |
| Warranty | `policies/warranty/` | `warranty-policy-index` |

Use `amazon.titan-embed-text-v2:0`, 1024 dimensions and the provisioned cosine-distance indexes with `AMAZON_BEDROCK_TEXT` as non-filterable metadata. Select the existing vector store rather than creating another. Enter the three resulting knowledge base IDs in your local `.env`.

### Environment configuration

| Variable | Purpose |
| --- | --- |
| `AWS_REGION` | AWS region; original deployment used `us-east-1` |
| `PROJECT_NAME` | CloudFormation export prefix; default `udacity-agentcore` |
| `RETURNS_KB_ID` | Returns knowledge base |
| `SHIPPING_KB_ID` | Shipping knowledge base |
| `WARRANTY_KB_ID` | Warranty knowledge base |
| `AGENTCORE_RUNTIME_ARN` | Runtime ARN returned after deployment |
| `GUARDRAIL_ID` | Guardrail identifier |
| `GUARDRAIL_VERSION` | Numbered guardrail version |

DynamoDB tables, buckets, IAM role and log group are discovered from CloudFormation exports by `config.py`.

```dotenv
RETURNS_KB_ID=
SHIPPING_KB_ID=
WARRANTY_KB_ID=
```

Validate the runtime configuration and deploy:

```bash
agentcore validate
python src/agent_orchestrator.py deploy
```

Save the returned runtime ARN, guardrail ID and numbered guardrail version in `.env`.

### Deployment pipeline

1. Build the five-agent graph.
2. Create the versioned Bedrock Guardrail.
3. Stage the Python code and deploy the HTTP runtime through AgentCore CLI and CDK (Python 3.12, arm64).
4. Provision AgentCore Memory.
5. Configure CloudWatch logging and X-Ray tracing, updating runtime configuration.
6. Attempt optional Gateway deployment only if separately deployed Lambda targets are configured.

The optional Gateway is not required for the validated core implementation; using its tools requires separate MCP client integration.

## Run and test

```bash
# Execute the example scenarios
python src/agent_orchestrator.py test

# Interactive support session
python src/agent_orchestrator.py chat

# Invoke the deployed runtime
python src/agent_orchestrator.py invoke "What is the return policy for premium customers?" CUST-002

# Run the full AWS-backed assessment
python tests/test_agent.py all
```

The assessment requires live AWS resources, permissions and model access. It is not an offline unit-test suite.

### Individual assessment checks

```bash
python tests/test_agent.py task2   # Agent graph and routing
python tests/test_agent.py task3   # Runtime and guardrails
python tests/test_agent.py task4   # Memory resource
python tests/test_agent.py task5   # Knowledge bases and retrieval
python tests/test_agent.py task6   # Observability
```

Use `agentcore status` and `agentcore logs` to inspect the deployed runtime. Run the live scenarios before viewing the X-Ray service map in the AWS CloudWatch console.

## Validation results

The completed capstone received **120/120 assessment points** and passed its first submission on **24 October 2026**. The reviewer confirmed the agent graph, parallel retrieval, shared workflow state, versioned guardrails, ready runtime deployment, session memory, three synchronized knowledge bases and connected distributed traces.

| Validation area | Original assessment result |
| --- | --- |
| Multi-agent graph and parallel policy retrieval | Passed |
| AgentCore Runtime and guardrails | Passed |
| Session memory and knowledge bases | Passed |
| CloudWatch and X-Ray observability | Passed |
| Modularity and role-specific model selection | Passed |

These results describe the original assessed implementation. They are not a claim that the latest Git commit has been redeployed or that current CI checks have passed.

The archived assessment log records **120/120 points (100%)**, and the supplied reviewer feedback confirms successful scenario transcripts, resource evidence and a connected trace map. This is an assessment score, not a count of 120 independent test cases.

Historical evidence is organized under `submission_files/`: assessment output (`all/`), runtime and guardrail evidence (`deploy/`), knowledge base evidence (`kb/`), scenario transcripts (`test/`) and service maps (`aws-xray/`). These artifacts require a redaction review before public display; no live cloud identifiers are reproduced here.

### Reproducibility status

| Check | Status |
| --- | --- |
| Original cloud deployment and assessment | Passed, as documented at submission |
| Current-commit cloud validation | Not independently rerun |
| Current-commit CI and offline regression checks | Not independently verified |
| Historical evidence redaction | Review required |

## Limitations and safety

- This is a cloud-tested portfolio prototype using mock customer and order data, not a production payment or refund system.
- Real deployments require authenticated customer identity, deterministic refund eligibility checks at the write boundary, idempotency, least-privilege access and additional failure-mode testing.
- The current policy aggregator groups passages by domain; cross-domain deduplication and global relevance ranking are not claimed.
- Nested retriever guardrail coverage and concurrent-session isolation should be verified before production use.
- Model responses and retrieval quality can vary; the historical assessment score is not a general accuracy metric.
- AWS usage may incur charges. A new deployment requires your own resources and configuration.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Missing CloudFormation exports | Confirm the AWS account, region, stack status and `PROJECT_NAME` with `python config.py`. |
| Knowledge base not configured | Check all three IDs in `.env` and confirm the data sources are synchronized. |
| Order lookup key mismatch | Supply both `customer_id` and `order_id`. |
| AgentCore CLI not found or wrong command | Confirm Node.js 20+, npm, `uv`, and the `@aws/agentcore` CLI are installed. Avoid a PATH conflict with the older Python starter toolkit. |
| Deployment or CDK bootstrap error | Inspect CLI logs, IAM permissions, CDK stack events and runtime status. |
| No X-Ray traces | Check tracing configuration, `xray:PutTraceSegments`, Transaction Search, region and the console time range. |
| Version conflict | Review `_update_workflow_state()` and the conditional-write retry path. |

## Cleanup

Inspect the proposed deletions before running the destructive cleanup command. Use only in a dedicated project environment.

```bash
python infrastructure/cleanup.py
python infrastructure/cleanup.py --yes
```

The cleanup can delete project knowledge bases, runtime, memory, guardrail, buckets, tables, roles and log groups. Recheck for remaining resources after asynchronous deletions. Use `--disable-transaction-search` only if you intend to disable that setting as well.

## Documentation and references

- [Strands Agents SDK](https://github.com/strands-agents/sdk-python)
- [Amazon Bedrock AgentCore](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/)
- [AgentCore CLI](https://github.com/aws/agentcore-cli)
- [Amazon Bedrock Knowledge Bases](https://docs.aws.amazon.com/bedrock/latest/userguide/knowledge-base.html)
- [Amazon Bedrock Guardrails](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails.html)
- [Amazon DynamoDB](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Introduction.html)
- [AWS X-Ray](https://docs.aws.amazon.com/xray/latest/devguide/aws-xray.html)

## Author and contributions

**Meet Kamlesh Sisodiya** — [GitHub](https://github.com/Meetsisodiya50)

My work on this project includes implementing the agent graph and tools, orchestrating parallel policy retrieval, managing shared workflow state, configuring guardrails and runtime deployment, provisioning memory and knowledge bases, and validating the end-to-end workflows with logging and distributed traces.

## Acknowledgments

Developed as part of the AWS AI & ML Scholars NovaMart capstone using the [Udacity-provided starter framework](https://github.com/udacity/cd14764-aws-agentic-c3-classroom). The supplied infrastructure, support utilities, diagrams and assessment materials remain attributable to their original rights holders. The original course instructions and reviewer assessment are separate from the portfolio documentation in this README.

## License

Copyright (c) 2026 Meet Kamlesh Sisodiya (Meet50), for original contributions owned by the developer.

The [MIT License](LICENSE) applies only to original contributions that the developer has the right to license under MIT. It does not grant MIT rights over supplied starter code, third-party libraries, course content or other upstream materials.

The original starter framework is subject to [Udacity's upstream license and terms](https://github.com/udacity/cd14764-aws-agentic-c3-classroom/blob/main/LICENSE.md), which reference CC BY-NC-ND 4.0 for covered educational materials. Any separate course authorization to share completed projects remains subject to its scope and conditions. Third-party dependencies retain their respective licenses. No broader redistribution or relicensing permission is implied.
