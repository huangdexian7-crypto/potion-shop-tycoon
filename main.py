#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
药水店大亨 · Potion Shop Tycoon（命令行版）

进货 -> 炼药 -> 定价 -> 开店营业 -> 升级，循环经营。
用法：
    python3 main.py              交互游玩
    python3 main.py --demo       自动演示一局（默认 10 天）
    python3 main.py --demo --days 30 --seed 42
零依赖，Python 3.8+。
"""
import argparse
import random
import sys

# ---------------------------------------------------------------- 数据定义
INGREDIENTS = {
    "herb":    {"name": "月光草", "emoji": "🌿", "base": 6},
    "bottle":  {"name": "水晶瓶", "emoji": "🍶", "base": 4},
    "pepper":  {"name": "龙息椒", "emoji": "🌶️", "base": 9},
    "stardust": {"name": "星尘",   "emoji": "✨", "base": 12},
}

RECIPES = {
    "heal":   {"name": "治疗药水",   "emoji": "❤️", "needs": {"herb": 2, "bottle": 1},
               "ref_price": 35, "demand": 0.85},
    "mana":   {"name": "法力药水",   "emoji": "🔮", "needs": {"stardust": 1, "bottle": 1},
               "ref_price": 45, "demand": 0.70},
    "fire":   {"name": "火焰药水",   "emoji": "🔥", "needs": {"pepper": 2, "bottle": 1},
               "ref_price": 55, "demand": 0.60},
    "elixir": {"name": "星辉万能药", "emoji": "🌟",
               "needs": {"herb": 1, "pepper": 1, "stardust": 1, "bottle": 1},
               "ref_price": 120, "demand": 0.40},
}

CUSTOMER_TYPES = [
    ("冒险者", ["heal", "fire"]),
    ("法师",   ["mana", "elixir"]),
    ("村民",   ["heal"]),
    ("炼金学徒", ["mana", "fire"]),
    ("骑士",   ["heal", "elixir"]),
    ("游侠",   ["fire", "heal"]),
]

UPGRADES = {
    "cauldron": {"name": "炼药台", "emoji": "⚗️", "desc": "炼药成功率+8%/级，满级额外产量"},
    "shop":     {"name": "店面",   "emoji": "🏪", "desc": "每日客流+3/级"},
    "sign":     {"name": "招牌",   "emoji": "🪧", "desc": "声望增长更快、客流小幅提升"},
}
MAX_LEVEL = 5
RENT_PER_DAY = 15


def upgrade_cost(level: int) -> int:
    """从 level 升到 level+1 的费用（level 从 0 起）。"""
    return 120 * (level + 1) + 60 * level * level


# ---------------------------------------------------------------- 游戏状态
class Game:
    def __init__(self, seed=None):
        self.rng = random.Random(seed)
        self.day = 1
        self.gold = 200
        self.reputation = 50          # 0~100
        self.ingredients = {k: 0 for k in INGREDIENTS}
        self.potions = {k: 0 for k in RECIPES}
        self.prices = {k: v["ref_price"] for k, v in RECIPES.items()}
        self.levels = {k: 0 for k in UPGRADES}
        self.market = {}              # 今日原料价
        self.total_sold = 0
        self.total_earned = 0
        self.roll_market()
        # 开局赠品，让第一天就能炼药开张
        self.ingredients.update({"herb": 6, "bottle": 6, "pepper": 2, "stardust": 2})

    # ---------- 行情 ----------
    def roll_market(self):
        for key, info in INGREDIENTS.items():
            factor = self.rng.uniform(0.7, 1.4)
            self.market[key] = max(1, round(info["base"] * factor))

    # ---------- 进货 ----------
    def buy(self, key: str, qty: int) -> str:
        if key not in INGREDIENTS or qty <= 0:
            return "❌ 无效的原料或数量。"
        cost = self.market[key] * qty
        if cost > self.gold:
            return f"❌ 金币不足：需要 {cost}，只有 {self.gold}。"
        self.gold -= cost
        self.ingredients[key] += qty
        info = INGREDIENTS[key]
        return f"✅ 买入 {info['emoji']}{info['name']}×{qty}，花了 {cost} 金币。"

    # ---------- 炼药 ----------
    def brew_success_rate(self) -> float:
        return min(0.98, 0.75 + 0.08 * self.levels["cauldron"])

    def max_brewable(self, key: str) -> int:
        needs = RECIPES[key]["needs"]
        return min(self.ingredients[i] // n for i, n in needs.items())

    def brew(self, key: str, qty: int) -> str:
        if key not in RECIPES or qty <= 0:
            return "❌ 无效的药水或数量。"
        can = self.max_brewable(key)
        if qty > can:
            return f"❌ 原料不足：最多能炼 {can} 瓶。"
        needs = RECIPES[key]["needs"]
        for ing, n in needs.items():
            self.ingredients[ing] -= n * qty
        rate = self.brew_success_rate()
        success = sum(1 for _ in range(qty) if self.rng.random() < rate)
        # 炼药台满级：每成功 5 瓶额外产出 1 瓶
        bonus = success // 5 if self.levels["cauldron"] >= MAX_LEVEL else 0
        made = success + bonus
        self.potions[key] += made
        info = RECIPES[key]
        msg = f"⚗️ 炼制 {info['emoji']}{info['name']}×{qty}：成功 {success} 瓶"
        if bonus:
            msg += f"，满级炼药台额外产出 {bonus} 瓶"
        if success < qty:
            msg += f"，失败 {qty - success} 瓶（原料损耗）"
        return msg + "。"

    # ---------- 定价 ----------
    def set_price(self, key: str, price: int) -> str:
        if key not in RECIPES or price <= 0:
            return "❌ 无效的药水或价格。"
        self.prices[key] = price
        info = RECIPES[key]
        return f"🏷️ {info['emoji']}{info['name']} 定价为 {price} 金币（参考价 {info['ref_price']}）。"

    # ---------- 升级 ----------
    def upgrade(self, key: str) -> str:
        if key not in UPGRADES:
            return "❌ 无效的升级项。"
        level = self.levels[key]
        if level >= MAX_LEVEL:
            return f"❌ {UPGRADES[key]['name']} 已满级。"
        cost = upgrade_cost(level)
        if cost > self.gold:
            return f"❌ 金币不足：升级需要 {cost}，只有 {self.gold}。"
        self.gold -= cost
        self.levels[key] += 1
        info = UPGRADES[key]
        return f"⬆️ {info['emoji']}{info['name']} 升到 {level + 1} 级，花了 {cost} 金币！"

    # ---------- 营业（推进一天） ----------
    def customer_count(self) -> int:
        base = 6 + self.levels["shop"] * 3 + self.levels["sign"] * 1
        rep_bonus = int(self.reputation / 25)          # 声望 0~100 -> +0~4
        return max(1, base + rep_bonus + self.rng.randint(-2, 3))

    def buy_probability(self, key: str) -> float:
        """价格弹性：售价越高于参考价，购买概率越低。"""
        recipe = RECIPES[key]
        ratio = recipe["ref_price"] / max(1, self.prices[key])
        prob = recipe["demand"] * (ratio ** 1.3)
        return max(0.02, min(0.97, prob))

    def open_shop(self) -> list:
        """开店一天，返回日志行列表，并推进到下一天。"""
        logs = []
        visitors = self.customer_count()
        sold_today, earned_today, turned_away = 0, 0, 0
        for _ in range(visitors):
            who, wants = self.rng.choice(CUSTOMER_TYPES)
            key = self.rng.choice(wants)
            info = RECIPES[key]
            if self.potions[key] <= 0:
                turned_away += 1
                continue
            if self.rng.random() < self.buy_probability(key):
                self.potions[key] -= 1
                self.gold += self.prices[key]
                earned_today += self.prices[key]
                sold_today += 1
                # 公道价涨声望，漫天要价掉声望
                if self.prices[key] <= info["ref_price"]:
                    self.reputation = min(100, self.reputation + 1)
                elif self.prices[key] > info["ref_price"] * 1.6:
                    self.reputation = max(0, self.reputation - 2)
                logs.append(f"  🧑 {who} 买走了 {info['emoji']}{info['name']}（{self.prices[key]} 金币）")
            else:
                logs.append(f"  🚶 {who} 看了看 {info['emoji']}{info['name']}（{self.prices[key]} 金币），嫌贵走了")
        self.total_sold += sold_today
        self.total_earned += earned_today
        self.gold -= RENT_PER_DAY
        logs.append(f"📊 第 {self.day} 天结算：来客 {visitors} 人，卖出 {sold_today} 瓶，"
                    f"收入 {earned_today} 金币，租金 -{RENT_PER_DAY}，"
                    f"因缺货流失 {turned_away} 人。")
        logs.append(f"💰 当前金币 {self.gold}，声望 {self.reputation}。")
        self.day += 1
        self.roll_market()
        return logs

    # ---------- 状态 ----------
    def is_bankrupt(self) -> bool:
        stock_value = sum(self.potions.values()) + sum(self.ingredients.values())
        return self.gold < 0 and stock_value == 0

    def status(self) -> str:
        lines = [f"📅 第 {self.day} 天   💰 金币 {self.gold}   ⭐ 声望 {self.reputation}   "
                 f"累计卖出 {self.total_sold} 瓶 / 收入 {self.total_earned}"]
        lines.append("— 原料（今日价）—")
        for key, info in INGREDIENTS.items():
            lines.append(f"  {info['emoji']} {info['name']:<4} 库存 {self.ingredients[key]:>3}   "
                         f"今日价 {self.market[key]}（基准 {info['base']}）")
        lines.append("— 药水（售价）—")
        for key, info in RECIPES.items():
            needs = " + ".join(f"{INGREDIENTS[i]['name']}×{n}" for i, n in info["needs"].items())
            lines.append(f"  {info['emoji']} {info['name']:<6} 库存 {self.potions[key]:>3}   "
                         f"售价 {self.prices[key]}（参考 {info['ref_price']}）  配方: {needs}")
        lines.append("— 升级 —")
        for key, info in UPGRADES.items():
            lv = self.levels[key]
            nxt = "已满级" if lv >= MAX_LEVEL else f"下一级 {upgrade_cost(lv)} 金币"
            lines.append(f"  {info['emoji']} {info['name']} Lv.{lv}/{MAX_LEVEL}（{nxt}）{info['desc']}")
        lines.append(f"  炼药成功率 {self.brew_success_rate():.0%}")
        return "\n".join(lines)


# ---------------------------------------------------------------- 交互界面
def pick(prompt: str, options: dict):
    """让用户从编号菜单里选一项，返回 key 或 None。"""
    keys = list(options)
    for i, key in enumerate(keys, 1):
        print(f"  {i}. {options[key]}")
    raw = input(prompt).strip()
    if raw.isdigit() and 1 <= int(raw) <= len(keys):
        return keys[int(raw) - 1]
    print("❌ 输入无效。")
    return None


def ask_int(prompt: str):
    raw = input(prompt).strip()
    return int(raw) if raw.lstrip("-").isdigit() else None


def interactive(seed=None):
    game = Game(seed)
    print("🧪 欢迎来到药水店大亨！进货→炼药→定价→开店→升级，赚大钱吧。")
    print("开局赠送了一批原料，先炼几瓶药再开店。输入 0 退出。\n")
    while True:
        print(game.status())
        print("\n[1] 进货  [2] 炼药  [3] 定价  [4] 开店营业(下一天)  [5] 升级  [0] 退出")
        choice = input("请选择 > ").strip()
        if choice == "0":
            print(f"👋 打烊啦！经营 {game.day - 1} 天，最终金币 {game.gold}，"
                  f"累计卖出 {game.total_sold} 瓶。")
            return
        elif choice == "1":
            opts = {k: f"{v['emoji']}{v['name']}（今日价 {game.market[k]}）"
                    for k, v in INGREDIENTS.items()}
            key = pick("买哪种原料？> ", opts)
            if key:
                qty = ask_int("买多少？> ")
                if qty is not None:
                    print(game.buy(key, qty))
        elif choice == "2":
            opts = {k: f"{v['emoji']}{v['name']}（最多炼 {game.max_brewable(k)} 瓶）"
                    for k, v in RECIPES.items()}
            key = pick("炼哪种药水？> ", opts)
            if key:
                qty = ask_int("炼多少瓶？> ")
                if qty is not None:
                    print(game.brew(key, qty))
        elif choice == "3":
            opts = {k: f"{v['emoji']}{v['name']}（现价 {game.prices[k]}，参考 {v['ref_price']}）"
                    for k, v in RECIPES.items()}
            key = pick("给哪种药水定价？> ", opts)
            if key:
                price = ask_int("定价多少金币？> ")
                if price is not None:
                    print(game.set_price(key, price))
        elif choice == "4":
            for line in game.open_shop():
                print(line)
            if game.is_bankrupt():
                print("💸 破产了！金币为负且无货可卖，游戏结束。")
                return
        elif choice == "5":
            opts = {k: f"{v['emoji']}{v['name']} Lv.{game.levels[k]} — {v['desc']}"
                    for k, v in UPGRADES.items()}
            key = pick("升级哪一项？> ", opts)
            if key:
                print(game.upgrade(key))
        else:
            print("❌ 请输入 0~5。")
        print()


# ---------------------------------------------------------------- 自动演示
def demo(days: int, seed=None):
    """一个简单的自动经营策略，用来演示/自检游戏能完整跑通。"""
    game = Game(seed)
    print(f"🤖 自动演示开始：经营 {days} 天（seed={seed}）\n")
    for _ in range(days):
        # 进货：补齐原料到目标库存（留 30 金币周转）
        for key, target in (("herb", 14), ("bottle", 12), ("pepper", 8), ("stardust", 6)):
            need = target - game.ingredients[key]
            afford = max(0, (game.gold - 30)) // game.market[key]
            qty = min(need, afford)
            if qty > 0:
                print(" ", game.buy(key, qty))
        # 炼药：优先高利润药水
        for key in ("elixir", "fire", "mana", "heal"):
            can = game.max_brewable(key)
            want = {"elixir": 3, "fire": 4, "mana": 4, "heal": 6}[key]
            qty = min(can, max(0, want - game.potions[key]))
            if qty > 0:
                print(" ", game.brew(key, qty))
        # 定价：参考价上浮 10%
        for key, info in RECIPES.items():
            game.set_price(key, round(info["ref_price"] * 1.1))
        # 有钱就升级
        for key in ("cauldron", "shop", "sign"):
            if game.levels[key] < MAX_LEVEL and game.gold > upgrade_cost(game.levels[key]) + 150:
                print(" ", game.upgrade(key))
        for line in game.open_shop():
            print(line)
        print()
        if game.is_bankrupt():
            print("💸 破产，演示结束。")
            break
    print("=" * 50)
    print(game.status())
    print(f"🏁 演示结束：经营 {game.day - 1} 天，最终金币 {game.gold}，"
          f"累计卖出 {game.total_sold} 瓶，累计收入 {game.total_earned}。")
    return game


def main(argv=None):
    parser = argparse.ArgumentParser(description="药水店大亨 · Potion Shop Tycoon")
    parser.add_argument("--demo", action="store_true", help="自动演示一局，不用输入")
    parser.add_argument("--days", type=int, default=10, help="演示天数（默认 10）")
    parser.add_argument("--seed", type=int, default=None, help="随机种子（可复现）")
    args = parser.parse_args(argv)
    if args.demo:
        demo(args.days, args.seed)
    else:
        try:
            interactive(args.seed)
        except (EOFError, KeyboardInterrupt):
            print("\n👋 打烊啦！")
    return 0


if __name__ == "__main__":
    sys.exit(main())
