"""DSH owner-only 本地窗口。命令行只接受动作及临时会话标识。"""

import os
import sys
from pathlib import Path
from tkinter import Tk, filedialog, messagebox, simpledialog

sys.path.insert(0, str(Path(__file__).resolve().parent))
from privacy_guard.files import export_copy
from privacy_guard.lookup import Query


def run(action, session):
    if action == "privacy":
        path = filedialog.askopenfilename(
            title="选择单个本地文件，不上传原件。聊天历史可能保留已输入的原值。"
        )
        if not path:
            return
        if Path(path).suffix.lower() == ".xlsx" and not messagebox.askokcancel(
            "导出数据副本",
            "保留隐藏行列及工作表。移除公式和缓存、表名、样式、批注与链接。请复核数据。",
        ):
            return
        result = export_copy(path)
        messagebox.showinfo(
            "请复核副本",
            str(result.path)
            + "\n"
            + str(result.counts)
            + "\n"
            + "\n".join(result.warnings),
        )
    elif action == "privacy-query":
        url = os.environ.get("DS_PRIVACY_CRM", "")
        if not url:
            messagebox.showwarning(
                "未配置订单接口", "请在本地设置 DS_PRIVACY_CRM。不要在聊天中输入号码。"
            )
            return
        query = Query(url)
        try:
            raw = simpledialog.askstring(
                "本地输入", "请在此输入手机号。直接输入聊天可能保留原值。", show="*"
            )
            if raw:
                token = query.authorize(
                    session,
                    raw,
                    lambda prompt: messagebox.askyesno(
                        "单次授权", prompt, default="no"
                    ),
                )
                if token:
                    result = query.use(session, url, token)
                    messagebox.showinfo("订单状态", result["status"])
        finally:
            query.close()


if __name__ == "__main__":
    root = Tk()
    root.withdraw()
    try:
        run(*sys.argv[1:])
    except Exception:  # noqa: BLE001 — 窗口边界不得把文件路径或原值写进宿主错误流
        messagebox.showerror("操作未完成", "请核对格式、权限和本地配置。未自动重试。")
    finally:
        root.destroy()
