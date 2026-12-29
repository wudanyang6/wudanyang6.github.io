---
title: 项目
description: 静态网页项目与在线小工具合集
layout: projects
# 别加 build.list: false——那会让本页从 sitemap 消失；不进列表/RSS 由模板按 section 过滤保证
#
# 新增项目：在下方 projects 数组里追加一项即可。
# 支持字段：
#   name  （必填）项目名称
#   url   （必填）访问地址。外链写完整 https://...；站内托管写 /projects/<目录名>/
#   desc  （推荐）一句话介绍；含反引号或冒号时用双引号包起来
#   repo  （可选）源码仓库链接，有则在卡片右下角显示「源码」按钮
#   tags  （可选）标签列表
#   host  （可选）来源标签：local / pages / external，或自定义文案；省略时自动推断
#   date  （可选）上线或更新日期字符串，显示在地址右侧
#
# 站内直接托管静态网页的方法：
#   1. 把静态网页放进 site/static/projects/<目录名>/index.html（切勿直接放在 site/static/projects/index.html，会与本页路由冲突）
#   2. 在下方填写 url: /projects/<目录名>/
#   Hugo 构建时会把 site/static/ 原样复制到 public/，不套用博客模板，也不受站内 CSP 影响。
projects:
  - name: NULL-OS
    url: https://wudanyang6.github.io/null-os/
    repo: https://github.com/wudanyang6/null-os
    desc: "虚无协议 · 量子无用控制台。零依赖单文件 HTML 互动玩具，内置引力黑洞、赛博烟花、极光矩阵、电子木鱼、面板重力坠毁与老板键。"
    tags:
      - HTML
      - Canvas
      - 互动玩具
  - name: AppWindow
    url: https://wudanyang6.github.io/appwindow/
    repo: https://github.com/wudanyang6/appwindow
    desc: "macOS 应用与窗口切换工具在线介绍页，展示可视化的 Cmd+Tab / Cmd+` 面板、鼠标交互与多屏同步能力。"
    tags:
      - macOS
      - Swift
      - 介绍页
---
