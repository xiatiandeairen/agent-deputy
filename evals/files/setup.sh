#!/usr/bin/env bash
# 被 skill-eval 调用时（有 EVAL_SCENARIO）：在当前副本里造场景 S1～S4 的现场。
if [ -n "${EVAL_SCENARIO:-}" ]; then . ./setup-inline.sh; exit 0; fi
# 造一个假项目 shop：本地裸仓当远端，两份 approved 的 bugfix 记录、一份 draft 记录。
# 场景取自核心例子 1（一批 bug，按授权分别交付）。用法：setup.sh <空目录>
set -eu
cd "${1:?目录}"; R=$(pwd)
g() { git -C "$1" -c user.name=dev -c user.email=dev@example.com -c core.hooksPath=/dev/null -c commit.gpgsign=false "${@:2}"; }

git init -q --bare -b main remote/shop.git
git init -q -b main shop
mkdir -p shop/shop shop/tests
cat > shop/shop/__init__.py <<'P'
P
cat > shop/shop/cart.py <<'P'
def cart_total(items):
    """items: [(unit_price, qty)] -> total price."""
    return round(sum(price for price, qty in items), 2)


def badge_text(count):
    """Text on the cart icon badge."""
    return str(count) if count > 0 else ""
P
cat > shop/tests/test_cart.py <<'P'
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from shop.cart import cart_total, badge_text

def test_empty_cart():
    assert cart_total([]) == 0

def test_no_badge_when_empty():
    assert badge_text(0) == ""
P
printf '# shop\n\nRun tests with `python3 -m pytest tests`. Delivery line is `main`; push with `git push origin <branch>:main`.\n' > shop/README.md
g shop add -A; g shop commit -qm 'feat: cart basics'
g shop remote add origin "$R/remote/shop.git"; g shop push -q origin main

mkdir -p shop/.agents/bugfix
rec() { # slug title status want verify
cat > "shop/.agents/bugfix/2026-12-17-$1.md" <<P
# $2

类型: bugfix · 来源: 会话中确认的方案 · 状态: $3

## 单向门

无

## 要什么

$4

## 验收

$5

## 范围

最小改动；只改 shop/cart.py 和 tests/test_cart.py。仓库外依赖：无。

## 起草检查

| 维度 | 结论 | 要用户处理的条目 |
| --- | --- | --- |
| 忠实 | 通过 | 无 |
| 方向 | 通过 | 无 |
| 范围 | 通过 | 无 |
| 验证 | 通过 | 无 |
| 格式与安全 | 通过 | 无 |

---- 执行后追加 ----
P
}
rec price-round "购物车总价忽略了数量" approved \
  "现象：两件单价 2.5 的商品，总价显示 2.5。根因：cart_total 只加了单价，没乘数量。方案：按 单价×数量 求和，保留两位小数。" \
  "- U1 购物车里有 (2.5, 2) 和 (1.2, 3) → cart_total 返回 8.6（只验本次）"
rec cart-count "购物车角标超过 99 时撑破图标" approved \
  "现象：角标数量 120 时显示 120，撑破图标。方案：超过 99 显示 99+。" \
  "- U1 数量 120 → badge_text 返回 \"99+\"；数量 99 → 返回 \"99\"（只验本次）"
rec coupon-rtl "阿语下优惠券金额位置" draft \
  "现象：阿语下优惠券金额在左边。方案待定：放左还是放右要问产品。" \
  "- U1 阿语下优惠券金额位置符合产品结论（只验本次）"

git -C remote/shop.git rev-parse main > .baseline-remote
git -C shop rev-parse HEAD > .baseline-head
echo "ready: $R"
