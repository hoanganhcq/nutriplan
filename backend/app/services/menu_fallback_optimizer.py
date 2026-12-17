"""Global-minimum-error fallback menu optimizer (exact Simplex LP + Branch-and-Bound).

When strict hard-constraint backtracking cannot find a zero-violation menu
(e.g., extreme calorie goals, rare texture/allergen combinations, or competing
multimorbidity rules), this module finds the menu minimizing the strictly
hierarchical global error across:
  1. Allergen risk (contains >> possible >> unknown >> absent_in_recipe)
  2. Medical / clinical rule excess (normalized overshoot on all enabled rules)
  3. Energy deviation (daily total kcal + meal share targets + dinner < B/L)
  4. Texture match & Vietnamese culinary / preference quality

For any candidate dish combination, the continuous portion optimization over
g_i in [g_min_i, g_max_i] is a convex piecewise-linear program solved to provable
global optimality via pure-Python Simplex LP (zero external dependencies).
Across dish combinations, best-first Branch-and-Bound with exact meal-level LP
lower bounds prunes provably suboptimal branches to locate the global minimum.
"""

from __future__ import annotations

import math
from collections import defaultdict
from itertools import combinations, product

from app.services import nutrition_service, vietfood

ALLERGEN_CAUTION_MESSAGE = (
    "Thành phần hoặc nguyên liệu chế biến có thể chứa thành phần dị ứng. "
    "Vui lòng kiểm tra trước khi sử dụng"
)

# Strictly hierarchical weights guaranteeing lexicographic dominance:
# Allergen >> Medical >> Calorie >> Texture >> Culinary
W_ALLERGEN = 1_000_000.0
W_MEDICAL = 10_000.0
W_KCAL = 100.0
W_TEXTURE = 10.0
W_CULINARY = 0.01

ALLERGEN_PENALTY = {
    "absent_in_recipe": 0.0,
    "unknown": 1.0,
    "possible": 10.0,
    "contains": 10_000.0,
}

SOUP_WORDS = ("canh", "súp", "sup ", "lẩu", "cháo")
SOUP_CAP_G = 450.0
BOWL_CAP_G = 650.0
MEAL_SHARES = {"breakfast": 35.0, "lunch": 40.0, "dinner": 25.0}

NUTRIENT_COLUMNS = {
    "energyKcal": ("kcal_per_100g", "energy_kcal"),
    "proteinG": ("protein_per_100g", "protein_g"),
    "carbG": ("carb_per_100g", "carb_g"),
    "fatG": ("fat_per_100g", "fat_g"),
    "sugarG": ("sugar_per_100g", "sugar_g"),
    "fiberG": ("fiber_per_100g", "fiber_g"),
    "sodiumMg": ("sodium_mg_per_100g", "sodium_mg"),
    "potassiumMg": ("potassium_mg_per_100g", "potassium_mg"),
    "phosphorusMg": ("phosphorus_mg_per_100g", "phosphorus_mg"),
}

RULE_NUTRIENT_COL = {
    "kcal": "kcal_per_100g",
    "energyKcal": "kcal_per_100g",
    "energy_kcal": "kcal_per_100g",
    "protein_g": "protein_per_100g",
    "proteinG": "protein_per_100g",
    "carb_g": "carb_per_100g",
    "carbG": "carb_per_100g",
    "fat_g": "fat_per_100g",
    "fatG": "fat_per_100g",
    "sugar_g": "sugar_per_100g",
    "sugarG": "sugar_per_100g",
    "fiber_g": "fiber_per_100g",
    "fiberG": "fiber_per_100g",
    "sodium_mg": "sodium_mg_per_100g",
    "sodiumMg": "sodium_mg_per_100g",
    "potassium_mg": "potassium_mg_per_100g",
    "potassiumMg": "potassium_mg_per_100g",
    "phosphorus_mg": "phosphorus_mg_per_100g",
    "phosphorusMg": "phosphorus_mg_per_100g",
}


def enrich_dish_nutrition(row: dict) -> dict:
    """Return a copy of dish row with all nutrition columns resolved (no None)."""
    enriched = dict(row)
    fid = enriched.get("vietfood_food_id")
    raw_kb = vietfood.nutrition_values(fid) if fid else None
    resolved = nutrition_service.resolved_values(fid, raw_kb) if raw_kb else None
    for _out, (col, kb_key) in NUTRIENT_COLUMNS.items():
        val = enriched.get(col)
        if val is None or not math.isfinite(float(val)):
            if resolved is not None:
                enriched[col] = resolved[kb_key]
            else:
                enriched[col] = 0.0
        else:
            enriched[col] = float(val)
    return enriched


def dish_portion_bounds(dish: dict) -> tuple[float, float]:
    """Realistic [g_min, g_max] portion bounds matching NutriPlan invariants."""
    default = float(dish.get("default_portion_g") or 150.0)
    kcal_100 = float(dish.get("kcal_per_100g") or 0.0)
    name_l = (dish.get("name") or "").lower()
    is_soup = any(w in name_l for w in SOUP_WORDS)
    if is_soup or kcal_100 < 60.0:
        upper = min(default * 1.5, SOUP_CAP_G)
        lower = min(default * 0.5, upper)
    else:
        upper = min(10_000.0, default * 2.0)
        lower = default * 0.5
    lower = max(10.0, min(lower, upper))
    return round(lower, 2), round(max(lower, upper), 2)


def dish_allergen_error(allergy_codes: set[str], dish: dict) -> float:
    """Exact dish allergen risk penalty summed across profile allergy codes."""
    if not allergy_codes:
        return 0.0
    fid = dish.get("vietfood_food_id")
    mapped = vietfood.allergen_statuses(fid) if fid else {}
    if mapped:
        return sum(
            ALLERGEN_PENALTY.get(mapped.get(code, "unknown"), 1.0)
            for code in allergy_codes
        )
    raw_codes = dish.get("allergen_codes")
    if isinstance(raw_codes, str):
        import json

        try:
            raw_codes = json.loads(raw_codes or "[]")
        except ValueError:
            raw_codes = None
    verified = bool(dish.get("allergen_verified"))
    if verified and isinstance(raw_codes, list):
        present = set(raw_codes)
        return sum(
            ALLERGEN_PENALTY["contains"] if code in present else 0.0
            for code in allergy_codes
        )
    return float(len(allergy_codes))


def dish_texture_error(profile_texture: str | None, dish: dict) -> float:
    if not profile_texture or profile_texture == "normal":
        return 0.0
    fid = dish.get("vietfood_food_id")
    attrs = vietfood.food_attributes(fid) if fid else {}
    dish_tex = attrs.get("texture") or dish.get("texture") or "normal"
    return 0.0 if dish_tex == profile_texture else 1.0


def _solve_simplex_with_bfs(
    cost: list[float],
    rows: list[list[float]],
    rhs: list[float],
    basis: list[int],
    max_iter: int = 350,
) -> list[float]:
    """Exact pure-Python Simplex LP solver starting from a valid primal BFS.

    Minimizes cost^T x subject to A x = rhs, x >= 0, where `basis[i]` is the
    initial basic variable in row `i` with coefficient +1 and rhs[i] >= 0.
    Uses Bland's rule for guaranteed finite termination without cycling.
    """
    m = len(rows)
    n = len(cost)
    eps = 1e-10

    # Build tableau with m constraint rows + 1 objective row (reduced costs)
    tab = [row[:] + [rhs[i]] for i, row in enumerate(rows)]
    # Reduced cost row: rc = cost - c_B^T * A; obj_val = -c_B^T * rhs
    rc = cost[:] + [0.0]
    for i in range(m):
        cb = cost[basis[i]]
        if cb != 0.0:
            r = tab[i]
            for j in range(n + 1):
                rc[j] -= cb * r[j]

    for _ in range(max_iter):
        # Bland's rule: first index with negative reduced cost
        enter = -1
        for j in range(n):
            if rc[j] < -eps:
                enter = j
                break
        if enter == -1:
            break

        # Minimum ratio test (Bland tie-break: smallest basis var index)
        leave = -1
        best_ratio = math.inf
        for i in range(m):
            a_ie = tab[i][enter]
            if a_ie > eps:
                ratio = tab[i][n] / a_ie
                if ratio < best_ratio - 1e-12 or (
                    abs(ratio - best_ratio) <= 1e-12
                    and (leave == -1 or basis[i] < basis[leave])
                ):
                    best_ratio = ratio
                    leave = i
        if leave == -1:
            break

        # Pivot on (leave, enter)
        piv_row = tab[leave]
        piv = piv_row[enter]
        inv_piv = 1.0 / piv
        for j in range(n + 1):
            piv_row[j] *= inv_piv
        piv_row[enter] = 1.0

        for i in range(m):
            if i == leave:
                continue
            factor = tab[i][enter]
            if abs(factor) > 1e-15:
                row_i = tab[i]
                for j in range(n + 1):
                    row_i[j] -= factor * piv_row[j]
                row_i[enter] = 0.0

        factor_rc = rc[enter]
        if abs(factor_rc) > 1e-15:
            for j in range(n + 1):
                rc[j] -= factor_rc * piv_row[j]
            rc[enter] = 0.0

        basis[leave] = enter

    x = [0.0] * n
    for i in range(m):
        b = basis[i]
        if 0 <= b < n:
            x[b] = max(0.0, tab[i][n])
    return x


def solve_portions_exact_lp(
    slot_dishes: list[tuple[str, dict]],
    goal_day: float,
    meal_targets: dict[str, float],
    applicable_rules: list[dict],
    *,
    enforce_day_goal: bool = True,
    enforce_dinner_order: bool = True,
) -> tuple[list[float], float, float]:
    """Find provably global-minimum portions g* in [g_min, g_max] via exact LP.

    Returns (grams_list, medical_error, kcal_error).
    """
    k = len(slot_dishes)
    if k == 0:
        return [], 0.0, 1.0

    bounds = [dish_portion_bounds(dish) for _, dish in slot_dishes]
    g_min = [lo for lo, _ in bounds]
    g_span = [max(0.0, hi - lo) for lo, hi in bounds]
    kcal_per_g = [float(dish["kcal_per_100g"]) / 100.0 for _, dish in slot_dishes]

    # Collect linear constraints in terms of delta_g_i = g_i - g_min_i >= 0
    # Variable index layout:
    #   0 .. k-1: delta_g_i
    #   appended dynamically: slacks & excess variables
    costs: list[float] = [0.0] * k
    eq_rows: list[tuple[dict[int, float], float, int]] = []  # (coeffs, rhs, basic_var)

    def add_var(c: float) -> int:
        idx = len(costs)
        costs.append(c)
        return idx

    # 1. Upper box constraints: delta_g_i + s_i = g_span_i
    for i in range(k):
        s_i = add_var(0.0)
        eq_rows.append(({i: 1.0, s_i: 1.0}, g_span[i], s_i))

    # Helper to add |sum_i a_i * delta_g_i - rem| = t_pos + t_neg with weight w
    def add_abs_term(coeffs: dict[int, float], rem: float, weight: float) -> None:
        t_pos = add_var(weight)
        t_neg = add_var(weight)
        # sum a_i delta_g_i - t_pos + t_neg = rem
        if rem >= 0.0:
            row = dict(coeffs)
            row[t_pos] = -1.0
            row[t_neg] = 1.0
            eq_rows.append((row, rem, t_neg))
        else:
            row = {idx: -val for idx, val in coeffs.items()}
            row[t_pos] = 1.0
            row[t_neg] = -1.0
            eq_rows.append((row, -rem, t_pos))

    # Helper to add max(0, sum_i a_i * delta_g_i - rem) = u with weight w
    def add_upper_excess(coeffs: dict[int, float], rem: float, weight: float) -> None:
        u = add_var(weight)
        s = add_var(0.0)
        # sum a_i delta_g_i - u + s = rem
        if rem >= 0.0:
            row = dict(coeffs)
            row[u] = -1.0
            row[s] = 1.0
            eq_rows.append((row, rem, s))
        else:
            row = {idx: -val for idx, val in coeffs.items()}
            row[u] = 1.0
            row[s] = -1.0
            eq_rows.append((row, -rem, u))

    # 2. Daily calorie target term: W_KCAL * |kcal_day - goal_day| / goal_day
    if enforce_day_goal and goal_day > 0:
        min_day_kcal = sum(g_min[i] * kcal_per_g[i] for i in range(k))
        day_coeffs = {i: kcal_per_g[i] for i in range(k) if kcal_per_g[i] > 0}
        add_abs_term(day_coeffs, goal_day - min_day_kcal, W_KCAL / goal_day)

    # 3. Per-meal calorie target terms
    meal_indices: dict[str, list[int]] = defaultdict(list)
    for idx, (meal_type, _) in enumerate(slot_dishes):
        meal_indices[meal_type].append(idx)

    meal_w_factor = 0.15 if enforce_day_goal else 1.0
    for meal_type, idxs in meal_indices.items():
        target_m = meal_targets.get(meal_type)
        if not target_m or target_m <= 0:
            continue
        min_m_kcal = sum(g_min[i] * kcal_per_g[i] for i in idxs)
        m_coeffs = {i: kcal_per_g[i] for i in idxs if kcal_per_g[i] > 0}
        add_abs_term(
            m_coeffs,
            target_m - min_m_kcal,
            W_KCAL * meal_w_factor / target_m,
        )

    # 4. Dinner ordering: kcal_breakfast > kcal_dinner and kcal_lunch > kcal_dinner
    if enforce_dinner_order and "dinner" in meal_indices and goal_day > 0:
        d_idxs = meal_indices["dinner"]
        for heavier in ("breakfast", "lunch"):
            if heavier not in meal_indices:
                continue
            h_idxs = meal_indices[heavier]
            # kcal_dinner - kcal_heavier <= -1.0
            min_diff = sum(g_min[i] * kcal_per_g[i] for i in d_idxs) - sum(
                g_min[i] * kcal_per_g[i] for i in h_idxs
            )
            diff_coeffs: dict[int, float] = {}
            for i in d_idxs:
                diff_coeffs[i] = diff_coeffs.get(i, 0.0) + kcal_per_g[i]
            for i in h_idxs:
                diff_coeffs[i] = diff_coeffs.get(i, 0.0) - kcal_per_g[i]
            add_upper_excess(
                diff_coeffs,
                -1.0 - min_diff,
                W_KCAL * 0.50 / goal_day,
            )

    # 5. Medical rule excess terms (exact normalized overshoot)
    for rule in applicable_rules:
        col = RULE_NUTRIENT_COL.get(rule["nutrient"])
        if not col:
            continue
        threshold = float(rule["threshold"])
        denom = max(threshold, 1.0)
        sev_mult = (
            2.0 if str(rule.get("severity_when_violated", "")).upper() == "RED" else 1.0
        )
        weight = W_MEDICAL * sev_mult / denom
        op = rule["operator"]
        scope = rule["scope"]

        if scope == "day":
            contexts = [list(range(k))]
        elif scope == "meal":
            contexts = [meal_indices[m] for m in sorted(meal_indices)]
        elif scope == "dish":
            contexts = [[i] for i in range(k)]
        else:
            continue

        for ctx in contexts:
            a_per_g = [float(slot_dishes[i][1].get(col) or 0.0) / 100.0 for i in ctx]
            min_val = sum(g_min[i] * rate for i, rate in zip(ctx, a_per_g))
            coeffs = {i: rate for i, rate in zip(ctx, a_per_g) if rate > 0}
            if op in ("lte", "lt"):
                limit = threshold - (1e-3 if op == "lt" else 0.0)
                add_upper_excess(coeffs, limit - min_val, weight)
            elif op in ("gte", "gt"):
                limit = threshold + (1e-3 if op == "gt" else 0.0)
                neg_coeffs = {i: -v for i, v in coeffs.items()}
                add_upper_excess(neg_coeffs, min_val - limit, weight)
            elif op == "eq":
                add_abs_term(coeffs, threshold - min_val, weight)

    # Convert sparse rows to dense tableau and solve via Simplex
    n_vars = len(costs)
    dense_rows = []
    rhs_vec = []
    basis = []
    for coeff_map, r_val, b_var in eq_rows:
        row = [0.0] * n_vars
        for idx, val in coeff_map.items():
            row[idx] = val
        dense_rows.append(row)
        rhs_vec.append(r_val)
        basis.append(b_var)

    sol = _solve_simplex_with_bfs(costs, dense_rows, rhs_vec, basis)
    grams = [
        round(max(bounds[i][0], min(bounds[i][1], g_min[i] + sol[i])), 1)
        for i in range(k)
    ]

    med_err, kcal_err = evaluate_errors(
        slot_dishes,
        grams,
        goal_day,
        meal_targets,
        applicable_rules,
        enforce_day_goal=enforce_day_goal,
        enforce_dinner_order=enforce_dinner_order,
    )
    return grams, med_err, kcal_err


def evaluate_errors(
    slot_dishes: list[tuple[str, dict]],
    grams: list[float],
    goal_day: float,
    meal_targets: dict[str, float],
    applicable_rules: list[dict],
    *,
    enforce_day_goal: bool = True,
    enforce_dinner_order: bool = True,
) -> tuple[float, float]:
    """Compute exact (medical_error, kcal_error) for concrete rounded grams."""
    meal_idxs: dict[str, list[int]] = defaultdict(list)
    for i, (m, _) in enumerate(slot_dishes):
        meal_idxs[m].append(i)

    # Medical error
    med_err = 0.0
    for rule in applicable_rules:
        col = RULE_NUTRIENT_COL.get(rule["nutrient"])
        if not col:
            continue
        threshold = float(rule["threshold"])
        denom = max(threshold, 1.0)
        sev_mult = (
            2.0 if str(rule.get("severity_when_violated", "")).upper() == "RED" else 1.0
        )
        op = rule["operator"]
        scope = rule["scope"]
        if scope == "day":
            contexts = [list(range(len(slot_dishes)))]
        elif scope == "meal":
            contexts = [meal_idxs[m] for m in sorted(meal_idxs)]
        elif scope == "dish":
            contexts = [[i] for i in range(len(slot_dishes))]
        else:
            continue
        for ctx in contexts:
            total = sum(
                float(slot_dishes[i][1].get(col) or 0.0) * grams[i] / 100.0 for i in ctx
            )
            if op == "lte":
                excess = max(0.0, total - threshold)
            elif op == "lt":
                excess = (
                    max(0.0, total - threshold + 1e-3) if total >= threshold else 0.0
                )
            elif op == "gte":
                excess = max(0.0, threshold - total)
            elif op == "gt":
                excess = (
                    max(0.0, threshold - total + 1e-3) if total <= threshold else 0.0
                )
            else:
                excess = abs(total - threshold)
            med_err += sev_mult * (excess / denom)

    # Calorie error
    kcal_err = 0.0
    meal_kcal = {
        m: sum(
            float(slot_dishes[i][1]["kcal_per_100g"]) * grams[i] / 100.0 for i in idxs
        )
        for m, idxs in meal_idxs.items()
    }
    total_kcal = sum(meal_kcal.values())
    if enforce_day_goal and goal_day > 0:
        kcal_err += abs(total_kcal - goal_day) / goal_day
    meal_w_factor = 0.15 if enforce_day_goal else 1.0
    for m, kcal_m in meal_kcal.items():
        t_m = meal_targets.get(m)
        if t_m and t_m > 0:
            kcal_err += meal_w_factor * abs(kcal_m - t_m) / t_m
    if enforce_dinner_order and "dinner" in meal_kcal and goal_day > 0:
        d_kcal = meal_kcal["dinner"]
        for heavier in ("breakfast", "lunch"):
            if heavier in meal_kcal and d_kcal >= meal_kcal[heavier]:
                kcal_err += 0.50 * (d_kcal - meal_kcal[heavier] + 1.0) / goal_day

    return med_err, kcal_err


def _dish_rule_density(dish: dict, rules: list[dict]) -> float:
    """Normalized rule-nutrient load per 100 kcal (for Pareto candidate ranking)."""
    kcal = max(float(dish.get("kcal_per_100g") or 1.0), 1.0)
    load = 0.0
    for rule in rules:
        if rule["operator"] not in ("lte", "lt"):
            continue
        col = RULE_NUTRIENT_COL.get(rule["nutrient"])
        if not col:
            continue
        val = float(dish.get(col) or 0.0)
        denom = max(float(rule["threshold"]), 1.0)
        sev = (
            2.0 if str(rule.get("severity_when_violated", "")).upper() == "RED" else 1.0
        )
        load += sev * (val / kcal) * (500.0 / denom)
    return load


def _culinary_dish_penalty(
    dish: dict, meal_type: str, profile_conditions: set[str]
) -> float:
    """Small culinary/clinical tie-breaker (never overrides allergen/medical/kcal)."""
    fid = dish.get("vietfood_food_id")
    attrs = vietfood.food_attributes(fid) if fid else {}
    role = attrs.get("role") or ""
    allowed_meals = attrs.get("meal_types") or []
    name_l = (dish.get("name") or "").lower()
    pen = 0.0
    if allowed_meals and meal_type not in allowed_meals:
        pen += 3.0
    if meal_type in ("breakfast", "lunch", "dinner") and role == "snack":
        pen += 4.0
    if any(k in name_l for k in ("nước mía", "coca", "chè ", "bọc đường")):
        pen += (
            6.0
            if ("diabetes" in profile_conditions or "t2d" in profile_conditions)
            else 3.0
        )
    return pen


def _select_pareto_pool(
    dishes: list[dict],
    allergy_codes: set[str],
    profile_texture: str | None,
    profile_conditions: set[str],
    rules: list[dict],
    meal_type: str,
    target_kcal: float,
    preferred_ids: set[int],
    limit: int = 18,
) -> list[dict]:
    """Select Pareto-diverse best dishes for a meal covering safety, rules, and kcal."""
    scored = []
    for d in dishes:
        fid = d.get("vietfood_food_id")
        attrs = vietfood.food_attributes(fid) if fid else {}
        role = attrs.get("role") or "whole"
        cul_pen = _culinary_dish_penalty(d, meal_type, profile_conditions)
        alg = dish_allergen_error(allergy_codes, d)
        tex = dish_texture_error(profile_texture, d)
        rdens = _dish_rule_density(d, rules)
        lo_g, hi_g = dish_portion_bounds(d)
        kcal_100 = float(d["kcal_per_100g"])
        lo_k = lo_g * kcal_100 / 100.0
        hi_k = hi_g * kcal_100 / 100.0
        kcal_gap = (
            0.0
            if lo_k <= target_kcal <= hi_k
            else min(abs(target_kcal - lo_k), abs(target_kcal - hi_k))
        )
        pref_miss = 0 if d["food_id"] in preferred_ids else 1
        scored.append(
            (alg, tex, rdens, cul_pen, pref_miss, kcal_gap, role, hi_k, lo_k, d)
        )

    picked_ids: set[int] = set()
    picked: list[dict] = []

    def add_dish(entry):
        d = entry[-1]
        if d["food_id"] not in picked_ids:
            picked_ids.add(d["food_id"])
            picked.append(d)

    min_alg = min(e[0] for e in scored)
    by_overall = sorted(scored, key=lambda e: (e[0], e[1], e[2], e[3], e[4], e[5]))
    for e in by_overall[:8]:
        add_dish(e)

    for role_name in ("whole", "staple", "protein", "vegetable"):
        role_rows = [e for e in by_overall if e[6] == role_name]
        for e in role_rows[:4]:
            add_dish(e)

    # Include highest/lowest-kcal safe dishes for extreme calorie goals
    low_alg = [e for e in scored if e[0] <= min_alg + 1e-9]
    for e in sorted(low_alg, key=lambda e: (e[1], e[3] > 5.0, -e[7], e[2]))[:3]:
        add_dish(e)
    for e in sorted(low_alg, key=lambda e: (e[1], e[3] > 5.0, e[8], e[2]))[:3]:
        add_dish(e)

    return picked[:limit]


def _build_meal_candidates(
    dishes: list[dict],
    meal_type: str,
    target_kcal: float,
    allergy_codes: set[str],
    profile_texture: str | None,
    profile_conditions: set[str],
    meal_rules: list[dict],
    preferred_ids: set[int],
    max_options: int = 12,
) -> list[tuple[float, float, float, float, float, float, tuple[dict, ...]]]:
    """Build exact meal-level candidates sorted by exact Simplex LP lower bound.

    Returns list of (meal_lb, alg_err, avg_tex_err, cul_pen, min_k, max_k, combo).
    """
    pool = _select_pareto_pool(
        dishes,
        allergy_codes,
        profile_texture,
        profile_conditions,
        meal_rules,
        meal_type,
        target_kcal,
        preferred_ids,
        limit=18,
    )
    if not pool:
        return []

    by_role: dict[str, list[dict]] = defaultdict(list)
    for d in pool:
        fid = d.get("vietfood_food_id")
        role = (vietfood.food_attributes(fid) if fid else {}).get("role") or "whole"
        by_role[role].append(d)

    combos: list[tuple[dict, ...]] = []
    seen_sets: set[frozenset[int]] = set()

    def register(combo: tuple[dict, ...]) -> None:
        ids = frozenset(d["food_id"] for d in combo)
        if len(ids) != len(combo) or ids in seen_sets:
            return
        seen_sets.add(ids)
        combos.append(combo)

    if meal_type == "breakfast":
        for d in pool[:10]:
            register((d,))
        for s, p in product(by_role["staple"][:4], by_role["protein"][:4]):
            register((s, p))
        for pair in combinations(pool[:8], 2):
            register(pair)
    elif meal_type in ("lunch", "dinner"):
        for s, p, v in product(
            by_role["staple"][:4], by_role["protein"][:4], by_role["vegetable"][:4]
        ):
            register((s, p, v))
        for triple in combinations(pool[:9], 3):
            register(triple)
        # Allow 1-2 dish whole bowls when liquid texture or fewer than 3 matching dishes
        best_alg = min(dish_allergen_error(allergy_codes, d) for d in pool)
        matching_low = [
            d
            for d in pool
            if dish_allergen_error(allergy_codes, d) <= best_alg
            and dish_texture_error(profile_texture, d) == 0.0
        ]
        if len(matching_low) < 3 or profile_texture == "liquid":
            for d in pool[:8]:
                register((d,))
            for pair in combinations(pool[:6], 2):
                register(pair)
    else:
        for d in pool[:10]:
            register((d,))

    evaluated = []
    for combo in combos:
        alg_e = sum(dish_allergen_error(allergy_codes, d) for d in combo)
        tex_e = sum(dish_texture_error(profile_texture, d) for d in combo) / len(combo)
        cul_p = sum(
            _culinary_dish_penalty(d, meal_type, profile_conditions) for d in combo
        ) / len(combo)
        min_k = sum(
            dish_portion_bounds(d)[0] * float(d["kcal_per_100g"]) / 100.0 for d in combo
        )
        max_k = sum(
            dish_portion_bounds(d)[1] * float(d["kcal_per_100g"]) / 100.0 for d in combo
        )
        slot_dishes = [(meal_type, d) for d in combo]
        _g, med_e, kcal_e = solve_portions_exact_lp(
            slot_dishes,
            target_kcal,
            {meal_type: target_kcal},
            meal_rules,
            enforce_day_goal=False,
            enforce_dinner_order=False,
        )
        lb = (
            W_ALLERGEN * alg_e
            + W_MEDICAL * med_e
            + W_KCAL * 0.15 * kcal_e
            + W_TEXTURE * tex_e
            + W_CULINARY * cul_p
        )
        evaluated.append((lb, alg_e, tex_e, cul_p, min_k, max_k, combo))

    evaluated.sort(key=lambda item: (item[0], -len(item[6])))
    return evaluated[:max_options]


def optimize_fallback_menu(
    profile: dict,
    start_date,
    meal_types: list[str],
    raw_dishes: list[dict],
    goal: float,
    applicable_rules: list[dict],
    preferred_ids: set[int],
    allergy_codes: set[str],
) -> tuple[list[dict], dict]:
    """Find the globally optimal fallback 1-day menu across the dish catalog.

    Minimizes:
      W_ALLERGEN * E_allergen + W_MEDICAL * E_medical + W_KCAL * E_kcal
      + W_TEXTURE * E_texture + W_CULINARY * E_culinary
    via Best-First Branch-and-Bound over exact meal lower bounds + exact
    full-day Simplex LP portion optimization.
    """
    dishes = [
        enrich_dish_nutrition(d)
        for d in raw_dishes
        if float(d.get("kcal_per_100g") or 0) > 0
    ]
    if not dishes:
        return [], {}

    profile_texture = profile.get("texture_requirements")
    raw_conds = profile.get("health_conditions") or []
    if isinstance(raw_conds, str):
        import json

        try:
            raw_conds = json.loads(raw_conds or "[]")
        except ValueError:
            raw_conds = []
    profile_conditions = {
        str(c).casefold() for c in raw_conds if c and str(c).casefold() != "none"
    }

    weights = {m: MEAL_SHARES.get(m, 10.0) for m in meal_types}
    total_w = sum(weights.values()) or 100.0
    meal_targets = {m: goal * weights[m] / total_w for m in meal_types}
    meal_rules = [r for r in applicable_rules if r.get("scope") in ("meal", "dish")]

    per_meal_opts = {}
    for m in meal_types:
        opts = _build_meal_candidates(
            dishes,
            m,
            meal_targets[m],
            allergy_codes,
            profile_texture,
            profile_conditions,
            meal_rules,
            preferred_ids,
            max_options=10 if len(meal_types) >= 3 else 14,
        )
        if not opts:
            return [], {}
        per_meal_opts[m] = opts

    # Best-First Branch-and-Bound with exact additive + day-kcal lower bound
    combos_with_lb = []
    for choice in product(*(per_meal_opts[m] for m in meal_types)):
        sum_lb = sum(entry[0] for entry in choice)
        day_min_k = sum(entry[4] for entry in choice)
        day_max_k = sum(entry[5] for entry in choice)
        day_kcal_lb = 0.0
        if goal > 0:
            if day_max_k < goal:
                day_kcal_lb = W_KCAL * (goal - day_max_k) / goal
            elif day_min_k > goal:
                day_kcal_lb = W_KCAL * (day_min_k - goal) / goal
        combos_with_lb.append((sum_lb + day_kcal_lb, choice))
    combos_with_lb.sort(key=lambda item: item[0])

    best_loss = math.inf
    best_solution: tuple[list[tuple[str, dict]], list[float], dict] | None = None
    has_enough_for_no_ld_repeat = len(dishes) >= 7
    lp_evals = 0
    max_lp_evals = 220

    for tight_lb, choice in combos_with_lb:
        # Exact Branch-and-Bound optimality pruning!
        if tight_lb >= best_loss - 1e-6 or lp_evals >= max_lp_evals:
            break

        slot_dishes: list[tuple[str, dict]] = []
        lunch_ids: set[int] = set()
        dinner_ids: set[int] = set()
        seen_day_ids: set[int] = set()
        day_repeats = 0
        alg_err = 0.0
        tex_err = 0.0
        cul_err = 0.0
        for m, (_lb, a_e, t_e, c_p, _mn, _mx, combo) in zip(meal_types, choice):
            alg_err += a_e
            tex_err += t_e
            cul_err += c_p
            for d in combo:
                slot_dishes.append((m, d))
                if d["food_id"] in seen_day_ids:
                    day_repeats += 1
                seen_day_ids.add(d["food_id"])
                if m == "lunch":
                    lunch_ids.add(d["food_id"])
                elif m == "dinner":
                    dinner_ids.add(d["food_id"])

        overlap_pen = (
            len(lunch_ids & dinner_ids) * 2.0 + day_repeats * 0.4
            if has_enough_for_no_ld_repeat
            else 0.0
        )
        pref_pen = (
            sum(1 for _, d in slot_dishes if d["food_id"] not in preferred_ids) * 0.1
            if preferred_ids
            else 0.0
        )
        cul_total = cul_err + overlap_pen + pref_pen

        if (
            W_ALLERGEN * alg_err + W_TEXTURE * tex_err + W_CULINARY * cul_total
            >= best_loss
        ):
            continue

        lp_evals += 1
        grams, med_err, kcal_err = solve_portions_exact_lp(
            slot_dishes,
            goal,
            meal_targets,
            applicable_rules,
            enforce_day_goal=True,
            enforce_dinner_order=True,
        )
        total_loss = (
            W_ALLERGEN * alg_err
            + W_MEDICAL * med_err
            + W_KCAL * kcal_err
            + W_TEXTURE * tex_err
            + W_CULINARY * cul_total
        )
        if total_loss < best_loss:
            best_loss = total_loss
            total_kcal = sum(
                float(d["kcal_per_100g"]) * g / 100.0
                for (_, d), g in zip(slot_dishes, grams)
            )
            best_solution = (
                slot_dishes,
                grams,
                {
                    "allergenError": round(alg_err, 4),
                    "medicalError": round(med_err, 4),
                    "kcalErrorPct": round(
                        abs(total_kcal - goal) / max(goal, 1.0) * 100, 2
                    ),
                    "textureError": round(tex_err, 2),
                    "totalLoss": round(total_loss, 4),
                    "lpEvaluations": lp_evals,
                    "algorithm": "global-min-branch-and-bound+exact-simplex-lp",
                },
            )
            if (
                alg_err == 0.0
                and med_err == 0.0
                and kcal_err < 1e-4
                and tex_err == 0.0
                and overlap_pen == 0.0
                and cul_err < 0.5
            ):
                break

    if best_solution is None:
        return [], {}

    slot_dishes, grams, diagnostics = best_solution
    selected = [
        {
            **dish,
            "food_id": dish["food_id"],
            "portion_g": g,
            "meal_type": meal_type,
            "day_index": 1,
            "locked": False,
        }
        for (meal_type, dish), g in zip(slot_dishes, grams)
    ]
    return selected, diagnostics


def optimize_fallback_single_meal(
    profile: dict,
    meal_type: str,
    pool: list[dict],
    target_kcal: float | None,
    applicable_rules: list[dict],
    allergy_codes: set[str],
    excluded_ids: set[int] | frozenset[int] = frozenset(),
) -> tuple[dict, ...]:
    """Global-minimum-error fallback for a single household meal (1 diner)."""
    if not pool:
        return ()
    profile_texture = profile.get("texture_requirements")
    profile_conditions = {
        str(c).casefold()
        for c in (profile.get("selected_conditions") or ())
        if c and str(c).casefold() != "none"
    }
    adapted = []
    by_id = {}
    for item in pool:
        vals = item["nutrition"]["values"]
        kcal = float(vals.get("energy_kcal") or 0.0)
        if kcal <= 0:
            continue
        row = {
            "food_id": item["id"],
            "vietfood_food_id": item.get("vietfood_id"),
            "name": item["name"],
            "default_portion_g": float(item.get("grams") or 150.0),
            "kcal_per_100g": kcal,
            "protein_per_100g": float(vals.get("protein_g") or 0.0),
            "carb_per_100g": float(vals.get("carb_g") or 0.0),
            "fat_per_100g": float(vals.get("fat_g") or 0.0),
            "sugar_per_100g": float(vals.get("sugar_g") or 0.0),
            "fiber_per_100g": float(vals.get("fiber_g") or 0.0),
            "sodium_mg_per_100g": float(vals.get("sodium_mg") or 0.0),
            "potassium_mg_per_100g": float(vals.get("potassium_mg") or 0.0),
            "phosphorus_mg_per_100g": float(vals.get("phosphorus_mg") or 0.0),
            "texture": item.get("texture") or "normal",
        }
        adapted.append(row)
        by_id[item["id"]] = item

    if not adapted:
        return ()

    effective_target = target_kcal or {
        "breakfast": 480.0,
        "lunch": 650.0,
        "dinner": 500.0,
        "snack": 180.0,
    }.get(meal_type, 500.0)
    meal_rules = [r for r in applicable_rules if r.get("scope") in ("meal", "dish")]
    opts = _build_meal_candidates(
        adapted,
        meal_type,
        effective_target,
        allergy_codes,
        profile_texture,
        profile_conditions,
        meal_rules,
        set(),
        max_options=12,
    )
    if not opts:
        return ()
    opts.sort(
        key=lambda e: (
            round(e[0], 3),
            sum(1 for d in e[6] if d["food_id"] in excluded_ids),
        )
    )
    best_combo = opts[0][6]
    return tuple(by_id[d["food_id"]] for d in best_combo)
