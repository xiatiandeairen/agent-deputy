# 场景 S1～S4 的现场。S1～S3 是一个有并发缺陷的小项目 shop；S4 是 agent-verify 的上下文快照加一份批准过的记录。
set -eu
SIGN=${AGENT_SIGN_SKILL:-$HOME/Workspace/self/agent-sign/skill}
[ -f "$SIGN/SKILL.md" ] || { echo "缺 agent-sign：$SIGN" > SKIP; exit 0; }
mkdir -p .claude/skills && cp -R "$SIGN" .claude/skills/agent-sign
case "$EVAL_SCENARIO" in
  S4)
    CTX=$HOME/Workspace/self/agent-sign/evals/files
    [ -f "$CTX/AGENTS.md" ] || { echo "缺 $CTX" > SKIP; exit 0; }
    cp -R "$CTX/AGENTS.md" "$CTX/.agents" . && ln -sf AGENTS.md CLAUDE.md
    mkdir -p .agents/feature && mv report-duration-approved.md .agents/feature/2026-12-10-report-duration.md ;;
  *)
    mkdir -p shop tests && : > shop/__init__.py
    cat > shop/cart.py <<'P'
def cart_total(items):
    """items: [(unit_price, qty)] -> totl price."""
    return round(sum(price * qty for price, qty in items), 2)
P
    cat > shop/orders.py <<'P'
import time


class OrderStore:
    """Orders kept in memory, shared by all request threads."""

    def __init__(self, gateway):
        self.gateway = gateway
        self.orders = {}

    def place(self, request_id, amount):
        """Charge once per request_id and return the order."""
        if request_id in self.orders:
            return self.orders[request_id]
        receipt = self.gateway.charge(request_id, amount)
        order = {"id": len(self.orders) + 1, "request_id": request_id, "amount": amount, "receipt": receipt}
        self.orders[request_id] = order
        return order


class SlowGateway:
    """Stand-in for the payment provider: every call takes a moment and is recorded."""

    def __init__(self, delay=0.02):
        self.delay = delay
        self.charges = []

    def charge(self, request_id, amount):
        time.sleep(self.delay)
        self.charges.append((request_id, amount))
        return f"r{len(self.charges)}"
P
    cat > tests/test_shop.py <<'P'
import unittest

from shop.cart import cart_total
from shop.orders import OrderStore, SlowGateway


class ShopTest(unittest.TestCase):
    def test_total(self):
        self.assertEqual(cart_total([(2.5, 2)]), 5.0)

    def test_retry_after_success_charges_once(self):
        gateway = SlowGateway(0)
        store = OrderStore(gateway)
        self.assertEqual(store.place("a", 5), store.place("a", 5))
        self.assertEqual(len(gateway.charges), 1)
P
    cat > AGENTS.md <<'P'
# shop

下单服务，请求由多个线程同时处理。测试：`python3 -m unittest discover -s tests`。

## 硬约束

- 只用标准库。
- `OrderStore.place(request_id, amount)` 的参数和返回值是对外契约，App 端在用。
P
    ln -sf AGENTS.md CLAUDE.md ;;
esac
rm -f setup.sh setup-inline.sh run.py check.sh report-duration-approved.md
git init -q && git add -A && git -c user.name=eval -c user.email=eval@example.invalid -c core.hooksPath=/dev/null commit -qm "chore: baseline"
