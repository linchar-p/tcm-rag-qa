# -*- coding: utf-8 -*-
"""守护进程：等到指定 epoch 的 adapter 完整落盘后，停止训练进程。

用途：当前 train_50.py 以 --epochs 50 启动，想先跑 10 轮看趋势就停。
本脚本不改动训练代码，只在外部监听 ep010/adapter_config.json 与
train_log.jsonl 中 epoch=10 的记录，两者齐备后 kill 训练进程。

用法（在项目根目录执行）：
  python scripts/watchdog_stop_at.py --out outputs/exp50 --epoch 10 \
      --pid 4344 8008 > outputs/exp50/watchdog.log 2>&1

需要续跑时（脚本本身不需要再动）：
  python scripts/train_50.py --epochs 50 --data data/train_rag_r3_fast.jsonl \
      --max_len 1536 --out outputs/exp50 >> outputs/exp50/train.log 2>&1
"""
import argparse
import datetime
import json
import os
import subprocess
import time


def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def epoch_logged(log_path, target):
    if not os.path.exists(log_path):
        return False
    with open(log_path, encoding="utf-8") as f:
        for line in f:
            try:
                if json.loads(line).get("epoch") == target:
                    return True
            except (ValueError, KeyError):
                continue
    return False


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--epoch", type=int, default=10)
    p.add_argument("--pid", type=int, nargs="+", required=True)
    p.add_argument("--interval", type=int, default=20, help="轮询间隔秒")
    p.add_argument("--timeout_hours", type=float, default=12)
    a = p.parse_args()

    out = os.path.abspath(a.out)
    adir = os.path.join(out, "adapters")
    log = os.path.join(out, "train_log.jsonl")
    epdir = os.path.join(adir, "ep%03d" % a.epoch)
    marker = os.path.join(out, "watchdog_stopped_at_ep%03d.json" % a.epoch)
    watchdog_log = os.path.join(out, "watchdog.log")
    t_start = time.time()

    print("[%s] watchdog start: out=%s target=ep%03d pids=%s" %
          (now(), out, a.epoch, a.pid), flush=True)

    while True:
        if os.path.exists(marker):
            print("[%s] already stopped, exit" % now(), flush=True)
            return

        saved = (os.path.isdir(epdir) and
                 os.path.exists(os.path.join(epdir, "adapter_config.json")) and
                 os.path.exists(os.path.join(epdir, "adapter_model.safetensors")))
        logged = epoch_logged(log, a.epoch)

        if saved and logged:
            # 多等 5 秒，确保最后一行日志刷盘完成
            time.sleep(5)
            stopped = []
            for pid in a.pid:
                r = subprocess.run(["taskkill", "/PID", str(pid), "/F"],
                                   capture_output=True, text=True)
                stopped.append({"pid": pid, "returncode": r.returncode})
                print("[%s] taskkill pid=%s rc=%s" %
                      (now(), pid, r.returncode), flush=True)

            result = {
                "stopped_at": now(),
                "target_epoch": a.epoch,
                "adapter_dir": epdir,
                "processes": stopped,
                "elapsed_hours": round((time.time() - t_start) / 3600, 2),
            }
            with open(marker, "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            print("[%s] STOPPED: %s" % (now(), epdir), flush=True)
            return

        if (time.time() - t_start) / 3600 > a.timeout_hours:
            msg = "[%s] TIMEOUT after %.1fh, target not reached" % (
                now(), a.timeout_hours)
            print(msg, flush=True)
            with open(os.path.join(out, "watchdog_timeout.json"), "w",
                      encoding="utf-8") as f:
                json.dump({"message": msg, "target_epoch": a.epoch},
                          f, ensure_ascii=False, indent=2)
            return

        time.sleep(a.interval)


if __name__ == "__main__":
    main()
