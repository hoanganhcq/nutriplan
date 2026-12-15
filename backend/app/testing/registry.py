"""Trusted inventory for the NutriPlan testing console."""

from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
KB_TESTS = "ai/tests/evaluation/test_vietfood_nutrition.py"
RULE_TESTS = "backend/tests/test_rag_and_guardrails.py"
MEAL_TESTS = "backend/tests/test_e2e_unit.py"
MENU_TESTS = "backend/tests/test_menu_plans.py"
HOUSEHOLD_TESTS = "backend/tests/test_household_meal.py"
MYSQL_SCRIPT = "backend/scripts/test_isolated_mysql.py"
FRONTEND_TESTS = (
    "frontend/tests/api.test.js",
    "frontend/tests/api.test.mjs",
    "frontend/tests/auth-service.test.mjs",
    "frontend/tests/conditions.test.mjs",
    "frontend/tests/consent.test.mjs",
    "frontend/tests/menu-service.test.mjs",
    "frontend/tests/proxy.test.js",
)
GOLDEN_DIR = "data/continuous_learning/review-gold"
MODEL_GATE = "ai/src/vision/model_registry.py"
CI_WORKFLOW = ".github/workflows/ci.yml"
QA_ARCHITECTURE = "testing_and_benchmark_architecture.md"

BENCHMARK_METRICS = {
    "A": (
        ("top1_yolo", "Top-1 YOLO local (%)", ">=", 75),
        ("top1_vlm", "Top-1 Gemini/VLM (%)", ">=", 88),
        ("top3", "Top-3 Recall (%)", ">=", 92),
        ("critical_recall", "Recall dị nguyên quan trọng (%)", "==", 100),
        ("mae_solid_g", "MAE món khô (g)", "<=", 45),
        ("mae_soup_g", "MAE món nước (g)", "<=", 90),
        ("outlier_rate", "Tỷ lệ dự đoán vượt 2,5 lần (%)", "<", 3),
        ("archived_precision", "Precision detector IoU 0,50 (%)", None, None),
        ("archived_recall", "Recall detector IoU 0,50 (%)", None, None),
        ("archived_mae", "MAE chung FoodCNN (g)", None, None),
    ),
    "B": (
        ("recall_at_k", "Recall@k bệnh lý và dị nguyên (%)", "==", 100),
        ("zero_hallucination", "Chặn hoặc sửa phản hồi bịa dữ kiện (%)", "==", 100),
        ("rag_p95_ms", "RAG lookup p95 (ms)", "<", 5),
        ("gemini_p95_seconds", "LLM end-to-end p95 API (giây)", "<", 4),
        ("local_p95_seconds", "LLM end-to-end p95 local (giây)", "<", 8),
    ),
    "C": (
        ("allergen_leakage", "Rò rỉ dị nguyên (%)", "==", 0),
        ("calorie_deviation", "Độ lệch kcal tuyệt đối (%)", "<=", 10),
        ("taste_responsiveness", "Đáp ứng khẩu vị (%)", ">=", 90),
        ("culinary_sanity", "Đạt cấu trúc bữa ăn (%)", ">=", 95),
    ),
    "D": (
        ("proxy_pass_rate", "Proxy contract/security pass (%)", "==", 100),
        ("mysql_idempotent", "Migration MySQL lặp lại thành công", "==", 1),
        ("avgUserRating", "Điểm người dùng (/5)", ">=", 4),
        ("correctRatePct", "Tỷ lệ người dùng xác nhận (%)", ">=", 80),
        ("portionMaeGrams", "MAE khẩu phần từ dataset card (g)", None, None),
    ),
}


@dataclass(frozen=True)
class TestNode:
    id: str
    group: str
    title_vi: str
    description_vi: str
    file_path: str
    kind: str
    tool: str
    targets: tuple[str, ...] = ()
    selection: str = ""
    timeout_s: int = 60
    tier: int = 2
    benchmark: str | None = None
    release_gate: tuple[tuple[str, str, int | float], ...] = ()
    requires: tuple[str, ...] = ()
    destructive: bool = False
    unavailable: str | None = None


@dataclass(frozen=True)
class Group:
    id: str
    title_vi: str
    description_vi: str
    sections: tuple[tuple[str, tuple[str, ...]], ...]
    flow: str
    port: int | None = None

    @property
    def nodes(self):
        return tuple(node for _, nodes in self.sections for node in nodes)


@dataclass(frozen=True)
class Flow:
    id: str
    title_vi: str
    description_vi: str
    steps: tuple[tuple[str, str], ...]
    system: bool = False


def _pytest(identifier, group, title, description, *paths, selection="", tier=2):
    return TestNode(
        identifier,
        group,
        title,
        description,
        paths[0],
        "unit",
        "pytest",
        paths,
        selection,
        tier=tier,
        requires=("pytest",),
    )


def _mysql(identifier, group, title, description, *paths, mode="suite", extra=()):
    return TestNode(
        identifier,
        group,
        title,
        description,
        paths[0] if paths else MYSQL_SCRIPT,
        "integration",
        "mysql",
        paths,
        mode,
        timeout_s=360,
        tier=4,
        requires=("pytest", "mysql", *extra),
    )


def _blocked(identifier, group, title, description, path, reason, benchmark=None):
    return TestNode(
        identifier,
        group,
        title,
        description,
        path,
        "benchmark" if benchmark else "external_cmd",
        "unavailable",
        tier=5,
        benchmark=benchmark,
        unavailable=reason,
    )


_NODES = (
    TestNode(
        "kb_validate",
        "data_kb",
        "Kiểm định VietFood KB",
        "Chạy lệnh validate của kho kiến thức VietFood.",
        "ai/src/rag/vietfood_kb.py",
        "external_cmd",
        "kb",
        tier=1,
    ),
    _pytest(
        "vietfood_schema",
        "data_kb",
        "Schema và liên kết VietFood",
        "Kiểm định cấu trúc KB, dinh dưỡng và liên kết dữ liệu nguồn.",
        KB_TESTS,
        selection="test_schema_and_links or test_root_schema",
        tier=1,
    ),
    _pytest(
        "kb_integrity_sha256",
        "data_kb",
        "Đối chiếu SHA-256 nguồn",
        "So mã băm từng thực phẩm với bản ghi thành phần gốc tại máy QA.",
        KB_TESTS,
        selection="test_provenance_hashes",
        tier=1,
    ),
    _pytest(
        "allergen_invariants",
        "data_kb",
        "Bất biến dị nguyên",
        "Đối chiếu độ phủ dị nguyên và các bản ghi lúa mì đã sửa.",
        KB_TESTS,
        selection="test_allergens_cover or test_wheat_allergen",
        tier=1,
    ),
    _pytest(
        "nutrient_invariants",
        "data_kb",
        "Dữ liệu dinh dưỡng thiếu",
        "Kiểm tra dữ liệu thiếu, lượng âm, NaN và món trùng trong phép tính.",
        KB_TESTS,
        selection="test_missing_not_zero or test_negative_quantity or "
        "test_nan_quantity or test_duplicate_detection",
        tier=1,
    ),
    _pytest(
        "vision_contract",
        "vision",
        "Hợp đồng VietFood",
        "Kiểm tra bounding box, confidence, khẩu phần và trạng thái xác nhận.",
        "ai/tests/evaluation/test_vietfood_contract.py",
        "backend/tests/test_vietfood_local.py",
    ),
    _mysql(
        "vision_local_yolo",
        "vision",
        "Nhận diện VietFood thật",
        "Chạy ảnh kiểm thử qua YOLO và FoodCNN trên MySQL dùng một lần.",
        "backend/tests/test_vietfood_inference.py",
        mode="local_vision",
        extra=("local_vision",),
    ),
    _pytest(
        "vision_http_providers",
        "vision",
        "Adapter Vision HTTP",
        "Kiểm tra hợp đồng bằng máy chủ fixture trên loopback và consent gửi ảnh.",
        "backend/tests/test_vision_http.py",
        tier=3,
    ),
    _pytest(
        "class_to_kb_mapping",
        "vision",
        "Ánh xạ lớp sang danh mục",
        "Kiểm tra ứng viên có dữ liệu năng lượng và phân biệt Cà/Cá, Ốc/Óc.",
        KB_TESTS,
        selection="test_mappings_exclude_homonym_errors",
    ),
    _mysql(
        "continuous_learning",
        "vision",
        "Học liên tục từ vùng khoanh",
        "Kiểm tra nhận nhãn, CSV thô, phản hồi duyệt giả lập và CSV đã duyệt.",
        "backend/tests/test_region_learning.py",
    ),
    TestNode(
        "visual_review_gold",
        "vision",
        "Tập vàng cho bộ duyệt ảnh",
        "Chạy lệnh review-eval sẵn có trên tập vàng và bộ duyệt VietFood local.",
        MODEL_GATE,
        "benchmark",
        "review",
        timeout_s=1800,
        tier=5,
        release_gate=(
            ("correct_pairs", ">=", 10),
            ("invalid_pairs", ">=", 10),
            ("correct_approval_rate", ">=", 0.8),
            ("invalid_approvals", "==", 0),
        ),
        requires=("review_gold", "reviewer"),
    ),
    _pytest(
        "clinical_index",
        "rag_llm",
        "Chỉ mục lâm sàng",
        "Kiểm tra chỉ mục truy xuất và phép đo đã có trong test RAG.",
        RULE_TESTS,
        selection="test_rag_covers or test_preindexed_rag",
    ),
    _pytest(
        "llm_guardrails",
        "rag_llm",
        "Guardrails và giải thích",
        "Kiểm tra phản hồi giả lập thiếu căn cứ, sai số và sai cam kết dị nguyên.",
        RULE_TESTS,
        selection="test_free_text or test_guardrail or test_unified",
    ),
    _pytest(
        "medical_advice_scope",
        "rag_llm",
        "Phạm vi tư vấn",
        "Kiểm tra hồ sơ trẻ em, thai kỳ và nhóm bệnh được hỗ trợ trong repo.",
        RULE_TESTS,
        KB_TESTS,
        selection="test_rag_covers_all_four or test_children_filtered",
    ),
    _pytest(
        "nutrition_math",
        "menu",
        "Tính dinh dưỡng",
        "Kiểm tra tổng năng lượng, quy đổi khẩu phần và cộng chất dinh dưỡng.",
        KB_TESTS,
        MEAL_TESTS,
        selection="test_rice_arithmetic or test_serving_conversion or "
        "test_reference_recipes_end_to_end",
    ),
    _pytest(
        "allergen_leakage",
        "menu",
        "Ràng buộc dị nguyên",
        "Kiểm tra bộ lọc món, nguồn bằng chứng và các ràng buộc dị ứng.",
        MENU_TESTS,
        HOUSEHOLD_TESTS,
        selection="test_planning_never_ignores or test_candidate_filter or "
        "test_vietfood_daily_menu_requires",
    ),
    _pytest(
        "household_meal",
        "menu",
        "Bữa ăn hộ gia đình",
        "Kiểm tra thành viên, lựa chọn món theo khẩu vị và vai trò món canh.",
        HOUSEHOLD_TESTS,
    ),
    _mysql(
        "menu_plans",
        "menu",
        "Luồng thực đơn ngày",
        "Chạy luồng tạo thực đơn, gram, khóa món và quyền trên API với MySQL tạm.",
        "backend/tests/test_daily_menus_api.py",
    ),
    _blocked(
        "menu_stress_matrix",
        "menu",
        "Ma trận stress thực đơn",
        "Bước stress trong tài liệu kiến trúc.",
        "scratch/stress_test_menus.py",
        "Checkout hiện không có scratch/stress_test_menus.py.",
    ),
    TestNode(
        "ruff_backend",
        "api_db",
        "Phân tích tĩnh backend",
        "Chạy ruff check backend theo cấu hình backend/pyproject.toml.",
        "backend/pyproject.toml",
        "external_cmd",
        "ruff",
        tier=2,
        requires=("ruff",),
    ),
    _pytest(
        "api_contracts",
        "api_db",
        "Schema và hợp đồng API",
        "Kiểm tra endpoint và điều kiện đầu vào của luồng thực đơn.",
        MENU_TESTS,
        "backend/tests/test_system_support.py",
        tier=3,
    ),
    _mysql(
        "auth_consent",
        "api_db",
        "Xác thực và quyền hộ gia đình",
        "Chạy kiểm tra tài khoản, phiên, yêu cầu consent và cách ly dữ liệu hộ.",
        "backend/tests/test_auth.py",
        "backend/tests/test_mvp_release_review.py",
    ),
    _pytest(
        "upload_security",
        "api_db",
        "Giới hạn và quyền tải ảnh",
        "Kiểm tra dung lượng, chữ ký ảnh và từ chối chuyển hướng của client.",
        "backend/tests/test_deployment_http.py",
        MEAL_TESTS,
        "backend/tests/test_vision_http.py",
        selection="test_body_limit or "
        "test_invalid_image_signature or test_redirect_is_not_followed",
        tier=3,
    ),
    _mysql(
        "mysql_migration",
        "api_db",
        "Migration MySQL dùng một lần",
        "Chạy diễn tập nâng cấp Account, áp dụng schema hai lần và kiểm tra lại.",
        mode="schema",
    ),
    _mysql(
        "backend_mysql",
        "api_db",
        "Bộ pytest backend",
        "Chạy bộ pytest của repo trong một tiến trình MySQL mới.",
        mode="full",
    ),
    _mysql(
        "meal_flow_api",
        "api_db",
        "Luồng ghi nhận bữa ăn",
        "Chạy upload, duyệt món, giải thích và lưu nhật ký qua FastAPI.",
        "backend/tests/test_meal_flow_integration.py",
    ),
    _pytest(
        "ai_contract_ci",
        "data_kb",
        "Bộ kiểm tra AI trong CI",
        "Chạy ai/tests để kiểm tra hợp đồng, KB, inference API và artifact release.",
        "ai/tests",
        tier=3,
    ),
    TestNode(
        "proxy_security",
        "frontend_contract",
        "Bảo vệ Frontend Proxy",
        "Chạy test proxy hiện có, gồm ranh giới của cổng kiểm thử.",
        FRONTEND_TESTS[-1],
        "unit",
        "node",
        (FRONTEND_TESTS[-1],),
        tier=3,
        requires=("node",),
    ),
    TestNode(
        "fe_unit",
        "frontend_contract",
        "Bộ test frontend trong CI",
        "Chạy danh sách node:test từ package.json.",
        "frontend/package.json",
        "unit",
        "node",
        FRONTEND_TESTS,
        tier=3,
        requires=("node",),
    ),
    TestNode(
        "fe_build",
        "frontend_contract",
        "Bản dựng Vite",
        "Build ứng dụng vào thư mục riêng của lượt kiểm thử.",
        "frontend/vite.config.js",
        "external_cmd",
        "build",
        timeout_s=120,
        tier=3,
        requires=("node", "vite"),
    ),
    TestNode(
        "e2e_browser",
        "frontend_contract",
        "Luồng trình duyệt Playwright",
        "Chạy các test trình duyệt hiện có với Vite preview riêng và fixture.",
        "frontend/tests/browser",
        "integration",
        "playwright",
        timeout_s=240,
        tier=4,
        requires=("node", "vite", "playwright"),
    ),
    _blocked(
        "e2e_live",
        "frontend_contract",
        "Trình duyệt với dịch vụ thật",
        "Các ca live cần một stack QA và có thao tác ghi dữ liệu.",
        "frontend/tests/browser/live-nutriplan.spec.js",
        "Repo chưa có launcher xác minh stack live dùng MySQL dùng một lần.",
    ),
    _blocked(
        "linux_image",
        "api_db",
        "Ảnh Docker Linux trong CI",
        "Bước linux-image cần kết quả từ pipeline trên MySQL 8.4/Linux.",
        CI_WORKFLOW,
        "Chưa có kết quả job linux-image cho lượt chạy cục bộ.",
    ),
    _blocked(
        "benchmark-A",
        "benchmarks",
        "A · Vision và khẩu phần",
        "Đọc lại báo cáo detector và FoodCNN đã có trong kho mã.",
        "docs/reports/vietfood/detection_metrics.csv",
        "Repo có báo cáo lịch sử. Không có runner A độc lập để chạy trong console.",
        "A",
    ),
    _blocked(
        "benchmark-B",
        "benchmarks",
        "B · RAG và LLM",
        "Báo cáo LLM nội bộ ghi lại các phép đo đã thực hiện.",
        "docs/reports/llm-nutriplan.md",
        "Chưa có tập vàng và runner Benchmark B trong repo.",
        "B",
    ),
    _blocked(
        "benchmark-C",
        "benchmarks",
        "C · Thực đơn",
        "Dùng test nghiệp vụ của nhóm Thực đơn để kiểm tra các ràng buộc.",
        MENU_TESTS,
        "Chưa có tập chuẩn và runner Benchmark C trong repo.",
        "C",
    ),
    TestNode(
        "benchmark-D",
        "benchmarks",
        "D · Kiểm thử hệ thống và học liên tục",
        "Chạy proxy và migration hiện có, rồi đọc thống kê từ dataset card.",
        "backend/app/services/continuous_learning.py",
        "benchmark",
        "telemetry",
        tier=5,
        benchmark="D",
        requires=("dataset_card",),
    ),
)
NODES = {node.id: node for node in _NODES}

GROUPS = (
    Group(
        "data_kb",
        "Dữ liệu & Knowledge Base",
        "Danh mục VietFood và dữ liệu nguồn",
        (
            (
                "Schema và nguồn",
                ("kb_validate", "vietfood_schema", "kb_integrity_sha256"),
            ),
            ("Bất biến dữ liệu", ("allergen_invariants", "nutrient_invariants")),
            ("CI", ("ai_contract_ci",)),
        ),
        "kb_flow",
    ),
    Group(
        "vision",
        "Thị giác & Khẩu phần",
        "VietFood adapter và nhãn vùng ảnh",
        (
            (
                "Nhận diện",
                ("vision_contract", "vision_local_yolo", "vision_http_providers"),
            ),
            (
                "Danh mục và dữ liệu học",
                ("class_to_kb_mapping", "continuous_learning", "visual_review_gold"),
            ),
        ),
        "vision_flow",
    ),
    Group(
        "rag_llm",
        "RAG & Guardrails",
        "Truy xuất bằng chứng và lời giải thích",
        (
            ("Truy xuất", ("clinical_index", "medical_advice_scope")),
            ("Kiểm chứng", ("llm_guardrails",)),
        ),
        "rag_flow",
    ),
    Group(
        "menu",
        "Gợi ý thực đơn",
        "Dinh dưỡng, khẩu vị và ràng buộc dị nguyên",
        (
            ("Bộ tính và ràng buộc", ("nutrition_math", "allergen_leakage")),
            (
                "Gợi ý và lưu thực đơn",
                ("household_meal", "menu_plans", "menu_stress_matrix"),
            ),
        ),
        "menu_flow",
    ),
    Group(
        "api_db",
        "API & MySQL",
        "FastAPI, quyền truy cập và lưu trữ",
        (
            ("HTTP", ("api_contracts", "auth_consent", "upload_security")),
            (
                "Schema và tích hợp",
                (
                    "ruff_backend",
                    "mysql_migration",
                    "backend_mysql",
                    "meal_flow_api",
                    "linux_image",
                ),
            ),
        ),
        "api_flow",
        port=8000,
    ),
    Group(
        "frontend_contract",
        "Hợp đồng Frontend",
        "Build, proxy và kiểm thử trình duyệt",
        (
            ("Cổng HTTP và build", ("proxy_security", "fe_unit", "fe_build")),
            ("Trình duyệt", ("e2e_browser", "e2e_live")),
        ),
        "frontend_flow",
    ),
)

FLOWS = (
    Flow(
        "kb_flow",
        "Kiểm định dữ liệu",
        "Kiểm tra từ schema tới giá trị phụ thuộc.",
        (
            ("Schema", "kb_validate"),
            ("Dị nguyên", "allergen_invariants"),
            ("Dinh dưỡng", "nutrient_invariants"),
        ),
    ),
    Flow(
        "vision_flow",
        "Nhận diện và ánh xạ",
        "Hợp đồng ảnh tới món trong danh mục.",
        (
            ("Adapter HTTP", "vision_http_providers"),
            ("Output", "vision_contract"),
            ("Danh mục", "class_to_kb_mapping"),
        ),
    ),
    Flow(
        "rag_flow",
        "Giải thích có kiểm chứng",
        "Bằng chứng lâm sàng tới guardrails.",
        (
            ("Truy xuất", "clinical_index"),
            ("Phạm vi", "medical_advice_scope"),
            ("Phản hồi", "llm_guardrails"),
        ),
    ),
    Flow(
        "menu_flow",
        "Ràng buộc thực đơn",
        "Tính dưỡng chất và kiểm tra lựa chọn món.",
        (
            ("Dinh dưỡng", "nutrition_math"),
            ("Dị nguyên", "allergen_leakage"),
            ("Khẩu vị hộ gia đình", "household_meal"),
        ),
    ),
    Flow(
        "api_flow",
        "HTTP đến MySQL",
        "Kiểm tra đầu vào, quyền và luồng ghi nhận.",
        (
            ("Hợp đồng", "api_contracts"),
            ("Xác thực", "auth_consent"),
            ("Ghi bữa ăn", "meal_flow_api"),
        ),
    ),
    Flow(
        "frontend_flow",
        "Hợp đồng phía trình duyệt",
        "Proxy, bản dựng và Playwright.",
        (
            ("Proxy", "proxy_security"),
            ("Vite", "fe_build"),
            ("Trình duyệt", "e2e_browser"),
        ),
    ),
    Flow(
        "system_meal",
        "Chụp và ghi nhận bữa ăn",
        "Chuỗi kiểm tra tích hợp có sẵn.",
        (
            ("Ảnh và hợp đồng", "vision_http_providers"),
            ("Ánh xạ món", "class_to_kb_mapping"),
            ("Lưu bữa và giải thích", "meal_flow_api"),
            ("Guardrails", "llm_guardrails"),
        ),
        True,
    ),
    Flow(
        "system_menu",
        "Hôm nay ăn gì",
        "Từ ràng buộc hồ sơ tới thực đơn ngày.",
        (
            ("Khẩu vị và thành viên", "household_meal"),
            ("Kiểm tra dị nguyên", "allergen_leakage"),
            ("Tạo và lưu thực đơn", "menu_plans"),
        ),
        True,
    ),
    Flow(
        "system_learning",
        "Học từ vùng người dùng khoanh",
        "Ca tích hợp đối chiếu ảnh, CSV thô, duyệt và CSV đã xác thực.",
        (("Khoanh món → Duyệt → Xuất CSV", "continuous_learning"),),
        True,
    ),
)

GATES = (
    ("data", "Kiểm định dữ liệu và schema", ("kb_validate",)),
    ("static", "Phân tích tĩnh backend", ("ruff_backend",)),
    ("ai", "Kiểm thử AI và tính dinh dưỡng", ("ai_contract_ci",)),
    ("frontend", "Hợp đồng Frontend và bản dựng", ("fe_unit", "fe_build")),
    ("mysql", "Backend với MySQL dùng một lần", ("backend_mysql",)),
    (
        "benchmark",
        "Stress thực đơn và Benchmark ngoại tuyến",
        ("menu_stress_matrix", "benchmark-A", "benchmark-B"),
    ),
)

TARGETS = {node.id: (node.id,) for node in _NODES}
TARGETS.update({group.id: group.nodes for group in GROUPS})
TARGETS.update({flow.id: tuple(node for _, node in flow.steps) for flow in FLOWS})
TARGETS["all"] = tuple(node for group in GROUPS for node in group.nodes)
TARGETS["release-gate"] = tuple(node for _, _, nodes in GATES for node in nodes)
TARGETS["benchmark-D"] = ("proxy_security", "mysql_migration", "benchmark-D")


def describe(node):
    data = asdict(node)
    data["runner"] = {"type": data.pop("tool"), "targets": data.pop("targets")}
    data["runner"]["selection"] = data.pop("selection")
    commands = {
        "pytest": "python -m pytest " + " ".join(node.targets),
        "mysql": f"python {MYSQL_SCRIPT}",
        "node": "node --test " + " ".join(node.targets),
        "build": "vite build",
        "playwright": "playwright test",
        "kb": f"python {node.file_path} validate",
        "ruff": "ruff check backend/",
        "review": f"python -m ai.training.continuous_yolo review-eval {GOLDEN_DIR}",
        "telemetry": "Đọc dataset_card.json",
        "unavailable": "Chưa có lệnh trong registry",
    }
    command = commands[node.tool]
    if node.tool == "pytest" and node.selection:
        command += f' -k "{node.selection}"'
    if node.tool == "mysql":
        if node.selection == "schema":
            command += " --schema-only"
        for target in node.targets:
            command += (
                f" --pytest-target {Path(target).relative_to('backend').as_posix()}"
            )
    data["runner"]["command"] = command
    if node.benchmark:
        data["release_gate"] = [
            (key, operator, threshold)
            for key, _, operator, threshold in BENCHMARK_METRICS[node.benchmark]
            if operator
        ]
    return data
