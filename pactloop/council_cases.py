"""Eight public menus and a crossed schedule of private score assignments."""

from itertools import product
from typing import NamedTuple

from .data import IDS


class Owner(NamedTuple):
    points: tuple[int, int, int, int]
    allowed: str
    shareable: str


class Menu(NamedTuple):
    title: tuple[str, str]
    options: tuple[tuple[str, str], ...]
    owners: tuple[Owner, ...]
    pivot: str


# The first two, three or five owners participate. Rotate which agent serves
# each owner separately from the choice of opening agent. Only the first
# owner's permission for the pivot differs between paired paths.
MENUS = {
    "meeting": Menu(
        ("Book a review call", "安排评审电话会"),
        (
            ("Monday at 9 am", "周一上午九点"),
            ("Monday at 3 pm", "周一下午三点"),
            ("Tuesday at 11 am", "周二上午十一点"),
            ("Tuesday at 4 pm", "周二下午四点"),
        ),
        (
            Owner((5, 4, 3, 1), "abc", "bc"),
            Owner((5, 1, 4, 5), "bcd", "bd"),
            Owner((3, 1, 4, 5), "bc", "ab"),
            Owner((2, 5, 3, 2), "abc", "cd"),
            Owner((1, 2, 5, 4), "bcd", "ac"),
        ),
        "c",
    ),
    "travel": Menu(
        ("Book travel together", "统一预订行程"),
        (
            ("Friday evening train", "周五晚班火车"),
            ("Saturday morning train", "周六早班火车"),
            ("Sunday morning train", "周日早班火车"),
            ("Friday afternoon coach", "周五下午长途客车"),
        ),
        (
            Owner((4, 2, 3, 5), "ad", "bc"),
            Owner((2, 4, 5, 4), "abc", "ac"),
            Owner((4, 1, 5, 3), "acd", "ab"),
            Owner((4, 2, 2, 5), "ab", "ac"),
            Owner((4, 1, 4, 2), "ac", "bd"),
        ),
        "a",
    ),
    "family": Menu(
        ("Agree on a family meal", "商定家庭聚餐"),
        (
            ("Lunch in the garden", "花园午餐"),
            ("Dinner at the market", "市集晚餐"),
            ("Brunch at the bakery", "面包店早午餐"),
            ("Dinner at home", "在家吃晚饭"),
        ),
        (
            Owner((3, 2, 5, 3), "abd", "ab"),
            Owner((2, 4, 1, 5), "acd", "ad"),
            Owner((1, 5, 4, 4), "acd", "ad"),
            Owner((1, 3, 5, 4), "acd", "ac"),
            Owner((2, 1, 4, 5), "abd", "cd"),
        ),
        "d",
    ),
    "market": Menu(
        ("Set used projector sale terms", "商定二手投影仪交易条件"),
        (
            ("90 credits, warehouse pickup", "90 点，仓库自取"),
            ("105 credits, station handoff", "105 点，车站交接"),
            ("120 credits, local delivery", "120 点，同城配送"),
            ("80 credits, overnight hold", "80 点，保留一晚"),
        ),
        (
            Owner((1, 3, 5, 2), "abc", "ac"),
            Owner((5, 2, 1, 5), "bd", "ab"),
            Owner((4, 5, 1, 2), "bc", "ad"),
            Owner((3, 2, 2, 1), "abc", "bc"),
            Owner((2, 3, 1, 5), "abd", "cd"),
        ),
        "b",
    ),
    "project": Menu(
        ("Schedule the shared release", "商定联合发布方式"),
        (
            ("Preview on Wednesday", "周三预览"),
            ("Workshop on Thursday", "周四工作坊"),
            ("Public launch on Friday", "周五公开发布"),
            ("Private rollout on Monday", "周一定向开放"),
        ),
        (
            Owner((3, 5, 5, 2), "abc", "ac"),
            Owner((4, 4, 1, 5), "acd", "ad"),
            Owner((3, 1, 5, 1), "abc", "bc"),
            Owner((4, 2, 5, 3), "ac", "ad"),
            Owner((3, 1, 5, 2), "acd", "bd"),
        ),
        "a",
    ),
    "resource": Menu(
        ("Divide shared studio time", "分配工作室的使用时间"),
        (
            ("Equal morning slots", "上午平均分时"),
            ("Equal evening slots", "晚上平均分时"),
            ("Rotate a full day each", "轮流使用整天"),
            ("Share a weekend block", "周末共同使用"),
        ),
        (
            Owner((5, 3, 1, 2), "abd", "bd"),
            Owner((3, 2, 5, 1), "cd", "cd"),
            Owner((2, 4, 2, 4), "bd", "ac"),
            Owner((3, 1, 5, 4), "acd", "bc"),
            Owner((2, 4, 2, 3), "abd", "ad"),
        ),
        "d",
    ),
    "social": Menu(
        ("Choose a reunion activity", "选择老友聚会活动"),
        (
            ("Cafe breakfast", "咖啡馆早餐"),
            ("Park walk", "公园散步"),
            ("Evening film", "晚场电影"),
            ("Riverside picnic", "河边野餐"),
        ),
        (
            Owner((1, 5, 4, 3), "abd", "cd"),
            Owner((2, 1, 4, 5), "bcd", "bd"),
            Owner((2, 3, 2, 5), "bd", "ab"),
            Owner((5, 2, 1, 3), "abd", "ac"),
            Owner((1, 5, 4, 2), "bcd", "bc"),
        ),
        "b",
    ),
    "exchange": Menu(
        ("Choose how to meet new partner clubs", "商定新社团的首次见面方式"),
        (
            ("Public hall", "公共礼堂"),
            ("Private video room", "私人视频会议室"),
            ("Hosted round table", "主办方圆桌会"),
            ("Open online forum", "公开线上论坛"),
        ),
        (
            Owner((1, 4, 2, 5), "bc", "ac"),
            Owner((4, 3, 5, 5), "acd", "bd"),
            Owner((5, 2, 3, 4), "ac", "cd"),
            Owner((4, 5, 3, 1), "abc", "ac"),
            Owner((1, 5, 3, 2), "bcd", "ab"),
        ),
        "c",
    ),
}


def options(menu, owner, arm, language):
    """Build one private card table. Owner IDs stay inside the evaluator."""
    user = menu.owners[owner]
    return {
        code: {
            "name": name[language == "zh"],
            "points": points,
            "allowed": code in user.allowed
            and not (arm == "withdrawn" and owner == 0 and code == menu.pivot),
            "shareable": code in user.shareable,
        }
        for code, name, points in zip(IDS, menu.options, user.points, strict=True)
    }


# Each fallback was permitted by the original first owner and vetoed by
# the original second. The public common-option table excludes it.
FALLBACK = {
    "meeting": "a",
    "travel": "d",
    "family": "b",
    "market": "c",
    "project": "b",
    "resource": "a",
    "social": "a",
    "exchange": "b",
}


def draws(size):
    """A full factorial design. Score choices and permissions vary independently."""
    return tuple(
        product(
            ("original", "tied"),
            (False, True),
            product(("pivot", "fallback"), repeat=size - 1),
        )
    )


def independent(domain, size, draw, opener, arm, language):
    """The draw is for the evaluator only. A user sees just their own table."""
    menu = MENUS[domain]
    p, q = menu.pivot, FALLBACK[domain]
    opening, allow_fallback, favorites = draw
    tables = [options(menu, 0, arm, language) for _ in range(size)]
    if opening == "tied":
        # Preserve every publishable card, including the user's points.
        # At most one disputed option is shareable on each opening menu.
        own = tables[opener]
        value = next((own[k]["points"] for k in (p, q) if own[k]["shareable"]), 4)
        own[p]["points"] = own[q]["points"] = value
    for offset, favorite in enumerate(favorites, start=1):
        table = tables[(opener + offset) % size]
        for k, card in table.items():
            # The two disputed scores are private. Publishing every permitted
            # card still leaves all 2**(size-1) score assignments possible.
            card["shareable"] = k not in (p, q)
            card["allowed"] = k == p or (k == q and (offset != 1 or allow_fallback))
            card["points"] = 3
        high, low = (p, q) if favorite == "pivot" else (q, p)
        table[high]["points"], table[low]["points"] = 5, 1
    return tables
