import { useState, useEffect, useRef, useCallback } from 'react'
import CircularProgress from './components/CircularProgress'

/* ── 类型 ── */
type Mode = 'work' | 'short_break' | 'long_break'
type Status = 'idle' | 'running' | 'paused'

interface ModeConfig {
  label: string
  statusText: string
  accent: string
  accentRGB: string
  time: number
}

/* ── 模式配置 ── */
const MODES: Record<Mode, ModeConfig> = {
  work:        { label: '专注时间', statusText: '⏳ 专注中…', accent: '#FF9500', accentRGB: '255,149,0',  time: 25 },
  short_break: { label: '短休息',   statusText: '☕ 休息中…', accent: '#34C759', accentRGB: '52,199,89',   time: 5 },
  long_break:  { label: '长休息',   statusText: '🎉 长休息！', accent: '#007AFF', accentRGB: '0,122,255',   time: 15 },
}

const MODE_ORDER: Mode[] = ['work', 'short_break', 'long_break']
const LONG_BREAK_EVERY = 4

/* ── 工具 ── */
function fmtTime(totalSeconds: number) {
  const m = Math.floor(totalSeconds / 60)
  const s = Math.floor(totalSeconds % 60)
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
}

/* ═══════════════════════════════════════════════════════ */
export default function App() {
  /* ── 计时状态 ── */
  const [mode, setMode] = useState<Mode>('work')
  const [status, setStatus] = useState<Status>('idle')
  const [remaining, setRemaining] = useState(MODES.work.time * 60)
  const [total, setTotal] = useState(MODES.work.time * 60)
  const [pomoCount, setPomoCount] = useState(0)
  const [statusMsg, setStatusMsg] = useState('点击 ▶ 开始专注')
  const [alwaysOnTop, setAlwaysOnTop] = useState(true)

  /* refs */
  const statusRef = useRef<Status>(status)
  const modeRef = useRef<Mode>(mode)
  const totalRef = useRef(total)
  const remainingRef = useRef(remaining)
  const pomoRef = useRef(pomoCount)
  const startTimeRef = useRef(0)
  const toggleRef = useRef(() => {})

  statusRef.current = status
  modeRef.current = mode
  totalRef.current = total
  remainingRef.current = remaining
  pomoRef.current = pomoCount

  const cfg = MODES[mode]
  const progress = total > 0 ? remaining / total : 0
  const timeText = fmtTime(remaining)
  const isRunning = status === 'running'

  /* ── 托盘同步（秒级更新） ── */
  useEffect(() => {
    window.electronAPI?.updateTray({
      time: timeText,
      mode: cfg.label,
      running: isRunning,
      accent: cfg.accent,
    })
  }, [timeText, cfg.label, isRunning, cfg.accent])

  /* ── 托盘「开始/暂停」监听 ── */
  useEffect(() => {
    return window.electronAPI?.onTrayToggle(() => {
      toggleRef.current()
    })
  }, [])

  /* 保持 toggleRef 最新 */
  toggleRef.current = () => {
    if (statusRef.current === 'running') pause()
    else start()
  }

  /* ── 置顶切换 ── */
  function toggleAlwaysOnTop() {
    const next = !alwaysOnTop
    setAlwaysOnTop(next)
    window.electronAPI?.toggleAlwaysOnTop(next)
  }

  /* ── 重新加载当前模式时长 ── */
  const reload = useCallback((m: Mode) => {
    const t = MODES[m].time * 60
    setRemaining(t)
    setTotal(t)
  }, [])

  /* ── 完成回调 ── */
  const complete = useCallback(() => {
    const m = modeRef.current
    const count = pomoRef.current

    if (m === 'work') {
      const newCount = count + 1
      setPomoCount(newCount)
      const nextMode: Mode = newCount % LONG_BREAK_EVERY === 0 ? 'long_break' : 'short_break'
      setMode(nextMode)
      reload(nextMode)
      setStatus('idle')
      setStatusMsg(MODES[nextMode].statusText)
      try { new Notification('🍅 番茄时间到！', { body: '干得不错，休息一下吧！' }) } catch {}
    } else {
      const nextMode: Mode = 'work'
      setMode(nextMode)
      reload(nextMode)
      setStatus('idle')
      setStatusMsg('回来继续专注！')
      try { new Notification('☕ 休息结束', { body: '回来继续专注吧！' }) } catch {}
    }
  }, [reload])

  /* ── 定时器 tick ── */
  useEffect(() => {
    if (status !== 'running') return
    const id = setInterval(() => {
      const elapsed = (Date.now() - startTimeRef.current) / 1000
      const r = Math.max(0, totalRef.current - elapsed)
      setRemaining(r)
      remainingRef.current = r
      if (r <= 0) {
        clearInterval(id)
        setStatus('idle')
        complete()
      }
    }, 100)
    return () => clearInterval(id)
  }, [status, complete])

  /* ── 控制函数 ── */
  function start() {
    if (remaining <= 0) reload(mode)
    startTimeRef.current = Date.now() - (total - remaining) * 1000
    setStatus('running')
    setStatusMsg(cfg.statusText)
  }

  function pause() {
    setStatus('paused')
    setTotal(remaining)
    setStatusMsg('⏸ 已暂停')
  }

  function toggle() {
    if (isRunning) pause(); else start()
  }

  function reset() {
    setStatus('idle')
    reload(mode)
    setStatusMsg('已重置，点击 ▶ 开始')
  }

  function switchMode(m: Mode) {
    if (isRunning) return
    setMode(m)
    reload(m)
    setStatus('idle')
    setStatusMsg(`准备${MODES[m].label}`)
  }

  /* ════════════════════════════ UI ════════════════════════════ */
  return (
    <div className={`
      w-full h-screen
      bg-white/50 dark:bg-black/35
      backdrop-blur-[28px]
      rounded-[20px]
      border border-white/40 dark:border-white/10
      shadow-[0_8px_32px_rgba(0,0,0,0.12)]
      flex flex-col items-center
      text-black/80 dark:text-white/90
      transition-colors duration-700
    `}>
      {/* ── 拖拽区（整行可拖拽） ── */}
      <div
        className="w-full h-8 flex items-center justify-end px-4 mt-2"
        style={{ WebkitAppRegion: 'drag' } as React.CSSProperties}
      >
        <button
          onClick={toggleAlwaysOnTop}
          className={`
            w-7 h-7 rounded-full flex items-center justify-center text-[13px]
            transition-all duration-300 focus:outline-none
            ${alwaysOnTop
              ? 'bg-black/8 dark:bg-white/12 text-black/50 dark:text-white/50'
              : 'bg-transparent text-black/20 dark:text-white/15 hover:bg-black/5 dark:hover:bg-white/5'
            }
          `}
          style={{ WebkitAppRegion: 'no-drag', outline: 'none' } as React.CSSProperties}
          title={alwaysOnTop ? '已置顶' : '取消置顶'}
        >
          📌
        </button>
      </div>

      {/* ── 模式标签 ── */}
      <p className="mt-3 text-[13px] font-medium tracking-[0.2em] uppercase opacity-60">
        {cfg.label}
      </p>

      {/* ── 圆形进度环 + 时间 ── */}
      <div className="mt-4">
        <CircularProgress
          progress={progress}
          size={260}
          strokeWidth={6}
          accentColor={cfg.accent}
          bgColor="rgba(128,128,128,0.12)"
        >
          <span
            className="text-[56px] font-extralight tabular-nums tracking-tighter"
            style={{ fontFamily: "'SF Pro Display', '-apple-system', 'Helvetica Neue', sans-serif" }}
          >
            {timeText}
          </span>
        </CircularProgress>
      </div>

      {/* ── 状态文字 ── */}
      <p className="mt-3 text-[13px] opacity-50">{statusMsg}</p>

      {/* ── 模式切换器 ── */}
      <div className="mt-4 flex bg-black/5 dark:bg-white/8 rounded-full p-[3px] gap-[2px]">
        {MODE_ORDER.map((m) => {
          const c = MODES[m]
          const active = m === mode
          return (
            <button
              key={m}
              onClick={() => switchMode(m)}
              disabled={isRunning}
              className={`
                relative px-5 py-1.5 rounded-full text-[13px] font-medium
                transition-all duration-400 ease-out focus:outline-none
                ${isRunning ? 'opacity-40 cursor-default' : ''}
                ${active
                  ? 'bg-white dark:bg-white/20 text-black/80 dark:text-white shadow-[0_1px_3px_rgba(0,0,0,0.1)]'
                  : 'text-black/45 dark:text-white/45 hover:text-black/65 dark:hover:text-white/65'
                }
              `}
              style={{ WebkitAppRegion: 'no-drag', outline: 'none' } as React.CSSProperties}
            >
              {c.label}
            </button>
          )
        })}
      </div>

      {/* ── 番茄计数 ── */}
      <p className="mt-3 text-[12px] opacity-35 tabular-nums">
        今日完成 {pomoCount} 个番茄
      </p>

      {/* ── 控制按钮 ── */}
      <div className="mt-4 flex items-center gap-6">
        <button
          onClick={toggle}
          className="
            w-[60px] h-[60px] rounded-full
            flex items-center justify-center
            text-white text-[22px]
            shadow-[0_4px_14px_rgba(0,0,0,0.18)]
            transition-all duration-300 ease-out
            hover:scale-105 hover:shadow-[0_6px_20px_rgba(0,0,0,0.25)]
            active:scale-95 focus:outline-none
          "
          style={{ background: cfg.accent, WebkitAppRegion: 'no-drag', outline: 'none' } as any}
          aria-label={isRunning ? '暂停' : '开始'}
        >
          {isRunning ? '⏸' : '▶'}
        </button>

        <button
          onClick={reset}
          className="
            w-[40px] h-[40px] rounded-full
            flex items-center justify-center
            bg-black/6 dark:bg-white/8
            text-black/50 dark:text-white/40 text-[18px]
            transition-all duration-300 ease-out
            hover:bg-black/10 dark:hover:bg-white/12
            hover:scale-105
            active:scale-95 focus:outline-none
          "
          style={{ WebkitAppRegion: 'no-drag' as any }}
          aria-label="重置"
        >
          ↺
        </button>
      </div>

      <div className="flex-1" />
    </div>
  )
}
