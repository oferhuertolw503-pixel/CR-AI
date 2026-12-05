"""CR-AI: Clash Royale battle AI research platform.

分层约定（数据只向下流动，不反向依赖）::

    data/       原始数据 → 结构化对局样本
    env/        对战环境（状态、动作、奖励）——训练与评测的唯一入口
    perception/ 屏幕 → 结构化状态（可选，用于真实客户端或录像解析）
    policy/     观测 → 动作（BC / PPO / 搜索）
    eval/       策略 vs 策略、策略 vs 基线
    analysis/   对局统计与可视化
"""

__version__ = "0.1.0"
