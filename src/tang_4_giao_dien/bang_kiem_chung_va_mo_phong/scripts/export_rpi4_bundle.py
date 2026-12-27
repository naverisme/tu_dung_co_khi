"""Dong goi bundle tar.gz nhe de chay gia lap va benchmark tren Raspberry Pi 4."""

import argparse
import io
import json
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parents[4]

REAL_TEST1_MAP = (
    ("empty_rectified.png", "empty_rectified.png"),
    ("set_up_hoc_co_vat_rectified.png", "setup_occupied_rectified.png"),
    ("hoc_1_co_vat_rectified.png", "hoc_1_co_vat_rectified.png"),
    ("test_tra_hoc__rectified.png", "test_tra_hoc_rectified.png"),
    ("hốc_001_mask.png", "hoc_001_mask.png"),
    ("hốc_002_mask.png", "hoc_002_mask.png"),
    ("hốc_003_mask.png", "hoc_003_mask.png"),
)

RUN_SCRIPT = """#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements-rpi4.txt
python3 -m pytest -q
python3 src/tang_2_logic_va_thi_giac/thi_giac_do_vat/scripts/benchmark_rpi4.py | tee rpi4_benchmark_result.json
python3 -c "import json, tempfile; from pathlib import Path; from src.tang_4_giao_dien.bang_kiem_chung_va_mo_phong.simulator import HeadlessPiSimulatorV2; d = tempfile.mkdtemp(); r = HeadlessPiSimulatorV2(Path(d) / 'sim.sqlite3').run_all_scenarios(False); Path('rpi4_sim_suite_result.json').write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding='utf-8'); print('Suite:', r['passed_expectations'], '/', r['total'], 'p50=', r['p50_total_ms'], 'ms', 'p95=', r['p95_total_ms'], 'ms')"
echo "Done. Send rpi4_benchmark_result.json and rpi4_sim_suite_result.json back for ARM64 analysis."
"""

START_SERVER_SCRIPT = """#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -d ".venv" ]; then
  echo "Run 'bash run_on_rpi4.sh' first to create .venv and install dependencies."
  exit 1
fi
source .venv/bin/activate
exec python3 src/tang_4_giao_dien/bang_kiem_chung_va_mo_phong/scripts/run_sim_server.py --host 0.0.0.0 --port "${1:-8000}"
"""


def _add_script(tar: tarfile.TarFile, name: str, content: str) -> str:
    data = content.replace("\r\n", "\n").encode("utf-8")
    info = tarfile.TarInfo(name=name)
    info.size = len(data)
    info.mode = 0o755
    tar.addfile(info, io.BytesIO(data))
    return name


def export_bundle(output_path: Path, root: Path = ROOT, include_real_samples: bool = True) -> dict:
    included_scripts = {
        "src/tang_2_logic_va_thi_giac/thi_giac_do_vat/scripts/benchmark_rpi4.py",
        "src/tang_4_giao_dien/bang_kiem_chung_va_mo_phong/scripts/run_sim_server.py",
    }
    code_files: list[Path] = [
        root / "requirements-rpi4.txt",
        root / "pyproject.toml",
        root / "src" / "tang_3_du_lieu_bao_mat" / "co_so_du_lieu" / "schema_chuan.sql",
        root / "src" / "tang_4_giao_dien" / "bang_kiem_chung_va_mo_phong" / "static" / "v2_quantity.html",
    ]
    for path in sorted((root / "src").rglob("*.py")):
        rel = path.relative_to(root).as_posix()
        if "/scripts/" in rel and rel not in included_scripts:
            continue
        if rel.endswith("test_ranh_gioi_kien_truc.py"):
            continue
        code_files.append(path)

    for p in code_files:
        rel = p.relative_to(root).as_posix()
        if rel.startswith(("scratch_crops/", "data/")):
            raise ValueError(f"Refusing to bundle forbidden path: {rel}")
        if not p.is_file():
            raise FileNotFoundError(f"Required bundle file missing: {p}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    arcnames: list[str] = []
    real_included = 0
    with tarfile.open(output_path, "w:gz") as tar:
        for path in code_files:
            rel = path.relative_to(root).as_posix()
            tar.add(path, arcname=rel)
            arcnames.append(rel)
        if include_real_samples:
            src_dir = root / "scratch_crops" / "vision_debug" / "test1_setup"
            if src_dir.is_dir():
                for src_name, dst_name in REAL_TEST1_MAP:
                    src_file = src_dir / src_name
                    if src_file.is_file():
                        arc = f"sim_samples/test1_real/{dst_name}"
                        tar.add(src_file, arcname=arc)
                        arcnames.append(arc)
                        real_included += 1
        arcnames.append(_add_script(tar, "run_on_rpi4.sh", RUN_SCRIPT))
        arcnames.append(_add_script(tar, "start_sim_server_rpi4.sh", START_SERVER_SCRIPT))
    return {
        "output": str(output_path.resolve()),
        "file_count": len(arcnames),
        "real_sample_files": real_included,
        "size_bytes": output_path.stat().st_size,
        "files": arcnames,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "runtime_data" / "rpi4_v2_bundle.tar.gz",
    )
    parser.add_argument("--no-real-samples", action="store_true")
    args = parser.parse_args()
    summary = export_bundle(args.output, include_real_samples=not args.no_real_samples)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
