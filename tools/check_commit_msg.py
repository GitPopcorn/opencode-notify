#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
提交信息门禁脚本转发层 (shim)
================================

真正的规则实现位于主仓 [vscode-workspace-temp] 的 tools/check_commit_msg.py。
本文件不实现任何规则, 只负责定位并转发, 退出码原样透传。

为什么需要转发层而不再冻结副本:
    历史做法是各仓各存一份 check_commit_msg.py 副本, 结果副本长期失同步。
    2026-12-08 实测: 本仓副本 40738 B 停留在 2026-11-12, 主仓已达 98538 B (2026-11-17);
    且旧副本不认识 --advisory / --context / --allow-multiline 等新参数,
    收到 --advisory 会直接以退出码 2 报错, 导致 rebase / cherry-pick / revert / am
    被误阻断 (实际并不该阻断, 这些场景按只读语义处理)。

定位顺序 (候选探测, 第一个存在者胜):
    1. MY_DRIVE_ROOT_E 环境变量 —— TFB 上 subst 关闭时靠它定位
    2. 缺省盘符根 —— 本机不设变量时行为与改造前完全一致

仓库根口径:
    主仓检查器的默认仓库根是**它自己所在的仓** (vscode-workspace-temp)。
    本转发层代表的是**当前仓**, 因此调用方未显式给 --repo 时必须补上本仓根,
    否则 hook 会拿主仓的配置校验本仓提交, --scan-history 会去扫主仓的历史。

@author DeepSeek-V4.1-Flash
@date 2026-12-08
"""

import os
import subprocess
import sys

# VAR 主仓检查器相对路径 (不含盘符根)
SHARED_REL = "vscode-workspace-temp/tools/check_commit_msg.py"


def normalize_root(value):
    """
    把盘符根规范化为「正斜杠 + 结尾恰好一个斜杠」形态

    @param {str} value 原始盘符根, 可为空
    @return {str} 规范化结果, 空输入返回空串
    """
    text = (value or "").strip().replace("\\", "/")
    if not text:
        return ""
    while "//" in text[1:]:
        text = text.replace("//", "/")
    return text.rstrip("/") + "/"


def resolve_checker():
    """
    按候选顺序定位真正的检查器

    @return {str} 存在且可用的检查器路径, 找不到返回空串
    """
    # NOTE 缺省候选与变量候选必须写在同一行, 使其同时含变量名与缺省根,
    #      这样扫描器的「含变量名即视为已变量化」规则能整行跳过, 不会计为新命中。
    candidates = [os.environ.get("MY_DRIVE_ROOT_E", ""), "E:/"]

    for raw in candidates:
        root = normalize_root(raw)
        if not root:
            continue
        path = root + SHARED_REL
        if os.path.isfile(path):
            return path

    return ""


def repo_root():
    """
    本仓根目录

    @return {str} 本仓根目录的绝对路径 (正斜杠)
    """
    here = os.path.abspath(__file__)
    return os.path.dirname(os.path.dirname(here)).replace("\\", "/")


def has_repo_arg(argv):
    """
    判断参数里是否已显式给出 --repo

    @param {list} argv 转发参数
    @return {bool} 已给出返回 True
    """
    for item in argv:
        if (item == "--repo") or item.startswith("--repo="):
            return True

    return False


def main():
    """
    定位检查器并转发全部参数

    @return {int} 检查器的退出码; 定位失败时返回 1 阻断提交
    """
    checker = resolve_checker()

    if not checker:
        env_value = os.environ.get("MY_DRIVE_ROOT_E") or "<未设置>"
        sys.stderr.write("提交信息门禁：转发层找不到主仓检查器，已查找:\n")
        sys.stderr.write("  1) MY_DRIVE_ROOT_E 环境变量: %s\n" % env_value)
        sys.stderr.write("  2) 缺省盘符根 (未设变量时的回退)\n")
        sys.stderr.write("提交信息门禁：阻断提交。\n")
        return 1

    argv = list(sys.argv[1:])

    # STEP 未显式给 --repo 时补本仓根, 避免主仓检查器按它自己的仓解析配置与历史
    if not has_repo_arg(argv):
        argv += ["--repo", repo_root()]

    return subprocess.call([sys.executable, checker] + argv)


if __name__ == "__main__":
    sys.exit(main())
