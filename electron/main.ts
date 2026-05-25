import { app, BrowserWindow, Tray, Menu, nativeImage, ipcMain } from 'electron'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)

let mainWindow: BrowserWindow | null = null
let tray: Tray | null = null
let isAlwaysOnTop = true

/* ── 生成圆形托盘图标（程序化 RGBA Buffer） ── */
function createCircleIcon(colorHex: string, size = 32): nativeImage {
  const r = parseInt(colorHex.slice(1, 3), 16)
  const g = parseInt(colorHex.slice(3, 5), 16)
  const b = parseInt(colorHex.slice(5, 7), 16)
  const buf = Buffer.alloc(size * size * 4)
  const cx = size / 2
  const cy = size / 2
  const radius = size / 2 - 2

  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const i = (y * size + x) * 4
      const dist = Math.sqrt((x - cx) ** 2 + (y - cy) ** 2)
      if (dist <= radius) {
        buf[i] = r; buf[i + 1] = g; buf[i + 2] = b; buf[i + 3] = 255
      }
      // else: 全透明
    }
  }
  return nativeImage.createFromBuffer(buf, { width: size, height: size })
}

/* ── 创建主窗口 ── */
function createWindow() {
  mainWindow = new BrowserWindow({
    width: 380,
    height: 580,
    resizable: false,
    frame: false,
    transparent: true,
    alwaysOnTop: isAlwaysOnTop,
    skipTaskbar: false,
    hasShadow: true,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  })

  if (process.env.VITE_DEV_SERVER_URL) {
    mainWindow.loadURL(process.env.VITE_DEV_SERVER_URL)
  } else {
    mainWindow.loadFile(path.join(__dirname, '../dist/index.html'))
  }

  /* 关闭窗口 → 隐藏到托盘 */
  mainWindow.on('close', (e) => {
    if (!(app as any)._quitting) {
      e.preventDefault()
      mainWindow?.hide()
    }
  })
}

/* ── 刷新托盘菜单 ── */
function buildTrayMenu() {
  return Menu.buildFromTemplate([
    {
      label: '显示窗口', click: () => {
        mainWindow?.show()
        mainWindow?.focus()
      },
    },
    {
      label: '开始', click: () => mainWindow?.webContents.send('tray-toggle'),
    },
    { type: 'separator' },
    {
      label: '窗口置顶', type: 'checkbox', checked: isAlwaysOnTop,
      click: (mi) => {
        isAlwaysOnTop = mi.checked
        mainWindow?.setAlwaysOnTop(isAlwaysOnTop)
      },
    },
    { type: 'separator' },
    {
      label: '退出', click: () => {
        (app as any)._quitting = true
        mainWindow?.removeAllListeners('close')
        mainWindow?.close()
        tray?.destroy()
        app.quit()
      },
    },
  ])
}

/* ── 创建系统托盘 ── */
function createTray() {
  const icon = createCircleIcon('#FF9500')
  tray = new Tray(icon)
  tray.setToolTip('番茄钟')
  tray.setContextMenu(buildTrayMenu())
  tray.on('double-click', () => { mainWindow?.show(); mainWindow?.focus() })
}

/* ── IPC 处理 ── */
function setupIPC() {
  /* 切换置顶 */
  ipcMain.on('toggle-always-on-top', (_e, flag: boolean) => {
    isAlwaysOnTop = flag
    mainWindow?.setAlwaysOnTop(flag)
    tray?.setContextMenu(buildTrayMenu())
  })

  /* 渲染进程 → 更新托盘信息 */
  ipcMain.on('update-tray', (_e, info: {
    time: string; mode: string; running: boolean; accent: string
  }) => {
    if (!tray) return
    const icon = createCircleIcon(info.accent)
    tray.setImage(icon)
    tray.setToolTip(`🍅 ${info.time} — ${info.mode}`)
    /* 刷新菜单以更新「开始/暂停」文字 */
    const menu = buildTrayMenu()
    menu.items[1].label = info.running ? '暂停' : '开始'
    tray.setContextMenu(menu)
  })
}

/* ═══════════════════════════════════════ */
app.whenReady().then(() => {
  setupIPC()
  createWindow()
  createTray()
})

app.on('window-all-closed', () => { /* 托盘驻留 */ })

app.on('activate', () => {
  if (BrowserWindow.getAllWindows().length === 0) createWindow()
  else mainWindow?.show()
})
