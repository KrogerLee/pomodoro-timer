/// <reference types="vite/client" />

interface ElectronAPI {
  toggleAlwaysOnTop: (flag: boolean) => void
  updateTray: (info: {
    time: string
    mode: string
    running: boolean
    accent: string
  }) => void
  onTrayToggle: (callback: () => void) => () => void
}

interface Window {
  electronAPI: ElectronAPI
}
