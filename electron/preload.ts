import { contextBridge, ipcRenderer } from 'electron'

contextBridge.exposeInMainWorld('electronAPI', {
  /* 切换窗口置顶 */
  toggleAlwaysOnTop: (flag: boolean) =>
    ipcRenderer.send('toggle-always-on-top', flag),

  /* 更新托盘图标 & 提示文字 */
  updateTray: (info: {
    time: string; mode: string; running: boolean; accent: string
  }) => ipcRenderer.send('update-tray', info),

  /* 监听托盘「开始/暂停」命令 */
  onTrayToggle: (callback: () => void) => {
    ipcRenderer.on('tray-toggle', callback)
    return () => { ipcRenderer.removeListener('tray-toggle', callback) }
  },
})
