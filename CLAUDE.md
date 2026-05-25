# CLAUDE.md

本文件用于指导 Claude Code (claude.ai/code) 在该仓库中协同工作。

## 项目简介

桌面番茄钟 — Apple 风格，基于 Electron + React + Tailwind CSS + TypeScript。

## 技术架构

```
electron/main.ts     — Electron 主进程（无边框窗口，系统托盘，毛玻璃效果）
electron/preload.ts  — 预加载脚本，暴露 IPC 接口到渲染进程
src/
  main.tsx           — React 入口
  App.tsx            — 主应用组件
  index.css          — Tailwind + 全局样式
  components/        — UI 组件目录
dist-electron/       — Vite 编译后的 Electron 代码
```

## 核心功能

- 三种计时模式：专注(25min)、短休(5min)、长休(15min)
- 圆形进度环 + 倒计时数字
- 无边框毛玻璃窗口（半透明 backdrop-blur）
- 窗口置顶 + 系统托盘
- 深色/浅色模式

## 运行方式

```bash
npm run dev      # 启动开发服务器（Vite + Electron）
npm run build    # 构建生产版本
```

## 依赖

- Node.js 24+
- Electron 33
- React 18
- Tailwind CSS 3
- Vite 6
- TypeScript 5

## 注意事项

- Electron 安装如遇 SSL 证书问题，设置 `npm config set strict-ssl false` + `ELECTRON_MIRROR`
- 窗口默认置顶，可在 `electron/main.ts` 中修改 `alwaysOnTop` 参数
- `vite-plugin-electron` 自动处理 Electron 主进程/预加载脚本的编译
