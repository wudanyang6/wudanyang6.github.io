#!/usr/bin/env python3
"""把 open issues 转成 Hugo 站点内容，并提供访问统计数据。

产物：
  site/content/posts/<n>.md      每篇文章的 noindex 预览页（frontmatter:
                                 title/date/tags/issue/externalURL/summary），
                                 站内列表条目标题直链 issue，卡片另有
                                 「预览」按钮进入此页；此页展示完整
                                 正文与跳转入口，不做自动跳转
  site/layouts/partials/verification.html
                                 Search Console 验证 meta（由 env 控制内容）
  site/data/traffic.json         访问统计数据，页面本体是仓库里的
                                 content/traffic.md + layouts/traffic.html，
                                 由 Hugo 模板统一渲染

文章正文仍外指 GitHub issues（Hugo 只做列表/标签/RSS 的数据源），
content 每次全量重建，已关闭 issue 的旧文件自然清除。

依赖 env：GH_TOKEN、REPO（默认 wudanyang6/wudanyang6.github.io）。
可选 env：GOOGLE_SITE_VERIFICATION。无第三方 Python 依赖（正文与
访问统计页的渲染都交给 Hugo）。
"""
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

REPO = os.environ.get("REPO", "wudanyang6/wudanyang6.github.io")
VERIFICATION = os.environ.get("GOOGLE_SITE_VERIFICATION", "")
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SITE = Path(os.environ.get("SITE_DIR") or REPO_ROOT / "site")
TRAFFIC_DATA = Path(os.environ.get("TRAFFIC_DATA") or REPO_ROOT / "traffic/history.json")


def issue_url(n):
    return f"https://github.com/{REPO}/issues/{n}"


def fetch_issues():
    """拉取全部 open issues，按创建时间倒序。"""
    raw = subprocess.run(
        ["gh", "issue", "list", "--repo", REPO, "--state", "open", "--limit", "500",
         "--json", "number,title,body,createdAt,updatedAt,labels"],
        check=True, capture_output=True, text=True,
        env={**os.environ, "GH_TOKEN": os.environ["GH_TOKEN"]},
    ).stdout
    return sorted(json.loads(raw), key=lambda i: i["createdAt"], reverse=True)


def parse_time(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(timezone.utc)


IMG_MD = re.compile(r"!\[[^\]]*\]\(\s*([^)\s]+)(?:\s+\"[^\"]*\")?\s*\)")
IMG_HTML = re.compile(r"<img\b[^>]*?\bsrc=[\"']([^\"']+)[\"'][^>]*>", re.IGNORECASE)
IMG_NO_LAZY = re.compile(r"<img\b(?![^>]*\bloading=)", re.IGNORECASE)


def lazy_html_imgs(body):
    """给正文里的 HTML <img> 补懒加载属性。

    只补缺 loading= 的（负向前瞻），markdown 图片不走这里，
    由 layouts 的 render-image.html render hook 统一加。
    """
    return IMG_NO_LAZY.sub('<img loading="lazy" decoding="async"', body or "")


def extract_cover(body):
    """按正文出现顺序取第一张图的 URL（markdown 与 HTML img 均可）。"""
    if not body:
        return None
    candidates = []
    m = IMG_MD.search(body)
    if m:
        candidates.append((m.start(), m.group(1)))
    m = IMG_HTML.search(body)
    if m:
        candidates.append((m.start(), m.group(1)))
    return min(candidates)[1] if candidates else None


LINK_MD = re.compile(r"\[([^\]]*)\]\([^)\s]*(?:\s+\"[^\"]*\")?\)")
CJK = "　-鿿＀-￯"  # 中日韩标点/汉字 + 全角符号
CJK_GAP = re.compile(f"(?<=[{CJK}]) (?=[{CJK}])")


def excerpt(body, limit=200):
    """正文纯文本摘要：剥离 markdown 语法与网址，保留词间空格。

    顺序不能反：先删字符会把 ![alt](url) 清成 !alturl 粘连，无法再剥离。
    换行折成空格后，再去掉两个中文字符之间的空格（那是折行产生的）。

    >>> excerpt("第一行\\n第二行 [链接](https://a.com) 见 https://b.com/x\\n"
    ...         "```py\\ncode\\n```\\n- use **gh** `cli`\\n> [!NOTE]\\n> (备注)")
    '第一行第二行链接见 use gh cli (备注)'
    >>> excerpt("[[嵌套](https://a.com)](https://a.com)破产了")
    '嵌套破产了'
    """
    text = IMG_MD.sub("", body or "")
    text = IMG_HTML.sub("", text)
    text = re.sub(r"```.*?(```|$)", " ", text, flags=re.S)  # 代码块在摘要里只是噪音
    n = 1
    while n:  # 链接可能嵌套：[[文字](url)](url)
        text, n = LINK_MD.subn(r"\1", text)
    text = re.sub(r"</?[a-zA-Z][^>]*>", "", text)  # 其余 HTML 标签与 <url> 自动链接
    text = re.sub(r"https?://[\x21-\x7e]+", "", text)  # 裸网址；字符集只到 ASCII，不吞紧随的中文
    text = re.sub(r"\[![A-Za-z]+\]", "", text)  # GitHub 提示块标记 [!NOTE]
    text = re.sub(r"^[ \t>#]*(?:[-*+][ \t]+)?", "", text, flags=re.M)  # 行首引用/标题/列表标记
    text = re.sub(r"[*`]", "", text)
    text = CJK_GAP.sub("", " ".join(text.split()))
    return text[:limit].rstrip() + ("…" if len(text) > limit else "")


def strip_leading_title(body):
    """去掉正文开头的一级标题：预览页已单独渲染标题，避免重复。"""
    lines = (body or "").splitlines()
    for i, line in enumerate(lines):
        if not line.strip():
            continue
        if line.startswith("# "):
            del lines[i]
            while i < len(lines) and not lines[i].strip():
                del lines[i]
        break
    return "\n".join(lines)


def write_content(issues):
    """每篇 issue 写一个 headless content 文件。"""
    posts = SITE / "content" / "posts"
    posts.mkdir(parents=True, exist_ok=True)
    # 全量重建：先清掉旧文件，关闭的 issue 自然移除
    for old in posts.glob("*.md"):
        old.unlink()
    for i in issues:
        front = {
            "title": i["title"],
            # Hugo YAML frontmatter 吃 ISO8601 字符串
            "date": parse_time(i["createdAt"]).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "tags": [l["name"] for l in i["labels"]],
            "issue": i["number"],
            "externalURL": issue_url(i["number"]),
        }
        cover = extract_cover(i["body"])
        if cover:
            front["cover"] = cover
        # 摘要同样去掉开头的一级标题：它通常就是 issue 标题，卡片上会重复
        front["summary"] = excerpt(strip_leading_title(i["body"]))
        meta = yaml.safe_dump(front, allow_unicode=True, sort_keys=False)
        (posts / f"{i['number']}.md").write_text(
            f"---\n{meta}---\n\n{lazy_html_imgs(strip_leading_title(i['body']))}\n", encoding="utf-8"
        )
    print(f"content: {len(issues)} post(s) -> {posts}")


def write_verification_partial():
    """Search Console 验证 meta；未配置时写占位，保证 partial 恒存在。"""
    p = SITE / "layouts" / "partials" / "verification.html"
    p.parent.mkdir(parents=True, exist_ok=True)
    if VERIFICATION:
        p.write_text(
            f'<meta name="google-site-verification" content="{VERIFICATION}" />\n',
            encoding="utf-8",
        )
    else:
        p.write_text("<!-- google-site-verification not configured -->\n", encoding="utf-8")


def write_traffic_data():
    """把 traffic 历史数据放进 Hugo data 目录，页面由模板渲染。"""
    out = SITE / "data" / "traffic.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    if TRAFFIC_DATA.exists():
        out.write_text(TRAFFIC_DATA.read_text(encoding="utf-8"), encoding="utf-8")
    else:
        # 采集失败或未开始时保证文件存在，模板据此显示"暂无数据"
        out.write_text('{"days": []}', encoding="utf-8")
    print(f"traffic data -> {out}")


def main():
    if "GH_TOKEN" not in os.environ:
        sys.exit("GH_TOKEN is required")
    issues = fetch_issues()
    write_content(issues)
    write_verification_partial()
    write_traffic_data()
    print("done")


if __name__ == "__main__":
    main()
