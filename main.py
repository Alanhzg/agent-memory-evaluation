"""Agent Memory Evaluation - 统一入口。

用法：

    python main.py                                  # 确认框架可运行
    python main.py --config configs/mock_smoke.json  # 按配置跑一次实验并落盘

结果保存到 results/ 下，字段规范见开发方针 §7。
"""

from __future__ import annotations

import argparse


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Agent Memory Evaluation：可复现的开源记忆系统评测框架"
    )
    parser.add_argument(
        "--config",
        help="实验配置（JSON）路径，例如 configs/mock_smoke.json；不传则只打印启动信息",
    )
    args = parser.parse_args()

    if args.config:
        # 延迟导入：不跑实验时不引入评测模块。
        from evaluation.runner import run_from_config

        out_path = run_from_config(args.config)
        print(f"实验结果已保存: {out_path}")
        return 0

    print("Agent Memory Evaluation")
    print("评测框架启动成功")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
