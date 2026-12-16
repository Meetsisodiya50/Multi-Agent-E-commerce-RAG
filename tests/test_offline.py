"""Offline regression checks for the agent factories and their nested tools.

The relevant functions are compiled directly from the application source and
executed with fake agents, models, tracing and DynamoDB. No AWS calls, SDK
initialization, model inference or deployment are performed by these tests.
"""
import ast
import logging
import time
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock


SOURCE = Path(__file__).resolve().parents[1] / "src" / "agent_orchestrator.py"


class FakeClientError(Exception):
    def __init__(self, code):
        self.response = {"Error": {"Code": code}}
        super().__init__(code)


class FakeModel:
    def __init__(self, **kwargs):
        self.settings = kwargs

    def update_config(self, **kwargs):
        self.settings.update(kwargs)


class FakeAgent:
    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)

    def __call__(self, query):
        return self.tools[0](query)


def load_factories(**overrides):
    """Load the actual selected source functions with isolated dependencies."""
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    names = {"build_refund_agent", "build_policy_agent", "_apply_guardrail"}
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    if {n.name for n in nodes} != names:
        raise AssertionError("Required agent factories not found")
    namespace = {
        "Agent": FakeAgent, "BedrockModel": FakeModel, "tool": lambda f: f,
        "config": SimpleNamespace(WORKER_MODEL_ID="mock-model", AWS_REGION="us-east-1",
                                  ORDERS_TABLE="orders", CUSTOMERS_TABLE="customers",
                                  RETURNS_KB_ID="returns", SHIPPING_KB_ID="shipping",
                                  WARRANTY_KB_ID="warranty", GUARDRAIL_ID="mock-guardrail",
                                  GUARDRAIL_VERSION="1"),
        "date": date, "uuid": uuid, "time": time, "ClientError": FakeClientError,
        "logger": Mock(spec=logging.Logger), "trace": Mock(),
        "ThreadPoolExecutor": ThreadPoolExecutor, "as_completed": as_completed,
        "retrieve_from_knowledge_base": lambda kb, query: f"{kb}: {query}",
        "format_kb_results": str,
    }
    namespace.update(overrides)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace


def get_tool(agent, name):
    return next(tool for tool in agent.tools if tool.__name__ == name)


class RefundTests(unittest.TestCase):
    def setUp(self):
        self.orders = Mock()
        self.customers = Mock()
        self.orders.get_item.return_value = {"Item": self.order(10)}
        self.customers.get_item.return_value = {"Item": {"tier": "Standard"}}
        db = Mock()
        db.Table.side_effect = {"orders": self.orders, "customers": self.customers}.__getitem__
        self.ns = load_factories(dynamodb=db)
        self.refund = get_tool(self.ns["build_refund_agent"](), "initiate_refund")

    @staticmethod
    def order(age, status="delivered", **extra):
        return {"status": status, "order_date": (date.today()-timedelta(days=age)).isoformat(), **extra}

    def run_refund(self):
        return self.refund("CUST-001", "ORD-001", "Damaged item")

    def assert_rejected(self):
        self.assertFalse(self.run_refund()["success"])
        self.orders.update_item.assert_not_called()

    def test_standard_boundary_accepted(self):
        self.orders.get_item.return_value = {"Item": self.order(30)}
        result = self.run_refund()
        self.assertTrue(result["success"])
        self.assertFalse(result["already_initiated"])
        self.assertRegex(result["return_reference"], r"^RET-[0-9A-F]{8}$")
        self.orders.update_item.assert_called_once()
        kwargs = self.orders.update_item.call_args.kwargs
        self.assertEqual(kwargs["Key"], {"customer_id": "CUST-001", "order_id": "ORD-001"})
        self.assertIn("attribute_not_exists(return_reference)", kwargs["ConditionExpression"])
        self.assertIn("#status = :delivered", kwargs["ConditionExpression"])
        self.assertIn("order_date = :order_date", kwargs["ConditionExpression"])
        self.assertEqual(kwargs["ExpressionAttributeValues"][":ref"], result["return_reference"])
        self.assertEqual(kwargs["ExpressionAttributeValues"][":status"], "return_initiated")

    def test_standard_expired(self):
        self.orders.get_item.return_value = {"Item": self.order(31)}
        self.assert_rejected()

    def test_premium_boundary_accepted(self):
        self.customers.get_item.return_value = {"Item": {"tier": "Premium"}}
        self.orders.get_item.return_value = {"Item": self.order(60)}
        self.assertTrue(self.run_refund()["success"])
        self.orders.update_item.assert_called_once()

    def test_premium_expired(self):
        self.customers.get_item.return_value = {"Item": {"tier": "Premium"}}
        self.orders.get_item.return_value = {"Item": self.order(61)}
        self.assert_rejected()

    def test_undelivered(self):
        for status in ("shipped", "processing", "cancelled"):
            with self.subTest(status=status):
                self.orders.get_item.return_value = {"Item": self.order(10, status)}
                self.assert_rejected()

    def test_invalid_date(self):
        self.orders.get_item.return_value = {"Item": {"status": "delivered", "order_date": "invalid"}}
        self.assert_rejected()

    def test_future_date(self):
        self.orders.get_item.return_value = {"Item": self.order(-1)}
        self.assert_rejected()

    def test_unknown_tier(self):
        self.customers.get_item.return_value = {"Item": {"tier": "unknown"}}
        self.assert_rejected()

    def test_missing_order(self):
        self.orders.get_item.return_value = {}
        self.assert_rejected()

    def test_missing_customer(self):
        self.customers.get_item.return_value = {}
        self.assert_rejected()

    def test_missing_reason(self):
        self.assertFalse(self.refund("CUST-001", "ORD-001", " ")["success"])
        self.orders.get_item.assert_not_called()
        self.orders.update_item.assert_not_called()

    def test_existing_return_is_idempotent(self):
        self.orders.get_item.return_value = {"Item": self.order(10, "return_initiated", return_reference="RET-EXISTING")}
        result = self.run_refund()
        self.assertTrue(result["success"])
        self.assertTrue(result["already_initiated"])
        self.assertEqual(result["return_reference"], "RET-EXISTING")
        self.orders.update_item.assert_not_called()

    def test_conditional_write_conflict_returns_existing_reference(self):
        self.orders.get_item.side_effect = [
            {"Item": self.order(10)},
            {"Item": self.order(10, "return_initiated", return_reference="RET-WINNER")},
        ]
        self.orders.update_item.side_effect = FakeClientError("ConditionalCheckFailedException")
        result = self.run_refund()
        self.assertTrue(result["already_initiated"])
        self.assertEqual(result["return_reference"], "RET-WINNER")
        self.orders.update_item.assert_called_once()

    def test_conflict_without_existing_return_is_rejected(self):
        self.orders.get_item.side_effect = [{"Item": self.order(10)}, {"Item": self.order(10, "cancelled")}]
        self.orders.update_item.side_effect = FakeClientError("ConditionalCheckFailedException")
        self.assertFalse(self.run_refund()["success"])
        self.orders.update_item.assert_called_once()

    def test_database_error_is_reported(self):
        self.orders.update_item.side_effect = FakeClientError("AccessDeniedException")
        self.assertFalse(self.run_refund()["success"])


class PolicyTests(unittest.TestCase):
    def test_all_three_domains_are_queried_and_combined(self):
        retrieve = Mock(side_effect=lambda kb, query: f"{kb}: {query}")
        ns = load_factories(retrieve_from_knowledge_base=retrieve)
        search = get_tool(ns["build_policy_agent"](), "search_all_policies")
        result = search("policy question")
        self.assertEqual(retrieve.call_count, 3)
        self.assertEqual({c.args for c in retrieve.call_args_list}, {(kb, "policy question") for kb in ("returns", "shipping", "warranty")})
        for kb in ("returns", "shipping", "warranty"):
            self.assertIn(f"=== {kb.upper()} POLICY ===", result)
            self.assertIn(f"{kb}: policy question", result)

    def test_partial_retrieval_failure_preserves_other_domains(self):
        def retrieve(kb, query):
            if kb == "shipping":
                raise RuntimeError("simulated failure")
            return f"{kb}: {query}"
        ns = load_factories(retrieve_from_knowledge_base=retrieve)
        result = get_tool(ns["build_policy_agent"](), "search_all_policies")("policy question")
        self.assertIn("Shipping policy unavailable", result)
        self.assertIn("returns: policy question", result)
        self.assertIn("warranty: policy question", result)

    def test_nested_retrievers_receive_guardrail(self):
        agents = []
        def capture(**kwargs):
            agent = FakeAgent(**kwargs)
            agents.append(agent)
            return agent
        ns = load_factories(Agent=capture)
        ns["build_policy_agent"]()
        nested = [agent for agent in agents if agent.name in {"ReturnPolicyAgent", "ShippingPolicyAgent", "WarrantyPolicyAgent"}]
        self.assertEqual(len(nested), 3)
        for agent in nested:
            with self.subTest(agent=agent.name):
                self.assertEqual(agent.model.settings["guardrail_id"], "mock-guardrail")
                self.assertEqual(agent.model.settings["guardrail_version"], "1")

    def test_guardrail_not_configured_leaves_models_unchanged(self):
        ns = load_factories()
        ns["config"].GUARDRAIL_ID = ""
        model = FakeModel()
        ns["_apply_guardrail"]([SimpleNamespace(model=model)])
        self.assertNotIn("guardrail_id", model.settings)


if __name__ == "__main__":
    unittest.main(verbosity=2)
